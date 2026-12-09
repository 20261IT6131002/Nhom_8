"""Trình soạn thảo Block tối giản — chủ sở hữu: TV-03 (CMP-02, US-01.2).

Hỗ trợ Text, Heading 1–3, To-do list (gõ `[]` để tạo), Bulleted list, Toggle;
lưu từng thao tác qua `ctx.services.blocks`.
"""

from __future__ import annotations

from tkinter import ttk

from ..context import UIContext


class BlockEditor(ttk.Frame):
    task_code = "CMP-02"

    def __init__(self, parent, ctx: UIContext, page_id: str) -> None:
        super().__init__(parent)
        self.ctx, self.page_id = ctx, page_id
        ttk.Label(self, text=f"TODO({self.task_code}) Block editor", style="Muted.TLabel").pack(padx=12, pady=12)
