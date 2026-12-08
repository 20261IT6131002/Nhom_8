"""Chủ sở hữu: TV-04 — nhiệm vụ ORG-04. Ô tìm kiếm (debounce ~300ms) + bộ lọc/sắp xếp nhanh.

Đổi bộ lọc bằng `ctx.filters.update(keyword=..., ...)` (tự phát FILTER_CHANGED).
"""

from __future__ import annotations

from ._placeholder import PlaceholderFrame


class SearchBar(PlaceholderFrame):
    def __init__(self, parent, ctx) -> None:
        super().__init__(parent, ctx, "Tìm kiếm", "ORG-04")
