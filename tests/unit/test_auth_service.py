"""AUTH-02/AUTH-04: AuthService với UserRepository giả (không cần MySQL), đồng hồ có thể tiêm."""

from dataclasses import replace
from datetime import datetime, timedelta

import pytest

from notes_app.exceptions import (
    AccountLockedError,
    AuthenticationError,
    DuplicateError,
    ValidationError,
)
from notes_app.models import User
from notes_app.services import SessionManager
from notes_app.services.auth_service import LOCK_MINUTES, MAX_FAILED_ATTEMPTS, AuthService
from notes_app.utils import security


class FakeUserRepository:
    """Giả lập UserRepository trong bộ nhớ, có cùng hành vi quan trọng (trùng không phân biệt hoa/thường)."""

    def __init__(self) -> None:
        self.users: dict[int, User] = {}
        self._next_id = 1
        self.calls: list[str] = []

    def insert(self, username, email, password_hash, display_name):
        for u in self.users.values():
            if u.username.lower() == username.lower():
                raise DuplicateError("Tên đăng nhập đã được sử dụng.")
            if u.email.lower() == email.lower():
                raise DuplicateError("Email đã được sử dụng.")
        user = User(self._next_id, username, email, password_hash, display_name)
        self.users[user.id] = user
        self._next_id += 1
        return replace(user)

    def get_by_id(self, user_id):
        user = self.users.get(user_id)
        return replace(user) if user else None

    def get_by_username_or_email(self, identifier):
        for u in self.users.values():
            if identifier.lower() in (u.username.lower(), u.email.lower()):
                return replace(u)
        return None

    def update_profile(self, user_id, display_name, email):
        for u in self.users.values():
            if u.id != user_id and u.email.lower() == email.lower():
                raise DuplicateError("Email đã được sử dụng.")
        user = self.users[user_id]
        user.display_name, user.email = display_name, email
        return replace(user)

    def update_password_hash(self, user_id, password_hash):
        self.calls.append("update_password_hash")
        self.users[user_id].password_hash = password_hash

    def record_failed_login(self, user_id, locked_until):
        user = self.users[user_id]
        user.failed_login_attempts += 1
        user.locked_until = locked_until
        return user.failed_login_attempts

    def record_successful_login(self, user_id):
        self.calls.append("record_successful_login")
        user = self.users[user_id]
        user.failed_login_attempts, user.locked_until = 0, None
        user.last_login_at = datetime(2030, 1, 1)

    def clear_login_failures(self, user_id):
        self.calls.append("clear_login_failures")
        user = self.users[user_id]
        user.failed_login_attempts, user.locked_until = 0, None


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 5, 1, 9, 0, 0)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kwargs) -> None:
        self.now += timedelta(**kwargs)


@pytest.fixture(autouse=True)
def fast_hashing(monkeypatch):
    monkeypatch.setattr(security, "PBKDF2_ITERATIONS", 1_000)


@pytest.fixture
def repo():
    return FakeUserRepository()


@pytest.fixture
def session():
    return SessionManager()


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def auth(repo, session, clock):
    return AuthService(repo, session, now=clock)  # type: ignore[arg-type]


@pytest.fixture
def an(auth):
    return auth.register("an_nguyen", "An@Example.com", "matkhau123", "  Nguyễn An ")


# ---------------------------------------------------------------- đăng ký
def test_register_normalises_and_hashes(auth, repo, an):
    assert an.username == "an_nguyen" and an.email == "an@example.com" and an.display_name == "Nguyễn An"
    assert an.password_hash != "matkhau123" and security.verify_password("matkhau123", an.password_hash)
    assert repo.users[an.id].password_hash == an.password_hash


def test_register_does_not_log_in(auth, session, an):
    assert not session.is_authenticated


@pytest.mark.parametrize(
    "kwargs,field",
    [
        ({"username": "a", "email": "a@x.vn", "password": "matkhau123"}, "username"),
        ({"username": "abc", "email": "khong-hop-le", "password": "matkhau123"}, "email"),
        ({"username": "abc", "email": "a@x.vn", "password": "123"}, "password"),
        ({"username": "abc", "email": "a@x.vn", "password": "matkhau123", "display_name": "x" * 101}, "display_name"),
    ],
)
def test_register_invalid_input(auth, repo, kwargs, field):
    with pytest.raises(ValidationError) as exc:
        auth.register(**kwargs)
    assert exc.value.field == field and not repo.users


def test_register_duplicate_username_or_email(auth, an):
    with pytest.raises(DuplicateError, match="Tên đăng nhập"):
        auth.register("AN_NGUYEN", "khac@example.com", "matkhau123")
    with pytest.raises(DuplicateError, match="Email"):
        auth.register("khac", "AN@example.COM", "matkhau123")


# ---------------------------------------------------------------- đăng nhập
def test_login_by_username_and_email(auth, session, an):
    assert auth.login("an_nguyen", "matkhau123").id == an.id
    assert session.current_user.id == an.id
    auth.logout()
    assert auth.login("AN@example.com", "matkhau123").id == an.id


def test_login_wrong_password_and_unknown_user_share_one_message(auth, an):
    with pytest.raises(AuthenticationError) as wrong:
        auth.login("an_nguyen", "sai-mat-khau1")
    with pytest.raises(AuthenticationError) as unknown:
        auth.login("khong_ton_tai", "matkhau123")
    assert str(wrong.value) == str(unknown.value) == "Tên đăng nhập hoặc mật khẩu không đúng"
    assert not isinstance(wrong.value, AccountLockedError)


@pytest.mark.parametrize("identifier,password", [("", "matkhau123"), ("an_nguyen", ""), ("  ", " ")])
def test_login_empty_input_is_generic_failure(auth, an, identifier, password):
    with pytest.raises(AuthenticationError, match="không đúng"):
        auth.login(identifier, password)


def test_login_failure_leaves_session_logged_out(auth, session, an):
    with pytest.raises(AuthenticationError):
        auth.login("an_nguyen", "sai-mat-khau1")
    assert not session.is_authenticated


def test_lock_after_five_failures_and_unlock_after_fifteen_minutes(auth, repo, clock, an):
    for _ in range(MAX_FAILED_ATTEMPTS - 1):
        with pytest.raises(AuthenticationError) as exc:
            auth.login("an_nguyen", "sai-mat-khau1")
        assert not isinstance(exc.value, AccountLockedError)
    with pytest.raises(AccountLockedError) as locked:
        auth.login("an_nguyen", "sai-mat-khau1")
    assert locked.value.locked_until == clock.now + timedelta(minutes=LOCK_MINUTES)

    # đang khoá: ngay cả mật khẩu ĐÚNG cũng bị từ chối, và không tăng thêm bộ đếm
    clock.advance(minutes=LOCK_MINUTES - 1)
    attempts = repo.users[an.id].failed_login_attempts
    with pytest.raises(AccountLockedError):
        auth.login("an_nguyen", "matkhau123")
    assert repo.users[an.id].failed_login_attempts == attempts

    # hết khoá: đăng nhập được và bộ đếm về 0
    clock.advance(minutes=1, seconds=1)
    assert auth.login("an_nguyen", "matkhau123").id == an.id
    assert repo.users[an.id].failed_login_attempts == 0 and repo.users[an.id].locked_until is None


def test_after_lock_expires_counter_restarts_from_zero(auth, repo, clock, an):
    for _ in range(MAX_FAILED_ATTEMPTS):
        with pytest.raises(AuthenticationError):
            auth.login("an_nguyen", "sai-mat-khau1")
    clock.advance(minutes=LOCK_MINUTES, seconds=1)
    with pytest.raises(AuthenticationError) as exc:  # sai một lần sau khi hết khoá: KHÔNG khoá lại ngay
        auth.login("an_nguyen", "sai-mat-khau1")
    assert not isinstance(exc.value, AccountLockedError)
    assert repo.users[an.id].failed_login_attempts == 1


def test_successful_login_resets_failure_counter(auth, repo, an):
    for _ in range(MAX_FAILED_ATTEMPTS - 1):
        with pytest.raises(AuthenticationError):
            auth.login("an_nguyen", "sai-mat-khau1")
    auth.login("an_nguyen", "matkhau123")
    assert repo.users[an.id].failed_login_attempts == 0
    assert "record_successful_login" in repo.calls


def test_login_rehashes_outdated_hash(auth, repo, an, monkeypatch):
    old_hash = repo.users[an.id].password_hash
    monkeypatch.setattr(security, "PBKDF2_ITERATIONS", 2_000)
    auth.login("an_nguyen", "matkhau123")
    new_hash = repo.users[an.id].password_hash
    assert new_hash != old_hash and new_hash.split("$")[1] == "2000"
    assert security.verify_password("matkhau123", new_hash)


def test_login_does_not_rehash_current_hash(auth, repo, an):
    auth.login("an_nguyen", "matkhau123")
    assert "update_password_hash" not in repo.calls


def test_logout(auth, session, an):
    auth.login("an_nguyen", "matkhau123")
    auth.logout()
    assert not session.is_authenticated


def test_nothing_sensitive_is_logged(auth, an, caplog):
    caplog.set_level("DEBUG")
    with pytest.raises(AuthenticationError):
        auth.login("an_nguyen", "sai-mat-khau1")
    auth.login("an_nguyen", "matkhau123")
    text = caplog.text
    assert "matkhau123" not in text and "sai-mat-khau1" not in text and "pbkdf2" not in text


# ---------------------------------------------------------------- đổi mật khẩu (AUTH-04)
def test_change_password_requires_login(auth, an):
    with pytest.raises(AuthenticationError, match="đăng nhập"):
        auth.change_password("matkhau123", "matkhaumoi456")


def test_change_password_then_old_fails_and_new_works(auth, an):
    auth.login("an_nguyen", "matkhau123")
    auth.change_password("matkhau123", "matkhaumoi456")
    auth.logout()
    with pytest.raises(AuthenticationError):
        auth.login("an_nguyen", "matkhau123")
    assert auth.login("an_nguyen", "matkhaumoi456").id == an.id


def test_change_password_wrong_old_counts_as_failed_attempt(auth, repo, an):
    auth.login("an_nguyen", "matkhau123")
    with pytest.raises(AuthenticationError, match="hiện tại không đúng"):
        auth.change_password("sai-mat-khau1", "matkhaumoi456")
    assert repo.users[an.id].failed_login_attempts == 1


def test_change_password_wrong_old_five_times_locks_account(auth, an):
    auth.login("an_nguyen", "matkhau123")
    for _ in range(MAX_FAILED_ATTEMPTS - 1):
        with pytest.raises(AuthenticationError):
            auth.change_password("sai-mat-khau1", "matkhaumoi456")
    with pytest.raises(AccountLockedError):
        auth.change_password("sai-mat-khau1", "matkhaumoi456")


def test_change_password_validates_new_and_must_differ(auth, repo, an):
    auth.login("an_nguyen", "matkhau123")
    with pytest.raises(ValidationError) as weak:
        auth.change_password("matkhau123", "ngan1")
    assert weak.value.field == "password"
    with pytest.raises(ValidationError) as same:
        auth.change_password("matkhau123", "matkhau123")
    assert same.value.field == "new_password"
    assert security.verify_password("matkhau123", repo.users[an.id].password_hash)


def test_change_password_success_clears_previous_failures(auth, repo, an):
    auth.login("an_nguyen", "matkhau123")
    with pytest.raises(AuthenticationError):
        auth.change_password("sai-mat-khau1", "matkhaumoi456")
    auth.change_password("matkhau123", "matkhaumoi456")
    assert repo.users[an.id].failed_login_attempts == 0


def test_change_password_for_deleted_account_ends_session(auth, repo, session, an):
    auth.login("an_nguyen", "matkhau123")
    del repo.users[an.id]
    with pytest.raises(AuthenticationError, match="không còn tồn tại"):
        auth.change_password("matkhau123", "matkhaumoi456")
    assert not session.is_authenticated


# ---------------------------------------------------------------- hồ sơ (AUTH-04)
def test_update_profile_refreshes_session_user(auth, session, an):
    auth.login("an_nguyen", "matkhau123")
    updated = auth.update_profile("  Tên Mới ", "Moi@Example.com")
    assert updated.display_name == "Tên Mới" and updated.email == "moi@example.com"
    assert session.current_user.shown_name == "Tên Mới"


def test_update_profile_blank_display_name_falls_back_to_username(auth, session, an):
    auth.login("an_nguyen", "matkhau123")
    auth.update_profile("   ", "an@example.com")
    assert session.current_user.display_name is None and session.current_user.shown_name == "an_nguyen"


def test_update_profile_duplicate_email_keeps_session_unchanged(auth, session, an):
    auth.register("binh", "binh@example.com", "matkhau123")
    auth.login("an_nguyen", "matkhau123")
    with pytest.raises(DuplicateError, match="Email"):
        auth.update_profile("An", "BINH@example.com")
    assert session.current_user.email == "an@example.com"


def test_update_profile_invalid_email_and_requires_login(auth, an):
    with pytest.raises(AuthenticationError):
        auth.update_profile("An", "a@x.vn")
    auth.login("an_nguyen", "matkhau123")
    with pytest.raises(ValidationError) as exc:
        auth.update_profile("An", "khong-hop-le")
    assert exc.value.field == "email"
