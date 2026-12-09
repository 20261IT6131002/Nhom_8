"""Bảng `pages` (+ cây Sub-items qua `parent_page_id`) — chủ sở hữu: TV-04 (API-01, API-04, API-05)."""

from __future__ import annotations

from ..models import Page, PageWithValues, ViewQuery
from .base import BaseRepository


class PageRepository(BaseRepository):
    def get(self, page_id: str) -> Page | None:
        raise NotImplementedError("API-01")

    def insert(self, page: Page, values: dict[str, dict] | None = None) -> Page:
        """Tạo Page + giá trị thuộc tính trong MỘT transaction. `task_code` do trigger MySQL sinh (`TASK-N`)."""
        raise NotImplementedError("API-01")

    def update(self, page_id: str, **changes) -> Page:
        raise NotImplementedError("API-01")

    def set_deleted(self, page_id: str, deleted: bool) -> None:
        raise NotImplementedError("API-01")

    def move(self, page_id: str, sort_order: float) -> None:
        """Cập nhật `sort_order` (fractional indexing) khi kéo thả."""
        raise NotImplementedError("API-01")

    def list_children(self, parent_page_id: str) -> list[Page]:
        """Sub-items trực tiếp; cây nhiều cấp dùng `WITH RECURSIVE` (xem `database/03_verify_queries_mysql.sql`)."""
        raise NotImplementedError("API-01")

    def query(self, query: ViewQuery) -> list[PageWithValues]:
        """Chạy truy vấn đã biên dịch bởi Filter/Sort Engine (API-04, API-05)."""
        raise NotImplementedError("API-04")
