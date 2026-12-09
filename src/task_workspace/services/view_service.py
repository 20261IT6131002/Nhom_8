"""Cấu hình Database Views và Linked View — chủ sở hữu: TV-04 (API-03, UC-02.1, UC-02.2)."""

from __future__ import annotations

from ..models import DatabaseView, LayoutType
from ..repositories import DatabaseRepository, PropertyRepository, ViewRepository
from .session import SessionManager


class ViewService:
    def __init__(
        self,
        views: ViewRepository,
        databases: DatabaseRepository,
        properties: PropertyRepository,
        session: SessionManager,
    ) -> None:
        self._views, self._databases, self._properties, self._session = views, databases, properties, session

    def list_views(self, database_id: str) -> list[DatabaseView]:
        raise NotImplementedError("API-03")

    def create_view(self, database_id: str, name: str, layout: LayoutType) -> DatabaseView:
        """Timeline/Calendar khi Database chưa có cột Date → tự tạo cột Date làm trục (UC-02.1 E1)."""
        raise NotImplementedError("API-03")

    def update_view_config(self, view_id: str, **changes) -> DatabaseView:
        """Cập nhật layout, properties visibility, filter/sort/group/aggregate. Với Linked View chỉ sửa chính nó."""
        raise NotImplementedError("API-03")

    def reorder_views(self, database_id: str, ordered_view_ids: list[str]) -> None:
        raise NotImplementedError("API-03")

    def delete_view(self, view_id: str) -> None:
        raise NotImplementedError("API-03")

    def create_linked_view(
        self, host_page_id: str, source_database_id: str, name: str, layout: LayoutType
    ) -> DatabaseView:
        """Linked View không nhân bản dữ liệu: `database_id` trỏ thẳng Database gốc (US-02.2 AC)."""
        raise NotImplementedError("API-03")

    def resolve_linked_source(self, view_id: str) -> tuple[DatabaseView, bool]:
        """Trả `(view, source_available)`; `False` khi Database gốc đã vào thùng rác (UC-02.2 E1)."""
        raise NotImplementedError("API-03")
