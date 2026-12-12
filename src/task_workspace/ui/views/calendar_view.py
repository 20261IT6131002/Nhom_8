"""Calendar: lưới tháng/tuần, bản ghi đặt theo ngày của thuộc tính Date (US-02.1).

Chủ sở hữu: TV-02 (VIEW-04).
"""

from __future__ import annotations

import tkinter as tk
from datetime import date
from tkinter import ttk
from typing import Any

from ..callbacks import ViewCallbacks
from ..mock_props import ViewProps
from .dates import WEEKDAY_LABELS, date_property_id, month_grid, record_color, shift_anchor, split_dated
from .layout_base import BaseLayoutView
from .undated_panel import UndatedPanel

MODE_LABELS = {"month": "Tháng", "week": "Tuần"}
MAX_CHIPS = {"month": 3, "week": 12}
OUT_OF_MONTH, TODAY_BG = "#F6F8FA", "#DDF4FF"


class CalendarView(BaseLayoutView):
    layout_type = "calendar"
    task_code = "VIEW-04"

    def __init__(self, parent, callbacks: ViewCallbacks | None = None) -> None:
        super().__init__(parent, callbacks)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        bar = ttk.Frame(self, padding=(8, 6))
        bar.grid(row=0, column=0, sticky="ew")
        ttk.Button(bar, text="◀", width=3, command=lambda: self.shift(-1)).pack(side="left")
        ttk.Button(bar, text="Hôm nay", command=self.go_today).pack(side="left", padx=4)
        ttk.Button(bar, text="▶", width=3, command=lambda: self.shift(1)).pack(side="left")
        self.title_label = ttk.Label(bar, font=("Segoe UI", 12, "bold"))
        self.title_label.pack(side="left", padx=12)
        self.mode_box = ttk.Combobox(bar, state="readonly", width=8, values=list(MODE_LABELS.values()))
        self.mode_box.pack(side="right")
        self.mode_box.bind("<<ComboboxSelected>>", self._on_mode_picked)
        self.grid_frame = tk.Frame(self, background="#D0D7DE")
        self.grid_frame.grid(row=1, column=0, sticky="nsew", padx=8)
        self.undated = UndatedPanel(self, self.callbacks)
        self.undated.grid(row=2, column=0, sticky="ew")

        self.anchor: date = date.today()
        self.mode = "month"
        self._mode_from_config: str | None = None
        self.cells: dict[date, tk.Frame] = {}
        self.chips: dict[date, list[str]] = {}  # ngày -> id các bản ghi hiện trong ô (theo thứ tự)

    # ----- điều hướng -----
    def shift(self, step: int) -> None:
        self.anchor = shift_anchor(self.anchor, self.mode, step)
        self.render(self.props)

    def go_today(self) -> None:
        self.anchor = date.today()
        self.render(self.props)

    def set_mode(self, mode: str) -> None:
        if mode in MODE_LABELS and mode != self.mode:
            self.mode = mode
            self.render(self.props)

    def _on_mode_picked(self, _event: object = None) -> None:
        label = self.mode_box.get()
        self.set_mode(next((k for k, v in MODE_LABELS.items() if v == label), self.mode))

    # ----- vẽ -----
    def render(self, props: ViewProps) -> None:
        self.props = props
        configured = (props.get("view", {}).get("view_config") or {}).get("calendar_mode")
        if configured and configured != self._mode_from_config:  # chế độ do View lưu: áp dụng khi nó đổi
            self._mode_from_config = configured
            self.mode = configured if configured in MODE_LABELS else "month"
        self.mode_box.set(MODE_LABELS[self.mode])
        prop_id = date_property_id(props)
        dated, undated = split_dated(props.get("pages", []), prop_id)
        by_day: dict[date, list[tuple[dict[str, Any], date, date]]] = {}
        weeks = month_grid(self.anchor, self.mode)
        shown = {d for week in weeks for d in week}
        for page, start, end in dated:
            day = start
            while day <= end:
                if day in shown:
                    by_day.setdefault(day, []).append((page, start, end))
                day = date.fromordinal(day.toordinal() + 1)

        for child in self.grid_frame.winfo_children():
            child.destroy()
        self.cells, self.chips = {}, {}
        self.title_label.configure(
            text=f"Tháng {self.anchor.month}/{self.anchor.year}" if self.mode == "month"
            else f"Tuần {weeks[0][0].strftime('%d/%m')} – {weeks[0][-1].strftime('%d/%m/%Y')}"
        )
        for column in range(7):
            self.grid_frame.columnconfigure(column, weight=1, uniform="day")
            tk.Label(self.grid_frame, text=WEEKDAY_LABELS[column], background="#F6F8FA", font=("Segoe UI", 9, "bold"),
                     pady=3).grid(row=0, column=column, sticky="ew", padx=(0, 1), pady=(0, 1))
        for row, week in enumerate(weeks, start=1):
            self.grid_frame.rowconfigure(row, weight=1, uniform="week")
            for column, day in enumerate(week):
                cell = self._build_cell(day, by_day.get(day, []), prop_id)
                cell.grid(row=row, column=column, sticky="nsew", padx=(0, 1), pady=(0, 1))
                self.cells[day] = cell
        self.undated.show(undated)

    def _build_cell(self, day: date, entries: list[tuple[dict[str, Any], date, date]], prop_id: str | None) -> tk.Frame:
        outside = self.mode == "month" and day.month != self.anchor.month
        background = TODAY_BG if day == date.today() else (OUT_OF_MONTH if outside else "#FFFFFF")
        cell = tk.Frame(self.grid_frame, background=background)
        number = tk.Label(cell, text=str(day.day), background=background, anchor="e", padx=4,
                          foreground="#8C959F" if outside else "#1F2328", font=("Segoe UI", 9))
        number.pack(fill="x")
        limit = MAX_CHIPS[self.mode]
        self.chips[day] = [page["id"] for page, _, _ in entries[:limit]]
        for page, start, end in entries[:limit]:
            self._chip(cell, day, page, start, end).pack(fill="x", pady=1)
        if len(entries) > limit:
            tk.Label(cell, text=f"+{len(entries) - limit} nữa", background=background, foreground="#57606A",
                     anchor="w", padx=4, font=("Segoe UI", 8)).pack(fill="x")
        for widget in (cell, number):  # nhấp đúp vào ô trống: tạo bản ghi mới vào ngày đó
            widget.bind("<Double-Button-1>", lambda _e, d=day: self.create_on(d))
        return cell

    def _chip(self, parent: tk.Misc, day: date, page: dict[str, Any], start: date, end: date) -> tk.Label:
        """Chip của một bản ghi trong ô `day`. Bản ghi nhiều ngày hiện tên ở ngày đầu và đầu mỗi tuần, các ô còn lại
        chỉ là dải màu liền mạch (nối qua các ô)."""
        show_title = day == start or day.weekday() == 0 or self.mode == "week"
        text = (("◂ " if day != start else "") + page.get("title", "")) if show_title else ""
        chip = tk.Label(parent, text=text, background=record_color(self.props, page), anchor="w", padx=4,
                        font=("Segoe UI", 8), cursor="hand2")
        chip.bind("<Button-1>", lambda _e, p=page["id"]: self.callbacks.on_row_open(p))
        return chip

    def create_on(self, day: date) -> None:
        """`+ New` tại một ngày: bản ghi mới mang sẵn ngày đó ở thuộc tính Date của View."""
        prop_id = date_property_id(self.props)
        self.callbacks.on_page_create({prop_id: {"start": day.isoformat()}} if prop_id else {})
