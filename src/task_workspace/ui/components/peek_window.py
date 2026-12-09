"""Cửa sổ chi tiết Task: Side Peek / Center Peek / Full Page — chủ sở hữu: TV-03 (CMP-02, US-01.2).

Gồm 3 phần: Tiêu đề, Bảng thuộc tính (dùng `property_cells`), Vùng soạn thảo khối (`block_editor`).
Mọi chỉnh sửa Properties lưu ngay (auto-save) và phát `Events.PAGE_UPDATED` để bảng bên ngoài
cập nhật không cần nút "Lưu".
"""

from __future__ import annotations

from tkinter import ttk

from ...models import OpenMode
from ..context import UIContext


class PeekWindow(ttk.Frame):
    task_code = "CMP-02"

    def __init__(self, parent, ctx: UIContext, page_id: str, mode: OpenMode = OpenMode.SIDE_PEEK) -> None:
        super().__init__(parent)
        self.ctx, self.page_id, self.mode = ctx, page_id, mode
        text = f"TODO({self.task_code}) Peek {mode.value}: {page_id}"
        ttk.Label(self, text=text, style="Muted.TLabel").pack(padx=12, pady=12)

    def set_mode(self, mode: OpenMode) -> None:
        """Chuyển Side peek ⇄ Center peek ⇄ Full page (UC-01.2 A1)."""
        raise NotImplementedError("CMP-02")
