"""Timeline (Gantt): thanh công việc theo trục ngày, kéo giãn 2 đầu → `on_date_range_resize`;
vẽ mũi tên Dependencies (VIEW-06).

Chủ sở hữu: TV-02 (VIEW-04).
"""

from __future__ import annotations

import tkinter as tk
from datetime import date, timedelta
from tkinter import ttk
from typing import Any

from ..callbacks import ViewCallbacks
from ..mock_props import ViewProps
from .dates import date_property_id, move_range, ordered_with_depth, record_color, split_dated
from .layout_base import BaseLayoutView
from .undated_panel import UndatedPanel
from .value_format import NO_VALUE_LABEL

DAY_PX = {"week": 36, "month": 12}
ROW_H = 30
HEADER_H = 44
LABEL_W = 230
EDGE_PX = 7  # vùng bắt mép trái/phải của thanh để kéo giãn
BAR_PAD = 5
DOT_R = 5  # bán kính điểm nối tròn
DOT_OFFSET = 10  # điểm nối nằm cách cạnh phải thanh (px) để không lẫn với vùng kéo giãn
MARGIN_BEFORE_DAYS = 3
MARGIN_AFTER_DAYS = 14
MIN_SPAN_DAYS = 30
BG, GRID, WEEKEND, TODAY = "#FFFFFF", "#E6E8EB", "#F6F8FA", "#D1242F"
MONTH_NAMES = ("", "Th1", "Th2", "Th3", "Th4", "Th5", "Th6", "Th7", "Th8", "Th9", "Th10", "Th11", "Th12")


def timeline_range(spans: list[tuple[date, date]], today: date) -> tuple[date, date]:
    """Khoảng ngày của trục: bao hết các thanh và "hôm nay", chừa lề, tối thiểu `MIN_SPAN_DAYS` ngày."""
    points = [d for span in spans for d in span] + [today]
    first = min(points) - timedelta(days=MARGIN_BEFORE_DAYS)
    last = max(points) + timedelta(days=MARGIN_AFTER_DAYS)
    if (last - first).days < MIN_SPAN_DAYS:
        last = first + timedelta(days=MIN_SPAN_DAYS)
    return first, last


def hit_zone(x: float, left: float, right: float) -> str:
    """Điểm bấm `x` trên thanh [left, right] thuộc mép trái (`start`), mép phải (`end`) hay thân (`move`)."""
    width = right - left
    edge = min(EDGE_PX, width / 3)
    if x <= left + edge:
        return "start"
    if x >= right - edge:
        return "end"
    return "move"


def dependency_path(
    blocking: tuple[float, float, float, float], blocked: tuple[float, float, float, float], gap: float = 12
) -> list[float]:
    """Đường nối mũi tên từ cạnh phải thanh chặn tới cạnh trái thanh bị chặn: danh sách toạ độ phẳng x0, y0, x1, y1…

    Thanh bị chặn nằm hẳn bên phải → đi ngang rồi gập xuống/lên một lần. Hai thanh chồng nhau về ngày → đi vòng:
    ra phải, xuống rãnh giữa hai dòng, lùi qua trái thanh đích rồi mới vào cạnh trái (không cắt qua thân thanh).
    """
    x1, y1, x2, y2 = blocking
    bx1, by1, _, by2 = blocked
    start_y, end_y = (y1 + y2) / 2, (by1 + by2) / 2
    out_x = x2 + gap
    if bx1 >= out_x + gap:
        mid_x = (x2 + bx1) / 2 if bx1 - x2 > 2 * gap else out_x
        return [x2, start_y, mid_x, start_y, mid_x, end_y, bx1, end_y]
    lane_y = (y2 + by1) / 2 if by1 >= y2 else (y1 + by2) / 2
    if abs(by1 - y1) < 1:  # cùng một dòng: đi vòng dưới hai thanh
        lane_y = y2 + 4
    in_x = bx1 - gap
    return [x2, start_y, out_x, start_y, out_x, lane_y, in_x, lane_y, in_x, end_y, bx1, end_y]


class TimelineView(BaseLayoutView):
    layout_type = "timeline"
    task_code = "VIEW-04"

    def __init__(self, parent, callbacks: ViewCallbacks | None = None) -> None:
        super().__init__(parent, callbacks)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(1, weight=1)
        self.header = tk.Canvas(self, height=HEADER_H, width=1, background=BG, highlightthickness=0)
        self.labels = tk.Canvas(self, width=LABEL_W, background=BG, highlightthickness=0)
        self.chart = tk.Canvas(self, background=BG, highlightthickness=0)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self._yview)
        self.hsb = ttk.Scrollbar(self, orient="horizontal", command=self._xview)
        self.chart.configure(xscrollcommand=self._on_xscroll, yscrollcommand=self._on_yscroll)
        tk.Frame(self, width=LABEL_W, height=HEADER_H, background=BG).grid(row=0, column=0, sticky="nsew")
        self.header.grid(row=0, column=1, sticky="ew")
        self.labels.grid(row=1, column=0, sticky="ns")
        self.chart.grid(row=1, column=1, sticky="nsew")
        self.vsb.grid(row=1, column=2, sticky="ns")
        self.hsb.grid(row=2, column=1, sticky="ew")
        self.undated = UndatedPanel(self, self.callbacks)
        self.undated.grid(row=3, column=0, columnspan=3, sticky="ew")

        self.today: date = date.today()
        self.origin: date = self.today
        self.day_px = DAY_PX["week"]
        self.bars: dict[str, tuple[float, float, float, float]] = {}  # page_id -> (x1, y1, x2, y2) trên `chart`
        self.spans: dict[str, tuple[date, date]] = {}
        self._collapsed: set[Any] = set()
        self._group_hits: dict[int, Any] = {}
        self._drag: dict[str, Any] | None = None
        self._link: dict[str, Any] | None = None  # đang kéo điểm nối để tạo Dependency
        self._first_render = True
        self._chart_width = 0
        self.chart.bind("<ButtonPress-1>", self._on_press)
        self.chart.bind("<B1-Motion>", self._on_motion)
        self.chart.bind("<ButtonRelease-1>", self._on_release)
        self.chart.bind("<Motion>", self._on_hover)
        self.labels.bind("<Button-1>", self._on_label_click)
        for canvas in (self.chart, self.labels):
            canvas.bind("<MouseWheel>", self._on_wheel)

    # ----- cuộn đồng bộ -----
    def _yview(self, *args: Any) -> None:
        self.chart.yview(*args)
        self.labels.yview(*args)

    def _xview(self, *args: Any) -> None:
        self.chart.xview(*args)
        self.header.xview(*args)

    def _on_xscroll(self, first: str, last: str) -> None:
        self.hsb.set(first, last)
        self.header.xview_moveto(first)

    def _on_yscroll(self, first: str, last: str) -> None:
        self.vsb.set(first, last)
        self.labels.yview_moveto(first)

    def _on_wheel(self, event: tk.Event) -> None:
        self._yview("scroll", -1 if event.delta > 0 else 1, "units")

    # ----- toạ độ ↔ ngày -----
    def x_of(self, day: date) -> float:
        return (day - self.origin).days * self.day_px

    def day_at(self, x: float) -> date:
        return self.origin + timedelta(days=int(x // self.day_px))

    # ----- vẽ -----
    def render(self, props: ViewProps) -> None:
        self.props = props
        self.today = date.today()
        config = props.get("view", {}).get("view_config") or {}
        self.day_px = DAY_PX.get(config.get("timeline_scale", "week"), DAY_PX["week"])
        prop_id = date_property_id(props)
        pages = props.get("pages", [])
        dated, undated = split_dated(pages, prop_id)
        self.spans = {p["id"]: (s, e) for p, s, e in dated}
        first, last = timeline_range([(s, e) for _, s, e in dated], self.today)
        self.origin = first
        total_days = (last - first).days + 1

        rows = self._build_rows(props, dated)
        for canvas in (self.chart, self.labels, self.header):
            canvas.delete("all")
        self.bars, self._group_hits = {}, {}
        width, height = total_days * self.day_px, max(len(rows) * ROW_H, 1)
        self._chart_width = width
        self._draw_axis(first, total_days, width, height)
        for index, (kind, item, depth) in enumerate(rows):
            self._draw_row(index, kind, item, depth, props)
        self.draw_extras(props)
        self.chart.configure(scrollregion=(0, 0, width, height))
        self.header.configure(scrollregion=(0, 0, width, HEADER_H))
        self.labels.configure(scrollregion=(0, 0, LABEL_W, height))
        self.undated.show(undated)
        if self._first_render:
            self._first_render = False
            self.update_idletasks()
            # Mở từ đầu trục; chỉ cuộn tới "hôm nay" khi nó nằm ngoài vùng nhìn thấy.
            today_x = self.x_of(self.today)
            visible = self.chart.winfo_width()
            if today_x > visible - 60:
                self.chart.xview_moveto(max(today_x - 120, 0) / max(width, 1))

    def dependencies_on(self) -> bool:
        """Chỉ vẽ/cho nối Dependencies khi Database bật `dependencies_enabled` và View không tắt `show_dependencies`."""
        enabled = bool(self.props.get("database", {}).get("dependencies_enabled"))
        return enabled and (self.props.get("view", {}).get("view_config") or {}).get("show_dependencies") is not False

    def draw_extras(self, props: ViewProps) -> None:
        self._draw_dependencies()

    def _draw_dependencies(self) -> None:
        """Vẽ lại mọi mũi tên Dependency theo vị trí thanh hiện tại (gọi lại khi thanh đang được kéo giãn)."""
        self.chart.delete("dep")
        if not self.dependencies_on():
            return
        for dep in self.props.get("dependencies", []):
            blocking, blocked = self.bars.get(dep["blocking_page_id"]), self.bars.get(dep["blocked_page_id"])
            if blocking is None or blocked is None:
                continue
            tag = f"dep:{dep['blocking_page_id']}:{dep['blocked_page_id']}"
            self.chart.create_line(
                *dependency_path(blocking, blocked), arrow="last", fill="#57606A", width=1.5, joinstyle="round",
                tags=("dep", tag),
            )

    def _build_rows(
        self, props: ViewProps, dated: list[tuple[dict[str, Any], date, date]]
    ) -> list[tuple[str, Any, int]]:
        """Danh sách dòng: `("group", nhóm, 0)` hoặc `("page", bản ghi, độ sâu)`; bản ghi thiếu ngày không có thanh."""
        pages = props.get("pages", [])
        nested = bool(props.get("database", {}).get("sub_items_enabled"))
        by_id = {p["id"]: p for p in pages}
        rows: list[tuple[str, Any, int]] = []
        groups = props.get("groups") or []
        hide_empty = bool((props.get("view", {}).get("group_config") or {}).get("hide_empty_groups"))
        dated_ids = {p["id"] for p, _, _ in dated}
        if not groups:
            return [("page", p, d) for p, d in ordered_with_depth([p for p in pages if p["id"] in dated_ids], nested)]
        for group in groups:
            members = [by_id[i] for i in group.get("page_ids", []) if i in dated_ids]
            if hide_empty and not members:
                continue
            rows.append(("group", {**group, "count": len(members)}, 0))
            if group.get("key") not in self._collapsed:
                rows.extend(("page", p, d) for p, d in ordered_with_depth(members, nested))
        return rows

    def _draw_axis(self, first: date, total_days: int, width: float, height: float) -> None:
        pad = self.day_px
        for offset in range(total_days):
            day = first + timedelta(days=offset)
            x = offset * pad
            if day.weekday() >= 5 and pad >= DAY_PX["week"]:
                self.chart.create_rectangle(x, 0, x + pad, height, fill=WEEKEND, outline="")
            if day.day == 1:
                self.header.create_text(x + 4, 12, text=f"{MONTH_NAMES[day.month]} {day.year}", anchor="w",
                                        font=("Segoe UI", 9, "bold"))
            if pad >= DAY_PX["week"] or day.weekday() == 0:
                self.header.create_text(x + pad / 2 if pad >= DAY_PX["week"] else x + 2, 32, text=str(day.day),
                                        anchor="center" if pad >= DAY_PX["week"] else "w", font=("Segoe UI", 8),
                                        fill="#57606A")
            if day.weekday() == 0 or day.day == 1:
                self.chart.create_line(x, 0, x, height, fill=GRID)
        if first.day != 1 and (first + timedelta(days=4)).month == first.month:  # tránh đè nhãn tháng kế tiếp
            self.header.create_text(4, 12, text=f"{MONTH_NAMES[first.month]} {first.year}", anchor="w",
                                    font=("Segoe UI", 9, "bold"))
        today_x = self.x_of(self.today) + pad / 2
        self.chart.create_line(today_x, 0, today_x, height, fill=TODAY, width=2, tags="today")
        self.header.create_line(today_x, HEADER_H - 6, today_x, HEADER_H, fill=TODAY, width=2)
        self.header.create_line(0, HEADER_H - 1, width, HEADER_H - 1, fill=GRID)

    def _draw_row(self, index: int, kind: str, item: dict[str, Any], depth: int, props: ViewProps) -> None:
        top = index * ROW_H
        self.chart.create_line(0, top + ROW_H, self._chart_width, top + ROW_H, fill=GRID)
        if kind == "group":
            collapsed = item.get("key") in self._collapsed
            arrow = "▸" if collapsed else "▾"
            text = f"{arrow} {item.get('label') or NO_VALUE_LABEL}  ({item['count']})"
            self.labels.create_rectangle(0, top, LABEL_W, top + ROW_H, fill=WEEKEND, outline="")
            self.labels.create_text(8, top + ROW_H / 2, text=text, anchor="w", font=("Segoe UI", 9, "bold"))
            self._group_hits[index] = item.get("key")
            return
        page = item
        self.labels.create_text(8 + depth * 16, top + ROW_H / 2, text=page.get("title", ""), anchor="w",
                                font=("Segoe UI", 9), width=LABEL_W - 16 - depth * 16)
        start, end = self.spans[page["id"]]
        x1 = self.x_of(start) + 2
        x2 = self.x_of(end) + self.day_px - 2
        y1, y2 = top + BAR_PAD, top + ROW_H - BAR_PAD
        self.bars[page["id"]] = (x1, y1, x2, y2)
        self._paint_bar(page["id"], record_color(props, page), page.get("title", ""))

    def _paint_bar(self, page_id: str, color: str, title: str) -> None:
        x1, y1, x2, y2 = self.bars[page_id]
        self.chart.delete(f"bar:{page_id}")
        self.chart.create_rectangle(x1, y1, x2, y2, fill=color, outline="#8C959F", tags=(f"bar:{page_id}", "bar"))
        if x2 - x1 > 40:
            self.chart.create_text(x1 + 8, (y1 + y2) / 2, text=title, anchor="w", font=("Segoe UI", 8),
                                   tags=(f"bar:{page_id}", "bar"), width=max(x2 - x1 - 12, 10))

    # ----- tương tác với thanh -----
    def bar_at(self, x: float, y: float) -> str | None:
        for page_id, (x1, y1, x2, y2) in self.bars.items():
            if x1 <= x <= x2 and y1 <= y <= y2:
                return page_id
        return None

    def _canvas_xy(self, event: tk.Event) -> tuple[float, float]:
        return self.chart.canvasx(event.x), self.chart.canvasy(event.y)

    def dot_at(self, x: float, y: float) -> str | None:
        """Bản ghi có điểm nối tròn (ngay ngoài cạnh phải thanh) tại (x, y); chỉ khi Dependencies đang bật."""
        if not self.dependencies_on():
            return None
        for page_id, (_, y1, x2, y2) in self.bars.items():
            if (x - (x2 + DOT_OFFSET)) ** 2 + (y - (y1 + y2) / 2) ** 2 <= (DOT_R + 3) ** 2:
                return page_id
        return None

    def _show_dot(self, page_id: str | None) -> None:
        self.chart.delete("dot")
        if page_id is None or not self.dependencies_on() or page_id not in self.bars:
            return
        _, y1, x2, y2 = self.bars[page_id]
        cx, cy = x2 + DOT_OFFSET, (y1 + y2) / 2
        self.chart.create_oval(cx - DOT_R, cy - DOT_R, cx + DOT_R, cy + DOT_R, fill="#FFFFFF", outline="#0969DA",
                               width=2, tags="dot")

    def _on_hover(self, event: tk.Event) -> None:
        x, y = self._canvas_xy(event)
        page_id = self.bar_at(x, y)
        near_dot = self.dot_at(x, y)
        self._show_dot(page_id or near_dot)
        if near_dot is not None and page_id is None:
            self.chart.configure(cursor="crosshair")
            return
        if page_id is None:
            self.chart.configure(cursor="")
            return
        zone = hit_zone(x, self.bars[page_id][0], self.bars[page_id][2])
        self.chart.configure(cursor="sb_h_double_arrow" if zone != "move" else "fleur")

    def _on_press(self, event: tk.Event) -> None:
        x, y = self._canvas_xy(event)
        source = self.dot_at(x, y)
        if source is not None:  # bắt đầu kéo điểm nối: thanh `source` sẽ chặn (blocking) thanh được thả vào
            _, y1, x2, y2 = self.bars[source]
            self._drag = None
            self._link = {"source": source, "from": (x2 + DOT_OFFSET, (y1 + y2) / 2), "target": None}
            return
        page_id = self.bar_at(x, y)
        if page_id is None:
            self._drag = None
            return
        left, _, right, _ = self.bars[page_id]
        self._drag = {"id": page_id, "mode": hit_zone(x, left, right), "x": x, "delta": 0, "moved": False}

    def _on_motion(self, event: tk.Event) -> None:
        if self._link is not None:
            self._move_link(*self._canvas_xy(event))
            return
        drag = self._drag
        if drag is None:
            return
        x, _ = self._canvas_xy(event)
        delta = round((x - drag["x"]) / self.day_px)
        if delta != drag["delta"]:
            drag["delta"], drag["moved"] = delta, True
            self._preview(drag["id"], drag["mode"], delta)

    def _move_link(self, x: float, y: float) -> None:
        link = self._link
        if link is None:
            return
        self.chart.delete("link")
        target = self.bar_at(x, y)
        link["target"] = target if target != link["source"] else None
        self.chart.create_line(*link["from"], x, y, arrow="last", fill="#0969DA", width=2, dash=(4, 3), tags="link")
        self.chart.delete("link-target")
        if link["target"] is not None:
            bx1, by1, _, by2 = self.bars[link["target"]]
            self.chart.create_rectangle(
                bx1 - 2, by1 - 2, bx1 + 8, by2 + 2, outline="#0969DA", width=2, tags="link-target"
            )

    def _finish_link(self) -> None:
        link, self._link = self._link, None
        self.chart.delete("link", "link-target")
        if link and link["target"] is not None:
            self.create_dependency(link["source"], link["target"])

    def create_dependency(self, blocking_page_id: str, blocked_page_id: str) -> bool:
        """Phát `on_dependency_create(blocking, blocked)`; bỏ qua nối trùng hoặc nối với chính nó."""
        if blocking_page_id == blocked_page_id:
            return False
        existing = {(d["blocking_page_id"], d["blocked_page_id"]) for d in self.props.get("dependencies", [])}
        if (blocking_page_id, blocked_page_id) in existing:
            return False
        self.callbacks.on_dependency_create(blocking_page_id, blocked_page_id)
        return True

    def _on_release(self, event: tk.Event) -> None:
        if self._link is not None:
            self._move_link(*self._canvas_xy(event))
            self._finish_link()
            return
        drag, self._drag = self._drag, None
        if drag is None:
            return
        if not drag["moved"]:
            self.callbacks.on_row_open(drag["id"])
        elif drag["delta"] == 0:
            self._restore(drag["id"])
        else:
            self.resize_by(drag["id"], drag["mode"], drag["delta"])

    def _preview(self, page_id: str, mode: str, delta: int) -> None:
        start, end = self.spans[page_id]
        new_start, new_end = move_range(start, end, mode, delta)
        _, y1, _, y2 = self.bars[page_id]
        self.bars[page_id] = (self.x_of(new_start) + 2, y1, self.x_of(new_end) + self.day_px - 2, y2)
        page = next(p for p in self.props["pages"] if p["id"] == page_id)
        self._paint_bar(page_id, record_color(self.props, page), page.get("title", ""))
        self._draw_dependencies()  # mũi tên bám theo thanh đang kéo

    def _restore(self, page_id: str) -> None:
        self._preview(page_id, "move", 0)

    def resize_by(self, page_id: str, mode: str, delta_days: int) -> tuple[date, date] | None:
        """Đổi ngày của bản ghi: phát `on_date_range_resize(page_id, start_iso, end_iso)`; trả về khoảng ngày mới."""
        if page_id not in self.spans or delta_days == 0:
            return None
        start, end = self.spans[page_id]
        new_start, new_end = move_range(start, end, mode, delta_days)
        if (new_start, new_end) == (start, end):
            self._restore(page_id)
            return None
        self.callbacks.on_date_range_resize(page_id, new_start.isoformat(), new_end.isoformat())
        return new_start, new_end

    # ----- nhóm thu gọn / mở rộng -----
    def _on_label_click(self, event: tk.Event) -> None:
        index = int(self.labels.canvasy(event.y) // ROW_H)
        if index in self._group_hits:
            key = self._group_hits[index]
            (self._collapsed.discard if key in self._collapsed else self._collapsed.add)(key)
            self.render(self.props)
