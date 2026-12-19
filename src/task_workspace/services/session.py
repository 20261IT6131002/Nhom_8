"""Người dùng hiện tại (đại diện cho biến động "Me")."""

from __future__ import annotations

from ..exceptions import TaskWorkspaceError
from ..models import User


class SessionManager:
    """Ứng dụng không có màn hình đăng nhập: người dùng hiện tại lấy từ `TW_CURRENT_USER_ID` khi khởi động."""

    def __init__(self) -> None:
        self._user: User | None = None

    @property
    def current_user(self) -> User | None:
        return self._user

    def require_user(self) -> User:
        if self._user is None:
            raise TaskWorkspaceError("Chưa chọn người dùng hiện tại (đặt TW_CURRENT_USER_ID trong .env).")
        return self._user

    def start(self, user: User) -> None:
        self._user = user

    def end(self) -> None:
        self._user = None
