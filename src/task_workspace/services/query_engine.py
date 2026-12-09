"""Sort, Group & Aggregate Engine — chủ sở hữu: TV-04 (API-05, UC-03.2)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..models import FilterGroup, PageWithValues, PropertyDefinition, ViewQuery
from ..repositories import PageRepository, PropertyRepository, ViewRepository
from .filter_engine import FilterEngine
from .session import SessionManager


@dataclass
class PageGroup:
    key: Any  # option_id / user_id / giá trị nhóm; None = nhóm "Không có giá trị"
    label: str
    pages: list[PageWithValues]
    aggregates: dict[str, Any]  # property_id -> kết quả hàm chân cột của riêng nhóm


@dataclass
class QueryResult:
    groups: list[PageGroup]  # không Group → đúng một nhóm key=None
    total_aggregates: dict[str, Any]  # chân cột toàn bảng


class QueryEngine:
    """Dùng `FilterEngine` để lọc, rồi sắp xếp đa tầng, gom nhóm và tính chân cột."""

    def __init__(
        self,
        pages: PageRepository,
        properties: PropertyRepository,
        views: ViewRepository,
        filters: FilterEngine,
        session: SessionManager,
    ) -> None:
        self._pages, self._properties, self._views, self._filters, self._session = (
            pages, properties, views, filters, session,
        )

    def run(self, query: ViewQuery) -> QueryResult:
        """Trả dữ liệu đã lọc → sắp xếp → gom nhóm → tính hàm chân cột (US-03.2, UC-03.2)."""
        raise NotImplementedError("API-05")

    def run_view(self, view_id: str) -> QueryResult:
        raise NotImplementedError("API-05")

    def defaults_for_new_page(
        self, filter_tree: FilterGroup, definitions: dict[str, PropertyDefinition]
    ) -> dict[str, dict]:
        """Giá trị điền sẵn để Task mới tạo trong View đang lọc KHÔNG biến mất ngay (US-03.1 AC, UC-03.1 A1).
        Vd. `Priority = High` → trả `{priority_id: {"option_id": "high", ...}}`."""
        raise NotImplementedError("API-05")
