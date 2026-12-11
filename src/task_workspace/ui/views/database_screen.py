"""Màn hình một Database: thanh Tab View + toolbar + vùng hiển thị layout — chủ sở hữu: TV-02 (VIEW-01, US-02.1).

Chọn tab → tạo layout tương ứng (`TableView`/`BoardView`/...) trong `canvas` và gọi `render(props)`.
Thanh công cụ có Filter / Sort / Group / Properties / + New; bấm sẽ gọi callback — popover do TV-03 (CMP-03, CMP-04).
Timeline/Calendar cần một thuộc tính Date làm trục thời gian: chưa chọn thì hiện lời nhắc thay vì layout.
"""

from __future__ import annotations

from tkinter import ttk
from typing import Any

from ..callbacks import ViewCallbacks
from ..mock_props import ViewProps
from .board_view import BoardView
from .calendar_view import CalendarView
from .database_toolbar import DatabaseToolbar
from .layout_base import BaseLayoutView
from .list_view import ListView
from .table_view import TableView
from .timeline_view import TimelineView
from .view_tabs import ViewTabBar

LAYOUTS: dict[str, type[BaseLayoutView]] = {
    "table": TableView,
    "list": ListView,
    "board": BoardView,
    "timeline": TimelineView,
    "calendar": CalendarView,
}
NEEDS_DATE_PROPERTY = frozenset({"timeline", "calendar"})


class DatePropertyPrompt(ttk.Frame):
    """Lời nhắc chọn thuộc tính Date khi Timeline/Calendar chưa có trục thời gian (UC-02.1 E1)."""

    def __init__(self, parent, callbacks: ViewCallbacks) -> None:
        super().__init__(parent, padding=32)
        self.callbacks = callbacks
        self._candidates: list[dict[str, Any]] = []
        self.message = ttk.Label(self, wraplength=480, justify="left")
        self.message.pack(anchor="w")
        self.picker = ttk.Combobox(self, state="readonly", width=32)
        self.button = ttk.Button(self, command=self.confirm)

    def show(self, properties: list[dict[str, Any]], layout: str) -> None:
        self._candidates = [p for p in properties if p.get("type") == "date"]
        name = "Timeline" if layout == "timeline" else "Calendar"
        if self._candidates:
            self.message.configure(text=f"{name} cần một thuộc tính Date làm trục thời gian. Hãy chọn thuộc tính:")
            self.picker.configure(values=[p["name"] for p in self._candidates])
            self.picker.current(0)
            self.picker.pack(anchor="w", pady=(12, 8))
            self.button.configure(text="Dùng thuộc tính này")
        else:
            self.message.configure(
                text=f"Database chưa có thuộc tính Date nên chưa thể dựng {name}. "
                "Hệ thống sẽ tạo một thuộc tính Date mới làm trục thời gian."
            )
            self.picker.pack_forget()
            self.button.configure(text="Tạo thuộc tính Date")
        self.button.pack(anchor="w", pady=(12, 0) if not self._candidates else 0)

    def confirm(self) -> None:
        """Chọn thuộc tính đang hiện; chuỗi rỗng nghĩa là "chưa có cột Date, nhờ Backend tạo" (API-03)."""
        if self._candidates:
            self.callbacks.on_date_property_pick(self._candidates[self.picker.current()]["id"])
        else:
            self.callbacks.on_date_property_pick("")


class DatabaseScreen(ttk.Frame):
    task_code = "VIEW-01"

    def __init__(self, parent, callbacks: ViewCallbacks | None = None) -> None:
        super().__init__(parent)
        self.callbacks = callbacks or ViewCallbacks()
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)

        self.toolbar = DatabaseToolbar(self, self.callbacks)
        self.toolbar.grid(row=0, column=0, sticky="ew")
        self.tabs = ViewTabBar(self, self.callbacks)
        self.tabs.grid(row=1, column=0, sticky="ew")
        ttk.Separator(self).grid(row=2, column=0, sticky="ew")
        self.canvas = ttk.Frame(self)
        self.canvas.grid(row=3, column=0, sticky="nsew")
        self.canvas.columnconfigure(0, weight=1)
        self.canvas.rowconfigure(0, weight=1)
        self.current: BaseLayoutView | None = None
        self.date_prompt = DatePropertyPrompt(self.canvas, self.callbacks)

    def render(self, props: ViewProps) -> None:
        view = props.get("view", {})
        layout = view.get("layout_type", "table")
        self.toolbar.set_database(props.get("database", {}).get("name", ""))
        self.tabs.set_views(props.get("views", []), view.get("id"))

        if layout in NEEDS_DATE_PROPERTY and not view.get("view_config", {}).get("date_property_id"):
            self._drop_layout()
            self.date_prompt.show(props.get("properties", []), layout)
            self.date_prompt.grid(row=0, column=0, sticky="nw")
            return
        self.date_prompt.grid_remove()
        if self.current is None or self.current.layout_type != layout:
            self._drop_layout()
            self.current = LAYOUTS[layout](self.canvas, self.callbacks)
            self.current.grid(row=0, column=0, sticky="nsew")
        self.current.render(props)

    def _drop_layout(self) -> None:
        if self.current is not None:
            self.current.destroy()
            self.current = None
