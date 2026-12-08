"""Chủ sở hữu: TV-02 — nhiệm vụ AUTH-01."""

from __future__ import annotations

from datetime import datetime

from ..models import User
from .base import BaseRepository


class UserRepository(BaseRepository):
    def insert(self, username: str, email: str, password_hash: str, display_name: str | None) -> User:
        """Raise `DuplicateError` nếu trùng username/email."""
        raise NotImplementedError("AUTH-01")

    def get_by_id(self, user_id: int) -> User | None:
        raise NotImplementedError("AUTH-01")

    def get_by_username_or_email(self, identifier: str) -> User | None:
        raise NotImplementedError("AUTH-01")

    def update_profile(self, user_id: int, display_name: str | None, email: str) -> User:
        raise NotImplementedError("AUTH-01")

    def update_password_hash(self, user_id: int, password_hash: str) -> None:
        raise NotImplementedError("AUTH-01")

    def record_failed_login(self, user_id: int, locked_until: datetime | None) -> int:
        """Tăng `failed_login_attempts`, đặt `locked_until`; trả về số lần sai hiện tại."""
        raise NotImplementedError("AUTH-01")

    def record_successful_login(self, user_id: int) -> None:
        """Reset `failed_login_attempts`, `locked_until`; cập nhật `last_login_at`."""
        raise NotImplementedError("AUTH-01")
