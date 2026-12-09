"""Bảng `databases` — chủ sở hữu: TV-04 (API-01)."""

from __future__ import annotations

from ..models import DatabaseDef
from .base import BaseRepository


class DatabaseRepository(BaseRepository):
    def list_by_workspace(self, workspace_id: str, include_deleted: bool = False) -> list[DatabaseDef]:
        raise NotImplementedError("API-01")

    def get(self, database_id: str, include_deleted: bool = False) -> DatabaseDef | None:
        raise NotImplementedError("API-01")

    def insert(self, database: DatabaseDef) -> DatabaseDef:
        raise NotImplementedError("API-01")

    def update(self, database_id: str, **changes) -> DatabaseDef:
        raise NotImplementedError("API-01")

    def set_deleted(self, database_id: str, deleted: bool) -> None:
        """Xoá mềm / khôi phục (UC-02.2 E1: Linked View hiện nút khôi phục)."""
        raise NotImplementedError("API-01")
