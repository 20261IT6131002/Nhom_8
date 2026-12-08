"""Chủ sở hữu: TV-04 — nhiệm vụ ORG-01."""

from __future__ import annotations

from ..models import Notebook
from .base import BaseRepository


class NotebookRepository(BaseRepository):
    def insert(self, user_id: int, name: str, color: str | None = None) -> Notebook:
        """Raise `DuplicateError` nếu trùng tên trong cùng user."""
        raise NotImplementedError("ORG-01")

    def get_by_id(self, user_id: int, notebook_id: int) -> Notebook | None:
        raise NotImplementedError("ORG-01")

    def list_all(self, user_id: int, with_counts: bool = True) -> list[Notebook]:
        """Sắp theo `sort_order`, `name`; `note_count` chỉ đếm ghi chú chưa xoá/chưa lưu trữ."""
        raise NotImplementedError("ORG-01")

    def update(self, user_id: int, notebook_id: int, name: str, color: str | None) -> Notebook:
        raise NotImplementedError("ORG-01")

    def delete(self, user_id: int, notebook_id: int) -> None:
        """Ghi chú bên trong chuyển về Inbox (FK ON DELETE SET NULL), không bị xoá."""
        raise NotImplementedError("ORG-01")
