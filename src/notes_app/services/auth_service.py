"""Chủ sở hữu: TV-02 — nhiệm vụ AUTH-02 (đổi mật khẩu/hồ sơ: AUTH-04)."""

from __future__ import annotations

from ..models import User
from ..repositories import UserRepository
from .session import SessionManager

MAX_FAILED_ATTEMPTS = 5
LOCK_MINUTES = 15


class AuthService:
    def __init__(self, users: UserRepository, session: SessionManager) -> None:
        self._users = users
        self._session = session

    def register(
        self, username: str, email: str, password: str, display_name: str | None = None
    ) -> User:
        """Validate (utils.validators) → băm mật khẩu (utils.security) → lưu.

        Raises: ValidationError, DuplicateError.
        """
        raise NotImplementedError("AUTH-02")

    def login(self, identifier: str, password: str) -> User:
        """Đăng nhập bằng username HOẶC email; khoá tài khoản sau MAX_FAILED_ATTEMPTS lần sai.

        Thông báo lỗi sai tên/mật khẩu phải GIỐNG NHAU (không lộ tài khoản có tồn tại hay không).
        Raises: AuthenticationError, AccountLockedError.
        """
        raise NotImplementedError("AUTH-02")

    def logout(self) -> None:
        raise NotImplementedError("AUTH-02")

    def change_password(self, old_password: str, new_password: str) -> None:
        raise NotImplementedError("AUTH-04")

    def update_profile(self, display_name: str | None, email: str) -> User:
        raise NotImplementedError("AUTH-04")
