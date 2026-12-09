"""Bảng `database_views` (View gốc và Linked View) — chủ sở hữu: TV-04 (API-03)."""

from __future__ import annotations

from ..models import DatabaseView
from .base import BaseRepository


class ViewRepository(BaseRepository):
    def list_by_database(self, database_id: str) -> list[DatabaseView]:
        """View gốc (`is_linked_view = 0`) của một Database, theo `position`."""
        raise NotImplementedError("API-03")

    def list_by_host_page(self, host_page_id: str) -> list[DatabaseView]:
        """Linked View nhúng trên một Dashboard."""
        raise NotImplementedError("API-03")

    def get(self, view_id: str) -> DatabaseView | None:
        raise NotImplementedError("API-03")

    def insert(self, view: DatabaseView) -> DatabaseView:
        raise NotImplementedError("API-03")

    def update(self, view_id: str, **changes) -> DatabaseView:
        raise NotImplementedError("API-03")

    def delete(self, view_id: str) -> None:
        raise NotImplementedError("API-03")

    def reorder(self, ordered_view_ids: list[str]) -> None:
        """Ghi lại `position` sau khi kéo thả tab (US-02.1)."""
        raise NotImplementedError("API-03")
