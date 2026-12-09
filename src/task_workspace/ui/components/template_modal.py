"""Modal tạo/sửa Database Template — chủ sở hữu: TV-03 (CMP-05, US-05.1).

Đặt tên mẫu, gán sẵn giá trị thuộc tính, soạn cấu trúc Block mẫu (dùng `BlockEditor`), "Set as default" (UC-05.1 A1).
"""

from __future__ import annotations

from tkinter import ttk

from ..context import UIContext


class TemplateModal(ttk.Frame):
    task_code = "CMP-05"

    def __init__(self, parent, ctx: UIContext, database_id: str, template_id: str | None = None) -> None:
        super().__init__(parent)
        self.ctx, self.database_id, self.template_id = ctx, database_id, template_id
        ttk.Label(self, text=f"TODO({self.task_code}) Template modal", style="Muted.TLabel").pack(padx=12, pady=12)
