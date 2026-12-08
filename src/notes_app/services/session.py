"""Phiên đăng nhập hiện tại (một người dùng tại một thời điểm)."""

from __future__ import annotations

from ..exceptions import AuthenticationError
from ..models import User


class SessionManager:
    def __init__(self) -> None:
        self._user: User | None = None

    @property
    def is_authenticated(self) -> bool:
        return self._user is not None

    @property
    def current_user(self) -> User | None:
        return self._user

    def require_user(self) -> User:
        """Trả về user hiện tại hoặc ném `AuthenticationError` — dùng ở đầu mỗi thao tác cần đăng nhập."""
        if self._user is None:
            raise AuthenticationError("Bạn cần đăng nhập để thực hiện thao tác này.")
        return self._user

    def start(self, user: User) -> None:
        self._user = user

    def end(self) -> None:
        self._user = None
