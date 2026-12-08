"""Chủ sở hữu: TV-02 — nhiệm vụ AUTH-02 (đổi mật khẩu/hồ sơ: AUTH-04).

Chống dò mật khẩu: sai `MAX_FAILED_ATTEMPTS` lần liên tiếp → khoá `LOCK_MINUTES` phút (bộ đếm nằm trong DB nên
không bị reset khi khởi động lại ứng dụng). Chống liệt kê tài khoản: sai tên đăng nhập và sai mật khẩu cho CÙNG
một thông báo, và tài khoản không tồn tại vẫn tốn một lần băm để thời gian phản hồi không lộ thông tin.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime, timedelta

from ..exceptions import AccountLockedError, AuthenticationError, ValidationError
from ..models import User
from ..repositories import UserRepository
from ..utils import security
from ..utils.validators import (
    validate_display_name,
    validate_email,
    validate_password,
    validate_username,
)
from .session import SessionManager

logger = logging.getLogger(__name__)

MAX_FAILED_ATTEMPTS = 5
LOCK_MINUTES = 15
INVALID_CREDENTIALS_MESSAGE = "Tên đăng nhập hoặc mật khẩu không đúng"

Clock = Callable[[], datetime]


class AuthService:
    def __init__(self, users: UserRepository, session: SessionManager, now: Clock = datetime.now) -> None:
        """`now` có thể tiêm vào để test khoá/mở khoá mà không cần `sleep` (DB lưu DATETIME không múi giờ)."""
        self._users = users
        self._session = session
        self._now = now
        self._dummy_hash: str | None = None

    # ------------------------------------------------------------------ đăng ký / đăng nhập
    def register(self, username: str, email: str, password: str, display_name: str | None = None) -> User:
        """Validate (utils.validators) → băm mật khẩu (utils.security) → lưu.

        Raises: ValidationError, DuplicateError.
        """
        clean_username = validate_username(username)
        clean_email = validate_email(email)
        clean_password = validate_password(password)
        clean_name = validate_display_name(display_name)
        user = self._users.insert(clean_username, clean_email, security.hash_password(clean_password), clean_name)
        logger.info("Đã đăng ký tài khoản id=%s", user.id)
        return user

    def login(self, identifier: str, password: str) -> User:
        """Đăng nhập bằng username HOẶC email; khoá tài khoản sau MAX_FAILED_ATTEMPTS lần sai.

        Thông báo lỗi sai tên/mật khẩu phải GIỐNG NHAU (không lộ tài khoản có tồn tại hay không).
        Raises: AuthenticationError, AccountLockedError.
        """
        identifier = (identifier or "").strip()
        user = self._users.get_by_username_or_email(identifier) if identifier and password else None
        if user is None:
            self._burn_hash_time(password or "")
            raise AuthenticationError(INVALID_CREDENTIALS_MESSAGE)

        user = self._prepare_for_attempt(user)
        if not security.verify_password(password, user.password_hash):
            self._fail(user)  # luôn ném lỗi

        self._users.record_successful_login(user.id)
        if security.needs_rehash(user.password_hash):
            user.password_hash = security.hash_password(password)
            self._users.update_password_hash(user.id, user.password_hash)
        user.failed_login_attempts = 0
        user.locked_until = None
        self._session.start(user)
        logger.info("Đăng nhập thành công id=%s", user.id)
        return user

    def logout(self) -> None:
        self._session.end()

    # ------------------------------------------------------------------ hồ sơ / mật khẩu (AUTH-04)
    def change_password(self, old_password: str, new_password: str) -> None:
        """Xác minh mật khẩu cũ (sai tính vào bộ đếm như đăng nhập), validate mật khẩu mới, băm và lưu.

        Raises: AuthenticationError, AccountLockedError, ValidationError.
        """
        current = self._session.require_user()
        user = self._fresh_user(current)
        user = self._prepare_for_attempt(user)
        if not security.verify_password(old_password or "", user.password_hash):
            self._fail(user, "Mật khẩu hiện tại không đúng")
        clean_password = validate_password(new_password)
        if clean_password == old_password:
            raise ValidationError("Mật khẩu mới phải khác mật khẩu hiện tại.", field="new_password")
        new_hash = security.hash_password(clean_password)
        self._users.update_password_hash(user.id, new_hash)
        if user.failed_login_attempts:
            self._users.clear_login_failures(user.id)
        current.password_hash = new_hash
        current.failed_login_attempts = 0
        current.locked_until = None
        logger.info("Đã đổi mật khẩu id=%s", user.id)

    def update_profile(self, display_name: str | None, email: str) -> User:
        """Validate, kiểm tra trùng email (DuplicateError), cập nhật và làm mới `session.current_user`."""
        current = self._session.require_user()
        updated = self._users.update_profile(current.id, validate_display_name(display_name), validate_email(email))
        self._session.start(updated)
        return updated

    # ------------------------------------------------------------------ nội bộ
    def _fresh_user(self, current: User) -> User:
        user = self._users.get_by_id(current.id)
        if user is None:
            self._session.end()
            raise AuthenticationError("Tài khoản không còn tồn tại. Vui lòng đăng nhập lại.")
        return user

    def _prepare_for_attempt(self, user: User) -> User:
        """Từ chối nếu đang bị khoá; nếu khoá đã hết hạn thì reset bộ đếm (bắt đầu lại từ 0)."""
        now = self._now()
        if user.locked_until is not None:
            if user.locked_until > now:
                raise AccountLockedError(self._locked_message(user.locked_until), locked_until=user.locked_until)
            self._users.clear_login_failures(user.id)
            user.failed_login_attempts = 0
            user.locked_until = None
        return user

    def _fail(self, user: User, message: str = INVALID_CREDENTIALS_MESSAGE) -> None:
        attempts = user.failed_login_attempts + 1
        locked_until = self._now() + timedelta(minutes=LOCK_MINUTES) if attempts >= MAX_FAILED_ATTEMPTS else None
        self._users.record_failed_login(user.id, locked_until)
        if locked_until is not None:
            logger.warning("Khoá tài khoản id=%s đến %s do sai mật khẩu nhiều lần", user.id, locked_until)
            raise AccountLockedError(self._locked_message(locked_until), locked_until=locked_until)
        raise AuthenticationError(message)

    @staticmethod
    def _locked_message(locked_until: datetime) -> str:
        return (
            f"Tài khoản bị khoá tạm thời do đăng nhập sai nhiều lần. "
            f"Thử lại sau {locked_until:%H:%M:%S %d/%m/%Y}."
        )

    def _burn_hash_time(self, password: str) -> None:
        """Tốn một lần băm cho tài khoản không tồn tại để thời gian phản hồi không phân biệt được."""
        if self._dummy_hash is None or security.needs_rehash(self._dummy_hash):
            self._dummy_hash = security.hash_password("dummy-password-for-timing")
        security.verify_password(password, self._dummy_hash)
