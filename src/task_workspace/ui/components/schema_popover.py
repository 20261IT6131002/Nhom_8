"""Popover quản lý Schema cột — chủ sở hữu: TV-03 (CMP-03, US-01.1, UC-01.1).

Thêm/sửa/xoá/đổi kiểu thuộc tính; cấu hình nhãn Status theo 3 nhóm. Xoá cột phải hỏi xác nhận mất dữ liệu (E1);
cột Title gốc không có nút xoá. Gọi `ctx.services.schema` rồi phát `Events.SCHEMA_CHANGED`.
"""

from __future__ import annotations

from tkinter import ttk

from ..context import UIContext


class SchemaPopover(ttk.Frame):
    task_code = "CMP-03"

    def __init__(self, parent, ctx: UIContext, database_id: str) -> None:
        super().__init__(parent)
        self.ctx, self.database_id = ctx, database_id
        ttk.Label(self, text=f"TODO({self.task_code}) Schema popover", style="Muted.TLabel").pack(padx=12, pady=12)
