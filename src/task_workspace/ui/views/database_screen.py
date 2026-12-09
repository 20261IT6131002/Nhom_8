"""Màn hình một Database: thanh Tab View + toolbar + vùng hiển thị layout — chủ sở hữu: TV-02 (VIEW-01, US-02.1).

Chọn tab → tạo layout tương ứng (`TableView`/`BoardView`/...) trong `canvas` và gọi `render(props)`.
Thanh công cụ có Filter / Sort / Group / Properties / + New; bấm sẽ gọi callback — popover do TV-03 (CMP-03, CMP-04).
"""

from __future__ import annotations

from tkinter import ttk

from ..callbacks import ViewCallbacks
from ..mock_props import ViewProps
from .board_view import BoardView
from .calendar_view import CalendarView
from .layout_base import BaseLayoutView
from .list_view import ListView
from .table_view import TableView
from .timeline_view import TimelineView

LAYOUTS: dict[str, type[BaseLayoutView]] = {
    "table": TableView,
    "list": ListView,
    "board": BoardView,
    "timeline": TimelineView,
    "calendar": CalendarView,
}


class DatabaseScreen(ttk.Frame):
    task_code = "VIEW-01"

    def __init__(self, parent, callbacks: ViewCallbacks | None = None) -> None:
        super().__init__(parent)
        self.callbacks = callbacks or ViewCallbacks()
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        self.tabs = ttk.Frame(self)  # TODO(VIEW-01): tab View, nút +, đổi tên, kéo thả sắp xếp thứ tự
        self.tabs.grid(row=0, column=0, sticky="ew")
        self.toolbar = ttk.Frame(self)  # TODO(VIEW-01): Filter / Sort / Group / Properties / + New
        self.toolbar.grid(row=1, column=0, sticky="ew")
        self.canvas = ttk.Frame(self)
        self.canvas.grid(row=2, column=0, sticky="nsew")
        self.canvas.columnconfigure(0, weight=1)
        self.canvas.rowconfigure(0, weight=1)
        self.current: BaseLayoutView | None = None

    def render(self, props: ViewProps) -> None:
        layout = props.get("view", {}).get("layout_type", "table")
        if self.current is None or self.current.layout_type != layout:
            if self.current is not None:
                self.current.destroy()
            self.current = LAYOUTS[layout](self.canvas, self.callbacks)
            self.current.grid(row=0, column=0, sticky="nsew")
        self.current.render(props)
