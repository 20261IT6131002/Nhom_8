"""Bảng `database_templates` — chủ sở hữu: TV-05 (ENG-04)."""

from __future__ import annotations

from ..models import DatabaseTemplate
from .base import BaseRepository


class TemplateRepository(BaseRepository):
    def list_by_database(self, database_id: str) -> list[DatabaseTemplate]:
        raise NotImplementedError("ENG-04")

    def get(self, template_id: str) -> DatabaseTemplate | None:
        raise NotImplementedError("ENG-04")

    def get_default(self, database_id: str) -> DatabaseTemplate | None:
        """Mẫu `is_default = 1` — tự áp dụng khi bấm + New (UC-05.1 A1)."""
        raise NotImplementedError("ENG-04")

    def insert(self, template: DatabaseTemplate) -> DatabaseTemplate:
        raise NotImplementedError("ENG-04")

    def update(self, template_id: str, **changes) -> DatabaseTemplate:
        raise NotImplementedError("ENG-04")

    def delete(self, template_id: str) -> None:
        raise NotImplementedError("ENG-04")
