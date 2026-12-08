from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from .tag import Tag


@dataclass
class Note:
    id: int
    user_id: int
    title: str = ""
    content: str = ""
    notebook_id: int | None = None
    color: str | None = None
    is_pinned: bool = False
    is_archived: bool = False
    deleted_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    tags: list[Tag] = field(default_factory=list)  # repo nạp khi cần (NOTE-01)

    @property
    def is_trashed(self) -> bool:
        return self.deleted_at is not None

    @property
    def display_title(self) -> str:
        return self.title.strip() or "(Không có tiêu đề)"

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> Note:
        data = {k: row[k] for k in cls.__dataclass_fields__ if k in row and k != "tags"}
        data["is_pinned"] = bool(data.get("is_pinned", False))
        data["is_archived"] = bool(data.get("is_archived", False))
        return cls(**data)


@dataclass
class NoteVersion:
    id: int
    note_id: int
    version_no: int
    title: str
    content: str
    created_at: datetime | None = None

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> NoteVersion:
        return cls(**{k: row[k] for k in cls.__dataclass_fields__ if k in row})
