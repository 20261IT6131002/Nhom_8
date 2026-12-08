"""Chủ sở hữu: TV-03 — nhiệm vụ NOTE-03. Danh sách ghi chú (ghim lên đầu, phân trang).

Lắng nghe: FILTER_CHANGED (đọc `ctx.filters.query`), NOTES_CHANGED, NOTE_SAVED. Phát: NOTE_SELECTED.
"""

from __future__ import annotations

from ._placeholder import PlaceholderFrame


class NoteList(PlaceholderFrame):
    def __init__(self, parent, ctx) -> None:
        super().__init__(parent, ctx, "Ghi chú", "NOTE-03")
