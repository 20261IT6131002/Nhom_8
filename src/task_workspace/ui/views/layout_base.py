"""Lớp cha của các View hiển thị dữ liệu — chủ sở hữu: TV-02.

Quy ước: View CHỈ vẽ theo `ViewProps` nhận được và gọi `self.callbacks.on_*`; không import service/repository.
Lớp con ghi đè `render(props)` (và không cần gọi `super().render`).
"""

from __future__ import annotations

from tkinter import ttk

from ..callbacks import ViewCallbacks
from ..mock_props import ViewProps


class BaseLayoutView(ttk.Frame):
    layout_type = "table"
    task_code = "VIEW-00"  # mã nhiệm vụ hiện thực lớp này; thay trong lớp con

    def __init__(self, parent, callbacks: ViewCallbacks | None = None) -> None:
        super().__init__(parent)
        self.callbacks = callbacks or ViewCallbacks()
        self.props: ViewProps = {}
        self._summary: ttk.Label | None = None

    def render(self, props: ViewProps) -> None:
        """Vẽ lại toàn bộ theo `props`. Bản mặc định chỉ hiện số bản ghi (lớp con ghi đè khi hiện thực)."""
        self.props = props
        if self._summary is None:
            self._summary = ttk.Label(self, style="Muted.TLabel")
            self._summary.pack(anchor="nw", padx=12, pady=12)
        count = len(props.get("pages", []))
        self._summary.configure(text=f"TODO({self.task_code}) — {self.layout_type}: {count} bản ghi (Mock Props)")
