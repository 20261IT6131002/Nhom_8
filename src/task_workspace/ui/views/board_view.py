"""Board View (Kanban): cột theo Status/Select/Person, kéo thả thẻ → `on_card_drop`."""

from __future__ import annotations

import contextlib
import tkinter as tk
from dataclasses import dataclass, field
from tkinter import ttk
from typing import Any

from ..callbacks import ViewCallbacks
from ..mock_props import ViewProps
from ..theme import OPTION_COLORS
from .layout_base import BaseLayoutView
from .value_format import (
    NO_VALUE_LABEL,
    STATUS_GROUP_LABELS,
    STATUS_GROUP_ORDER,
    choice_value,
    display_text,
    option_choices,
    page_value,
)

GROUPABLE_TYPES = ("status", "select", "person")
COLUMN_WIDTH = 270
DRAG_THRESHOLD_PX = 5
STATUS_GROUP_COLORS = {"todo": "default", "in_progress": "blue", "complete": "green"}


@dataclass
class BoardColumn:
    key: Any
    label: str
    page_ids: list[str] = field(default_factory=list)
    color: str = "default"


def groupable_properties(props: ViewProps) -> list[dict[str, Any]]:
    return [p for p in props.get("properties", []) if p.get("type") in GROUPABLE_TYPES]


def group_property(props: ViewProps) -> dict[str, Any] | None:
    """Thuộc tính chia cột: `view_config.board_group_by_property_id`, mặc định là cột Status/Select/Person đầu."""
    candidates = groupable_properties(props)
    wanted = (props.get("view", {}).get("view_config") or {}).get("board_group_by_property_id")
    return next((p for p in candidates if p["id"] == wanted), candidates[0] if candidates else None)


def _page_key(prop: dict[str, Any], page: dict[str, Any]) -> Any:
    value = page_value(page, prop) or {}
    kind = prop["type"]
    if kind == "status":
        return value.get("group")
    if kind == "select":
        return value.get("option_id")
    return value.get("user_id") or (value.get("user_ids") or [None])[0]


def compute_columns(props: ViewProps) -> list[BoardColumn]:
    """Các cột Board theo `props` (hàm thuần, không cần Tk)."""
    prop = group_property(props)
    pages = props.get("pages", [])
    hide_empty = bool((props.get("view", {}).get("group_config") or {}).get("hide_empty_groups"))
    if props.get("groups"):
        columns = [BoardColumn(g.get("key"), g.get("label") or NO_VALUE_LABEL, list(g.get("page_ids", [])))
                   for g in props["groups"]]
    elif prop is None:
        columns = []
    else:
        columns = _group_pages(prop, pages)
    return [c for c in columns if c.page_ids or not hide_empty]


def _group_pages(prop: dict[str, Any], pages: list[dict[str, Any]]) -> list[BoardColumn]:
    if prop["type"] == "status":
        columns = [BoardColumn(g, STATUS_GROUP_LABELS[g], color=STATUS_GROUP_COLORS[g]) for g in STATUS_GROUP_ORDER]
    elif prop["type"] == "select":
        columns = [BoardColumn(o["id"], o["label"], color=o.get("color", "default")) for o in option_choices(prop)]
    else:
        seen: dict[Any, str] = {}
        for page in pages:
            key = _page_key(prop, page)
            if key is not None:
                seen.setdefault(key, display_text(prop, page_value(page, prop)) or str(key))
        columns = [BoardColumn(k, label) for k, label in seen.items()]
    by_key = {c.key: c for c in columns}
    empty = BoardColumn(None, NO_VALUE_LABEL)
    for page in pages:
        by_key.get(_page_key(prop, page), empty).page_ids.append(page["id"])
    return [*columns, empty]


def initial_values_for(prop: dict[str, Any], column: BoardColumn) -> dict[str, Any]:
    """`initial_values` của `on_page_create` khi bấm `+ New` trong một cột: bản ghi mới phải rơi đúng cột đó."""
    if column.key is None:
        return {}
    if prop["type"] == "status":
        option = next((o for o in option_choices(prop) if o["group"] == column.key), None)
        return {prop["id"]: choice_value(prop, option)} if option else {}
    if prop["type"] == "select":
        option = next((o for o in option_choices(prop) if o["id"] == column.key), None)
        return {prop["id"]: choice_value(prop, option)} if option else {}
    return {prop["id"]: {"user_id": column.key}}


class BoardView(BaseLayoutView):
    layout_type = "board"
    task_code = "VIEW-03"

    def __init__(self, parent, callbacks: ViewCallbacks | None = None) -> None:
        super().__init__(parent, callbacks)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        header = ttk.Frame(self, padding=(8, 6))
        header.grid(row=0, column=0, columnspan=2, sticky="ew")
        ttk.Label(header, text="Nhóm cột theo:").pack(side="left")
        self.group_picker = ttk.Combobox(header, state="readonly", width=24)
        self.group_picker.pack(side="left", padx=6)
        self.group_picker.bind("<<ComboboxSelected>>", self._on_group_picked)

        self.canvas = tk.Canvas(self, highlightthickness=0, background="#FFFFFF")
        self.hsb = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=self.hsb.set, yscrollcommand=self.vsb.set)
        self.canvas.grid(row=1, column=0, sticky="nsew")
        self.vsb.grid(row=1, column=1, sticky="ns")
        self.hsb.grid(row=2, column=0, sticky="ew")
        self.board = tk.Frame(self.canvas, background="#FFFFFF")
        self.canvas.create_window(0, 0, window=self.board, anchor="nw")
        self.board.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<MouseWheel>", self._on_mousewheel)
        self.canvas.bind("<Shift-MouseWheel>", self._on_shift_mousewheel)
        self.board.bind("<MouseWheel>", self._on_mousewheel)
        self.board.bind("<Shift-MouseWheel>", self._on_shift_mousewheel)

        self.columns: list[BoardColumn] = []
        self._column_frames: dict[Any, tk.Frame] = {}
        self._cards: dict[str, tk.Frame] = {}
        self._candidates: list[dict[str, Any]] = []
        self._group_prop: dict[str, Any] | None = None
        self._drag: dict[str, Any] | None = None

    def render(self, props: ViewProps) -> None:
        self.props = props
        self._candidates = groupable_properties(props)
        self._group_prop = group_property(props)
        self.group_picker.configure(values=[p["name"] for p in self._candidates])
        if self._group_prop is not None:
            self.group_picker.set(self._group_prop["name"])
        for child in self.board.winfo_children():
            child.destroy()
        self._column_frames, self._cards = {}, {}
        self.columns = compute_columns(props)
        if self._group_prop is None:
            tk.Label(self.board, text="Database chưa có thuộc tính Status, Select hoặc Person để chia cột.",
                     background="#FFFFFF", foreground="#6E7781", padx=16, pady=16).grid(row=0, column=0)
            return
        pages = {p["id"]: p for p in props.get("pages", [])}
        for index, column in enumerate(self.columns):
            frame = self._build_column(column, pages)
            frame.grid(row=0, column=index, sticky="n", padx=(8, 0), pady=8)
            self._column_frames[column.key] = frame

    def _on_mousewheel(self, event: tk.Event) -> None:
        if event.delta:
            self.canvas.yview_scroll(int(-event.delta / 120), "units")

    def _on_shift_mousewheel(self, event: tk.Event) -> None:
        if event.delta:
            self.canvas.xview_scroll(int(-event.delta / 120), "units")

    def _bind_scroll_recursive(self, widget: tk.Misc) -> None:
        widget.bind("<MouseWheel>", self._on_mousewheel, add="+")
        widget.bind("<Shift-MouseWheel>", self._on_shift_mousewheel, add="+")
        for child in widget.winfo_children():
            self._bind_scroll_recursive(child)

    def _build_column(self, column: BoardColumn, pages: dict[str, dict[str, Any]]) -> tk.Frame:
        shade = OPTION_COLORS.get(column.color, OPTION_COLORS["default"])
        frame = tk.Frame(self.board, width=COLUMN_WIDTH, background="#F6F8FA", highlightthickness=2,
                         highlightbackground="#E6EBF1")
        head = tk.Frame(frame, background=shade)
        head.pack(fill="x")
        tk.Label(head, text=column.label, background=shade, foreground="#1F2328",
                 font=("Segoe UI", 10, "bold"), anchor="w", padx=10, pady=6).pack(side="left")
        tk.Label(head, text=str(len(column.page_ids)), background=shade, foreground="#57606A",
                 font=("Segoe UI", 9, "bold"), padx=6).pack(side="left")
        add = tk.Label(head, text="+", background=shade, foreground="#1F2328", cursor="hand2",
                       font=("Segoe UI", 12, "bold"), padx=10)
        add.pack(side="right")
        add.bind("<Button-1>", lambda _e, c=column: self.add_card(c))
        body = tk.Frame(frame, background="#F6F8FA", width=COLUMN_WIDTH)
        body.pack(fill="both", expand=True, padx=8, pady=8)
        for page_id in column.page_ids:
            if page_id in pages:
                self._make_card(body, pages[page_id]).pack(fill="x", pady=4)
        tk.Frame(frame, width=COLUMN_WIDTH, height=1, background="#F6F8FA").pack()
        self._bind_scroll_recursive(frame)
        frame.body = body  # type: ignore[attr-defined]
        return frame

    def card_lines(self, page: dict[str, Any]) -> list[str]:
        """Các dòng thuộc tính trên thẻ: `view_config.card_properties`, mặc định 2 thuộc tính đầu có giá trị."""
        config = self.props.get("view", {}).get("view_config") or {}
        wanted = config.get("card_properties")
        props = [p for p in self.props.get("properties", []) if p.get("type") != "title"]
        if wanted is not None:
            props = [next((p for p in props if p["id"] == pid), None) for pid in wanted]
        lines = []
        for prop in props:
            if prop is None or (self._group_prop and prop["id"] == self._group_prop["id"]):
                continue
            text = display_text(prop, page_value(page, prop))
            if text:
                lines.append(f"{prop['name']}: {text}")
        return lines if wanted is not None else lines[:2]

    def _make_card(self, parent: tk.Misc, page: dict[str, Any]) -> tk.Frame:
        card = tk.Frame(
            parent, background="#FFFFFF", highlightthickness=1, highlightbackground="#D0D7DE", cursor="hand2"
        )
        widgets = [card]
        code = page.get("task_code")
        if code:
            code_lbl = tk.Label(
                card, text=str(code), background="#FFFFFF", foreground="#6E7781",
                font=("Segoe UI", 8, "bold"), anchor="w", padx=10, pady=2,
            )
            code_lbl.pack(fill="x", pady=(4, 0))
            widgets.append(code_lbl)
        title = tk.Label(card, text=page.get("title", ""), background="#FFFFFF", foreground="#1F2328",
                         font=("Segoe UI", 10, "bold"),
                         anchor="w", justify="left", wraplength=COLUMN_WIDTH - 40, padx=10, pady=4)
        title.pack(fill="x", pady=(0 if code else 4, 2))
        widgets.append(title)
        for line in self.card_lines(page):
            label = tk.Label(card, text=line, background="#FFFFFF", foreground="#57606A", anchor="w", padx=10,
                             font=("Segoe UI", 9))
            label.pack(fill="x", pady=1)
            widgets.append(label)
        tk.Frame(card, height=6, background="#FFFFFF").pack()
        for widget in widgets:
            widget.bind("<ButtonPress-1>", lambda e, p=page["id"]: self._on_press(e, p))
            widget.bind("<B1-Motion>", lambda e, p=page["id"]: self._on_motion(e, p))
            widget.bind("<ButtonRelease-1>", lambda e, p=page["id"]: self._on_release(e, p))
            widget.bind("<Enter>", lambda _e, c=card: c.configure(highlightbackground="#0969DA"))
            widget.bind("<Leave>", lambda _e, c=card: c.configure(highlightbackground="#D0D7DE"))
        self._cards[page["id"]] = card
        return card

    def _on_group_picked(self, _event: object = None) -> None:
        index = self.group_picker.current()
        if 0 <= index < len(self._candidates):
            self.callbacks.on_board_group_by_change(self._candidates[index]["id"])

    def add_card(self, column: BoardColumn) -> None:
        values = initial_values_for(self._group_prop, column) if self._group_prop else {}
        self.callbacks.on_page_create(values)

    def _on_press(self, event: tk.Event, page_id: str) -> None:
        self._drag = {"id": page_id, "x": event.x_root, "y": event.y_root, "active": False, "ghost": None, "over": None}

    def _on_motion(self, event: tk.Event, page_id: str) -> None:
        drag = self._drag
        if drag is None or drag["id"] != page_id:
            return
        if not drag["active"]:
            if abs(event.x_root - drag["x"]) + abs(event.y_root - drag["y"]) < DRAG_THRESHOLD_PX:
                return
            drag["active"] = True
            drag["ghost"] = self._make_ghost(page_id)
        ghost = drag["ghost"]
        ghost.geometry(f"+{event.x_root + 12}+{event.y_root + 8}")
        over = self.column_at(event.x_root, event.y_root)
        if over is not drag["over"]:
            self._highlight(drag["over"], False)
            self._highlight(over, True)
            drag["over"] = over

    def _on_release(self, event: tk.Event, page_id: str) -> None:
        drag, self._drag = self._drag, None
        if drag is None or drag["id"] != page_id:
            return
        if not drag["active"]:
            self.callbacks.on_row_open(page_id)
            return
        drag["ghost"].destroy()
        self._highlight(drag["over"], False)
        self.drop_card(page_id, event.x_root, event.y_root)

    def _make_ghost(self, page_id: str) -> tk.Toplevel:
        ghost = tk.Toplevel(self)
        ghost.overrideredirect(True)
        ghost.attributes("-topmost", True)
        with contextlib.suppress(tk.TclError):
            ghost.attributes("-alpha", 0.85)
        title = next((p.get("title", "") for p in self.props.get("pages", []) if p["id"] == page_id), "")
        tk.Label(ghost, text=title, background="#DDF4FF", relief="solid", borderwidth=1, padx=10, pady=6).pack()
        return ghost

    def _highlight(self, column: BoardColumn | None, on: bool) -> None:
        if column is not None and column.key in self._column_frames:
            self._column_frames[column.key].configure(highlightbackground="#0969DA" if on else "#F6F8FA")

    def column_at(self, x_root: int, y_root: int) -> BoardColumn | None:
        """Cột có dải ngang chứa `x_root` (và `y_root` nằm trong vùng Board); None nếu thả ngoài mọi cột."""
        top = self.canvas.winfo_rooty()
        if not top <= y_root <= top + self.canvas.winfo_height():
            return None
        for column in self.columns:
            frame = self._column_frames.get(column.key)
            if frame is not None and frame.winfo_rootx() <= x_root <= frame.winfo_rootx() + frame.winfo_width():
                return column
        return None

    def before_page_at(self, column: BoardColumn, y_root: int, dragged_id: str) -> str | None:
        """Thẻ đứng ngay SAU vị trí thả (None = thả xuống cuối cột)."""
        for page_id in column.page_ids:
            card = self._cards.get(page_id)
            if page_id == dragged_id or card is None:
                continue
            if y_root < card.winfo_rooty() + card.winfo_height() / 2:
                return page_id
        return None

    def drop_card(self, page_id: str, x_root: int, y_root: int) -> bool:
        """Xử lý thả thẻ; phát `on_card_drop` nếu cột/vị trí thật sự đổi. Thả ngoài cột → thẻ về chỗ cũ, không phát."""
        target = self.column_at(x_root, y_root)
        if target is None:
            return False
        before = self.before_page_at(target, y_root, page_id)
        source = next((c for c in self.columns if page_id in c.page_ids), None)
        if source is target:
            order = [p for p in target.page_ids if p != page_id]
            index = order.index(before) if before in order else len(order)
            if order[:index] + [page_id] + order[index:] == target.page_ids:
                return False
        self.callbacks.on_card_drop(page_id, target.key, before)
        return True
