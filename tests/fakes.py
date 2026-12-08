"""Đối tượng giả dùng chung cho test (không cần MySQL)."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime

from notes_app.exceptions import DuplicateError
from notes_app.models import User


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
