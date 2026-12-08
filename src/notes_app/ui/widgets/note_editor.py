"""Chủ sở hữu: TV-03 — nhiệm vụ NOTE-04 (soạn thảo) và NOTE-05 (tự lưu, lịch sử).

Lắng nghe: NOTE_SELECTED. Phát: NOTE_SAVED, NOTE_DELETED, NOTES_CHANGED.
"""

from __future__ import annotations

from ._placeholder import PlaceholderFrame


class NoteEditor(PlaceholderFrame):
    def __init__(self, parent, ctx) -> None:
        super().__init__(parent, ctx, "Soạn thảo", "NOTE-04")
