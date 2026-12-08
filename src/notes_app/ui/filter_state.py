"""Bộ lọc hiện hành dùng chung cho Sidebar, SearchBar và NoteList.

Vấn đề: Sidebar (chọn sổ tay/thẻ) và SearchBar (từ khoá, sắp xếp) cùng góp vào MỘT `NoteQuery`.
Nếu mỗi widget tự tạo query mới thì widget này sẽ ghi đè bộ lọc của widget kia. Vì vậy mọi thay đổi
đi qua `FilterState.update(...)`: giữ nguyên các trường không nhắc tới, về trang 1 và phát `FILTER_CHANGED`.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from ..models import NoteQuery
from .events import EventBus, Events


class FilterState:
    def __init__(self, bus: EventBus) -> None:
        self._bus = bus
        self._query = NoteQuery()

    @property
    def query(self) -> NoteQuery:
        return self._query

    def update(self, **changes: Any) -> NoteQuery:
        """Đổi một vài trường của query hiện tại. Đổi bất kỳ bộ lọc nào ngoài `page` đều quay về trang 1.

        Ví dụ: `filters.update(notebook_id=3, uncategorized_only=False)`.
        Raises `TypeError` nếu tên trường không thuộc `NoteQuery`.
        """
        if "page" not in changes:
            changes["page"] = 1
        self._query = replace(self._query, **changes)
        self._bus.publish(Events.FILTER_CHANGED, query=self._query)
        return self._query

    def reset(self) -> NoteQuery:
        """Về bộ lọc mặc định ("Tất cả ghi chú")."""
        self._query = NoteQuery()
        self._bus.publish(Events.FILTER_CHANGED, query=self._query)
        return self._query
