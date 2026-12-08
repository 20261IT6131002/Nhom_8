"""Đối tượng truy vấn/phân trang dùng chung cho NoteRepository, NoteService và UI."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Generic, TypeVar

T = TypeVar("T")


class SortField(str, Enum):
    UPDATED_AT = "updated_at"
    CREATED_AT = "created_at"
    TITLE = "title"


@dataclass
class NoteQuery:
    """Bộ lọc danh sách ghi chú. Mặc định: ghi chú đang hoạt động (không lưu trữ, không ở thùng rác).

    Ghim (`is_pinned`) luôn được ưu tiên lên đầu bất kể `sort_by` (quy tắc nghiệp vụ, xem NOTE-01).
    """

    keyword: str | None = None
    notebook_id: int | None = None
    uncategorized_only: bool = False  # notebook_id IS NULL
    tag_ids: tuple[int, ...] = ()
    tag_match_all: bool = False  # False: có ÍT NHẤT 1 thẻ; True: có TẤT CẢ thẻ
    only_pinned: bool = False
    archived: bool = False  # True: chỉ xem mục Lưu trữ
    trashed: bool = False  # True: chỉ xem Thùng rác
    created_from: datetime | None = None
    created_to: datetime | None = None
    sort_by: SortField = SortField.UPDATED_AT
    ascending: bool = False
    page: int = 1
    page_size: int = 50


@dataclass
class Page(Generic[T]):
    items: list[T] = field(default_factory=list)
    total: int = 0
    page: int = 1
    page_size: int = 50

    @property
    def total_pages(self) -> int:
        return max(1, math.ceil(self.total / self.page_size)) if self.page_size else 1

    @property
    def has_next(self) -> bool:
        return self.page < self.total_pages
