from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass
class Tag:
    id: int
    user_id: int
    name: str
    color: str | None = None
    created_at: datetime | None = None
    note_count: int | None = None

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> Tag:
        return cls(**{k: row[k] for k in cls.__dataclass_fields__ if k in row})
