from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass
class User:
    id: int
    username: str
    email: str
    password_hash: str
    display_name: str | None = None
    failed_login_attempts: int = 0
    locked_until: datetime | None = None
    last_login_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @property
    def shown_name(self) -> str:
        return self.display_name or self.username

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> User:
        """Tạo từ dict (cursor(dictionary=True)). Bỏ qua cột lạ."""
        return cls(**{k: row[k] for k in cls.__dataclass_fields__ if k in row})
