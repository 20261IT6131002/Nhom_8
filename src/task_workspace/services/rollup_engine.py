"""Rollup Calculation Engine — chủ sở hữu: TV-05 (ENG-02, UC-04.1)."""

from __future__ import annotations

from typing import Any

from ..repositories import PageRepository, PropertyRepository, RelationRepository
from ..utils.event_bus import EventBus


class RollupEngine:
    """Lắng nghe `Hooks.PROPERTY_EDITED` / `RELATION_CHANGED` / `PAGE_DELETED` và tính lại mọi Rollup bị ảnh hưởng."""

    def __init__(
        self, relations: RelationRepository, properties: PropertyRepository, pages: PageRepository, hooks: EventBus
    ) -> None:
        self._relations, self._properties, self._pages, self._hooks = relations, properties, pages, hooks

    def attach(self) -> None:
        """Đăng ký các hook ở trên. Gọi một lần trong `bootstrap.build_container()`."""
        raise NotImplementedError("ENG-02")

    def compute(self, rollup_property_id: str, page_id: str) -> dict[str, Any]:
        """Giá trị Rollup của một bản ghi theo cấu hình của cột: Count, Percent checked, Percent per group
        (vd. 3/5 Task Complete = 60%), Sum, Earliest/Latest date.
        Không có bản ghi liên kết → 0%/rỗng, không chia cho 0."""
        raise NotImplementedError("ENG-02")

    def recompute_dependents(self, page_id: str, property_id: str) -> list[str]:
        """Tính lại Rollup của các bản ghi cha khi một bản ghi con đổi; trả danh sách `page_id` đã cập nhật."""
        raise NotImplementedError("ENG-02")
