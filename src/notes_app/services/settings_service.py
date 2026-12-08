"""Chủ sở hữu: TV-05 — nhiệm vụ APP-02. Lưu cài đặt người dùng vào bảng `user_settings` (JSON)."""

from __future__ import annotations

from typing import Any

from ..db import Database
from .session import SessionManager

DEFAULT_SETTINGS: dict[str, Any] = {
    "theme": "light",  # "light" | "dark"
    "font_size": 11,
    "autosave_seconds": 5,
    "confirm_before_delete": True,
}


class SettingsService:
    def __init__(self, db: Database, session: SessionManager) -> None:
        self._db = db
        self._session = session

    def get(self, key: str) -> Any:
        """Giá trị của người dùng hiện tại, rơi về DEFAULT_SETTINGS nếu chưa đặt."""
        raise NotImplementedError("APP-02")

    def set(self, key: str, value: Any) -> None:
        raise NotImplementedError("APP-02")

    def all(self) -> dict[str, Any]:
        raise NotImplementedError("APP-02")
