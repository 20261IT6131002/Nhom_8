"""Khung nhúng Linked View trên trang Dashboard — chủ sở hữu: TV-02 (VIEW-05, US-02.2).

Mỗi khối có tên + biểu tượng ↗ (trỏ về Database gốc, không nhân bản dữ liệu), một View con (List/Board/...)
và trạng thái "mất nguồn dữ liệu" kèm nút khôi phục khi Database gốc nằm trong thùng rác (UC-02.2 E1).
"""

from __future__ import annotations

from tkinter import ttk

from ..callbacks import ViewCallbacks
from ..mock_props import ViewProps
from .layout_base import BaseLayoutView


class LinkedViewEmbed(ttk.Frame):
    task_code = "VIEW-05"

    def __init__(self, parent, callbacks: ViewCallbacks | None = None) -> None:
        super().__init__(parent)
        self.callbacks = callbacks or ViewCallbacks()
        self.inner: BaseLayoutView | None = None
        self._title = ttk.Label(self, text=f"↗ TODO({self.task_code}) Linked View", style="Muted.TLabel")
        self._title.pack(anchor="nw", padx=12, pady=12)

    def render(self, props: ViewProps, source_available: bool = True) -> None:
        """`source_available=False` → hiện thông báo mất nguồn + nút khôi phục (`on_linked_source_restore`)."""
        name = props.get("view", {}).get("name", "")
        self._title.configure(text=f"↗ TODO({self.task_code}) Linked View: {name}")
