"""Chủ sở hữu: TV-04 — nhiệm vụ ORG-03. Cây Sổ tay + Thẻ + mục Lưu trữ/Thùng rác.

Đổi bộ lọc bằng `ctx.filters.update(...)` (tự phát FILTER_CHANGED). Lắng nghe: NOTEBOOKS_CHANGED, TAGS_CHANGED.
"""

from __future__ import annotations

from ._placeholder import PlaceholderFrame


class Sidebar(PlaceholderFrame):
    def __init__(self, parent, ctx) -> None:
        super().__init__(parent, ctx, "Sổ tay & Thẻ", "ORG-03")
