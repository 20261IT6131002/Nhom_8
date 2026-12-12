"""Table View: cuộn ngang, đổi độ rộng cột, dòng Calculate chân cột (US-02.1, US-03.2);
hiện Sub-items dạng cây (VIEW-06).

Chủ sở hữu: TV-02 (VIEW-02).
"""

from __future__ import annotations

import tkinter as tk
from datetime import date
from tkinter import ttk
from typing import Any

from ..mock_props import ViewProps
from .record_tree import GROUP_PREFIX, RecordTree
from .value_format import (
    AGGREGATE_LABELS,
    available_functions,
    calculate,
    choice_value,
    display_text,
    option_choices,
    page_value,
    visible_columns,
)

EDITABLE_TEXT = frozenset({"title", "text", "url", "number", "date"})
FOOTER_HEIGHT = 26


class TableView(RecordTree):
    layout_type = "table"
    task_code = "VIEW-02"

    def __init__(self, parent, callbacks=None) -> None:
        super().__init__(parent, callbacks)
        self._columns: list[tuple[dict[str, Any], int]] = []  # (định nghĩa, độ rộng) theo thứ tự cột
        self._widths: dict[str, int] = {}  # property_id -> độ rộng hiện tại (px)
        self._resizing = False
        self._editor: ttk.Entry | None = None
        self.footer = tk.Frame(self, height=FOOTER_HEIGHT, background="#F6F8FA")
        self.footer.grid(row=2, column=0, sticky="ew")
        self.footer.grid_propagate(False)
        self._footer_cells: dict[str, tk.Label] = {}
        self.tree.bind("<Double-Button-1>", self._on_double_click, add="+")
        self.tree.bind("<ButtonPress-1>", self._on_press_resize, add="+")
        self.tree.bind("<ButtonRelease-1>", self._on_release_resize, add="+")
        self.tree.bind("<B1-Motion>", lambda _e: self._place_footer(), add="+")
        self.tree.bind("<Configure>", lambda _e: self._place_footer(), add="+")
        self.new_button.grid(row=3)

    # ----- cột -----
    def column_id(self, index: int) -> str:
        return "#0" if index == 0 else f"c{index}"

    def configure_columns(self, props: ViewProps) -> None:
        self._columns = visible_columns(props)
        # Title luôn ở cột cây (#0); các cột còn lại là `c1..cn`.
        others = [self.column_id(i) for i in range(1, len(self._columns))]
        self.tree.configure(columns=others, displaycolumns=others)
        for index, (prop, width) in enumerate(self._columns):
            cid = self.column_id(index)
            self.tree.heading(cid, text=prop["name"], anchor="w")
            self.tree.column(cid, width=width, minwidth=60, stretch=False, anchor="w")
            self._widths[prop["id"]] = width

    def row_text(self, page: dict[str, Any]) -> str:
        return page.get("title", "")

    def row_values(self, page: dict[str, Any]) -> tuple[str, ...]:
        return tuple(display_text(prop, page_value(page, prop)) for prop, _ in self._columns[1:])

    def group_values(self, group: dict[str, Any], pages: list[dict[str, Any]]) -> tuple[str, ...]:
        functions = self.aggregate_functions()
        out = []
        for prop, _ in self._columns[1:]:
            fn = functions.get(prop["id"])
            given = (group.get("aggregates") or {}).get(prop["id"])
            if given is not None:
                out.append(str(given))
            elif fn:
                out.append(calculate(prop, [page_value(p, prop) for p in pages], fn))
            else:
                out.append("")
        return tuple(out)

    # ----- chân cột (Calculate) -----
    def aggregate_functions(self) -> dict[str, str]:
        return dict(self.props.get("view", {}).get("aggregate_config") or {})

    def footer_text(self, prop: dict[str, Any]) -> str:
        """Nội dung ô Calculate của cột: `<Hàm> <giá trị>` hoặc gợi ý "Calculate" khi chưa chọn hàm."""
        fn = self.aggregate_functions().get(prop["id"])
        if not fn:
            return "Calculate"
        totals = self.props.get("totals") or {}
        if prop["id"] in totals:
            value = totals[prop["id"]]
        else:
            value = calculate(prop, [page_value(p, prop) for p in self.props.get("pages", [])], fn)
        return f"{AGGREGATE_LABELS.get(fn, fn)}  {value}"

    def after_render(self, props: ViewProps) -> None:
        for cell in self._footer_cells.values():
            cell.destroy()
        self._footer_cells = {}
        for prop, _ in self._columns:
            cell = tk.Label(
                self.footer, anchor="w", padx=8, cursor="hand2", background="#F6F8FA", foreground="#6E7781",
                font=("Segoe UI", 9),
            )
            cell.configure(text=self.footer_text(prop))
            cell.bind("<Button-1>", lambda e, p=prop: self._choose_function(e, p))
            self._footer_cells[prop["id"]] = cell
        self.update_idletasks()
        self._place_footer()

    def _on_xscroll(self, first: str, last: str) -> None:
        super()._on_xscroll(first, last)
        self._place_footer()

    def _place_footer(self) -> None:
        """Căn từng ô Calculate dưới đúng cột, bù theo độ cuộn ngang hiện tại."""
        total = sum(int(self.tree.column(self.column_id(i), "width")) for i in range(len(self._columns))) or 1
        offset = int(self.tree.xview()[0] * total)
        left = -offset
        for index, (prop, _) in enumerate(self._columns):
            width = int(self.tree.column(self.column_id(index), "width"))
            cell = self._footer_cells.get(prop["id"])
            if cell is not None:
                cell.place(x=left, y=0, width=width, height=FOOTER_HEIGHT)
            left += width

    def _choose_function(self, event: tk.Event, prop: dict[str, Any]) -> None:
        menu = tk.Menu(self, tearoff=False)
        for fn in available_functions(prop):
            menu.add_command(label=AGGREGATE_LABELS[fn], command=lambda f=fn: self.choose_function(prop, f))
        menu.add_separator()
        menu.add_command(label="Không tính", command=lambda: self.choose_function(prop, ""))
        menu.tk_popup(event.x_root, event.y_root)

    def choose_function(self, prop: dict[str, Any], function: str) -> None:
        self.callbacks.on_calculate_change(prop["id"], function)

    # ----- đổi độ rộng cột -----
    def _on_press_resize(self, event: tk.Event) -> None:
        self._resizing = self.tree.identify_region(event.x, event.y) == "separator"

    def _on_release_resize(self, _event: tk.Event) -> None:
        if not self._resizing:
            return
        self._resizing = False
        self.emit_column_widths()
        self._place_footer()

    def emit_column_widths(self) -> None:
        """Phát `on_column_resize` cho mỗi cột có độ rộng khác lần trước."""
        for index, (prop, _) in enumerate(self._columns):
            width = int(self.tree.column(self.column_id(index), "width"))
            if width != self._widths.get(prop["id"]):
                self._widths[prop["id"]] = width
                self.callbacks.on_column_resize(prop["id"], width)

    # ----- sửa ô trực tiếp -----
    def _prop_at(self, column: str) -> dict[str, Any] | None:
        """Cột `#0` là Title; `#n` (n ≥ 1) là cột thứ n trong `displaycolumns`, tức `self._columns[n]`."""
        index = int(column[1:])
        return self._columns[index][0] if 0 <= index < len(self._columns) else None

    def _on_double_click(self, event: tk.Event) -> None:
        iid = self.tree.identify_row(event.y)
        region = self.tree.identify_region(event.x, event.y)
        if not iid or iid.startswith(GROUP_PREFIX) or region not in ("cell", "tree"):
            return
        prop = self._prop_at(self.tree.identify_column(event.x))
        if prop is not None:
            self.begin_edit(iid, prop)

    def begin_edit(self, page_id: str, prop: dict[str, Any]) -> None:
        """Mở trình sửa phù hợp kiểu cột: Entry (chữ/số/ngày), menu nhãn (Status/Select), đảo ô tích (Checkbox)."""
        self.cancel_edit()
        page = next((p for p in self.props.get("pages", []) if p["id"] == page_id), None)
        if page is None:
            return
        kind = prop.get("type")
        current = page_value(page, prop)
        if kind == "checkbox":
            self.commit_edit(page_id, prop, {"checked": not (current or {}).get("checked")})
        elif kind in ("status", "select"):
            self._pick_option(page_id, prop)
        elif kind in EDITABLE_TEXT:
            self._open_entry(page_id, prop, current)

    def _column_of(self, prop: dict[str, Any]) -> str:
        index = next(i for i, (p, _) in enumerate(self._columns) if p["id"] == prop["id"])
        return self.column_id(index)

    def _open_entry(self, page_id: str, prop: dict[str, Any], current: dict[str, Any] | None) -> None:
        bbox = self.tree.bbox(page_id, self._column_of(prop))
        if not bbox:
            return
        x, y, width, height = bbox
        entry = ttk.Entry(self.tree)
        entry.insert(0, self._edit_text(prop, current))
        entry.place(x=x, y=y, width=max(width, 80), height=height)
        entry.focus_set()
        entry.selection_range(0, "end")
        entry.bind("<Return>", lambda _e: self.commit_text(page_id, prop, entry.get()))
        entry.bind("<Escape>", lambda _e: self.cancel_edit())
        entry.bind("<FocusOut>", lambda _e: self.cancel_edit())
        self._editor = entry

    def _edit_text(self, prop: dict[str, Any], value: dict[str, Any] | None) -> str:
        value = value or {}
        if prop.get("type") == "date":
            start, end = value.get("start") or "", value.get("end") or ""
            return f"{start} → {end}" if end and end != start else start
        if prop.get("type") == "number":
            return "" if value.get("number") is None else str(value["number"])
        return str(value.get("text", ""))

    def commit_text(self, page_id: str, prop: dict[str, Any], text: str) -> None:
        """Chuẩn hoá chữ người dùng gõ thành value_json rồi phát `on_cell_edit`; sai định dạng thì bỏ qua."""
        text = text.strip()
        kind = prop.get("type")
        value: dict[str, Any] | None
        if kind == "number":
            value = self._parse_number(text)
        elif kind == "date":
            value = self._parse_date(text)
        else:
            value = {"text": text}
        self.cancel_edit()
        if value is not None:
            self.commit_edit(page_id, prop, value)

    @staticmethod
    def _parse_number(text: str) -> dict[str, Any] | None:
        if not text:
            return {}
        try:
            number = float(text.replace(",", "."))
        except ValueError:
            return None
        return {"number": int(number) if number.is_integer() else number}

    @staticmethod
    def _parse_date(text: str) -> dict[str, Any] | None:
        if not text:
            return {}
        parts = [p.strip() for p in text.replace("→", "..").split("..")]
        try:
            start = date.fromisoformat(parts[0]).isoformat()
            end = date.fromisoformat(parts[1]).isoformat() if len(parts) > 1 and parts[1] else None
        except ValueError:
            return None
        return {"start": start, "end": end} if end else {"start": start}

    def _pick_option(self, page_id: str, prop: dict[str, Any]) -> None:
        bbox = self.tree.bbox(page_id, self._column_of(prop))
        menu = tk.Menu(self, tearoff=False)
        for option in option_choices(prop):
            menu.add_command(
                label=option["label"], command=lambda o=option: self.commit_edit(page_id, prop, choice_value(prop, o))
            )
        menu.add_separator()
        menu.add_command(label="Xoá giá trị", command=lambda: self.commit_edit(page_id, prop, {}))
        x, y = (self.tree.winfo_rootx() + bbox[0], self.tree.winfo_rooty() + bbox[1] + bbox[3]) if bbox else (0, 0)
        menu.tk_popup(x, y)

    def commit_edit(self, page_id: str, prop: dict[str, Any], value: dict[str, Any]) -> None:
        self.callbacks.on_cell_edit(page_id, prop["id"], value)

    def cancel_edit(self) -> None:
        editor, self._editor = self._editor, None
        if editor is not None:
            editor.destroy()
