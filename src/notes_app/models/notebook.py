from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass
class Notebook:
    id: int
    user_id: int
    name: str
    color: str | None = None
    sort_order: int = 0
    created_at: datetime | None = None
    updated_at: datetime | None = None
    note_count: int | None = None  # chỉ có khi repo JOIN/COUNT; None = không biết

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> Notebook:
        return cls(**{k: row[k] for k in cls.__dataclass_fields__ if k in row})
