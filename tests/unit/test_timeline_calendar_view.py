"""VIEW-04: Timeline (thanh Gantt, kéo giãn mép) và Calendar (lưới tháng/tuần)."""

from __future__ import annotations

import copy
from datetime import date

import pytest
from helpers_tk import Recorder, click, mouse

from task_workspace.ui.mock_props import MOCK_VIEW_PROPS
from task_workspace.ui.views.calendar_view import CalendarView
from task_workspace.ui.views.timeline_view import ROW_H, TimelineView

pytestmark = pytest.mark.gui


def props_for(layout, **view_config):
    props = copy.deepcopy(MOCK_VIEW_PROPS)
    props["view"] = {"id": "v", "name": layout, "layout_type": layout,
                     "view_config": {"date_property_id": "p-due", **view_config}}
    return props


@pytest.fixture
def timeline(root):
    recorder = Recorder()
    view = TimelineView(root, recorder.callbacks)
    view.pack(fill="both", expand=True)
    view.render(props_for("timeline"))
    root.update()
    view.recorder = recorder
    return view


def widget_xy(view, x, y):
    """Đổi toạ độ canvas (có tính độ cuộn) sang toạ độ trong widget để giả lập chuột."""
    return int(x - view.chart.canvasx(0)), int(y - view.chart.canvasy(0))


def drag_bar(view, page_id, grab_x, delta_px):
    x1, y1, x2, y2 = view.bars[page_id]
    sx, sy = widget_xy(view, grab_x(x1, x2), (y1 + y2) / 2)
    mouse(view.chart, "<ButtonPress-1>", sx, sy)
    for step in range(1, 5):
        mouse(view.chart, "<B1-Motion>", sx + delta_px * step // 4, sy)
    mouse(view.chart, "<ButtonRelease-1>", sx + delta_px, sy)


def test_timeline_draws_a_bar_per_dated_record_at_the_right_dates(timeline):
    assert set(timeline.bars) == {"t1", "t2", "t2a"}
    x1, _, x2, _ = timeline.bars["t2"]  # 06/12 → 12/12/2026: 7 ngày
    assert timeline.day_at(x1 + 1) == date(2026, 12, 6)
    assert timeline.day_at(x2 - 1) == date(2026, 12, 12)
    assert round((x2 - x1 + 4) / timeline.day_px) == 7


def test_timeline_scale_from_view_config(root):
    view = TimelineView(root)
    view.pack(fill="both", expand=True)
    view.render(props_for("timeline", timeline_scale="month"))
    assert view.day_px < 36
    view.render(props_for("timeline", timeline_scale="week"))
    assert view.day_px == 36


def test_dragging_right_edge_two_days_emits_new_end_date(timeline):
    drag_bar(timeline, "t2", lambda x1, x2: x2 - 3, 2 * timeline.day_px)
    assert timeline.recorder.named("on_date_range_resize") == [("t2", "2026-12-06", "2026-12-14")]
    assert timeline.recorder.named("on_row_open") == []


def test_dragging_left_edge_back_changes_start_only(timeline):
    drag_bar(timeline, "t2", lambda x1, x2: x1 + 3, -1 * timeline.day_px)
    assert timeline.recorder.named("on_date_range_resize") == [("t2", "2026-12-05", "2026-12-12")]


def test_dragging_body_moves_whole_bar(timeline):
    drag_bar(timeline, "t2", lambda x1, x2: (x1 + x2) / 2, 3 * timeline.day_px)
    assert timeline.recorder.named("on_date_range_resize") == [("t2", "2026-12-09", "2026-12-15")]


def test_dragging_less_than_half_a_day_changes_nothing_and_restores_bar(timeline):
    before = timeline.bars["t2"]
    drag_bar(timeline, "t2", lambda x1, x2: x2 - 3, timeline.day_px // 3)
    assert timeline.recorder.named("on_date_range_resize") == []
    assert timeline.bars["t2"] == before


def test_clicking_a_bar_without_dragging_opens_the_record(timeline):
    x1, y1, x2, y2 = timeline.bars["t1"]
    cx, cy = widget_xy(timeline, (x1 + x2) / 2, (y1 + y2) / 2)
    click(timeline.chart, cx, cy)
    assert timeline.recorder.named("on_row_open") == [("t1",)]


def test_resize_by_clamps_to_single_day_and_ignores_noop(timeline):
    assert timeline.resize_by("t1", "end", -30) == (date(2026, 12, 2), date(2026, 12, 2))
    assert timeline.recorder.named("on_date_range_resize")[-1] == ("t1", "2026-12-02", "2026-12-02")
    assert timeline.resize_by("t1", "move", 0) is None
    assert timeline.resize_by("khong-co", "end", 1) is None


def test_hover_over_edge_changes_cursor(timeline):
    x1, y1, x2, y2 = timeline.bars["t2"]
    mid_y = (y1 + y2) / 2
    mouse(timeline.chart, "<Motion>", *widget_xy(timeline, x2 - 2, mid_y))
    assert str(timeline.chart.cget("cursor")) == "sb_h_double_arrow"
    mouse(timeline.chart, "<Motion>", *widget_xy(timeline, (x1 + x2) / 2, mid_y))
    assert str(timeline.chart.cget("cursor")) == "fleur"


def test_records_without_dates_are_listed_separately(root):
    props = props_for("timeline")
    props["pages"].append({"id": "n1", "title": "Chưa có hạn", "task_code": "T-9", "parent_page_id": None,
                          "values": {}})
    recorder = Recorder()
    view = TimelineView(root, recorder.callbacks)
    view.pack(fill="both", expand=True)
    view.render(props)
    root.update()
    assert "n1" not in view.bars and set(view.bars) == {"t1", "t2", "t2a"}
    assert "Chưa có ngày (1)" in view.undated.heading.cget("text")
    view.undated.body.winfo_children()[0].event_generate("<Button-1>")
    assert recorder.named("on_row_open") == [("n1",)]


def test_groups_can_be_collapsed_and_expanded(root):
    props = props_for("timeline")
    props["groups"] = [
        {"key": "todo", "label": "To-do", "page_ids": ["t2a"], "aggregates": {}},
        {"key": "in_progress", "label": "In Progress", "page_ids": ["t2"], "aggregates": {}},
        {"key": "none", "label": "", "page_ids": [], "aggregates": {}},
    ]
    view = TimelineView(root)
    view.pack(fill="both", expand=True)
    view.render(props)
    root.update()
    assert set(view.bars) == {"t2", "t2a"}
    mouse(view.labels, "<Button-1>", 20, int(ROW_H / 2))  # bấm tiêu đề nhóm To-do
    assert set(view.bars) == {"t2"}
    mouse(view.labels, "<Button-1>", 20, int(ROW_H / 2))
    assert set(view.bars) == {"t2", "t2a"}
    props["view"]["group_config"] = {"property_id": "p-status", "hide_empty_groups": True}
    view.render(props)
    assert len(view._group_hits) == 2


def test_sub_items_are_indented_under_parent_when_enabled(timeline):
    ys = {pid: box[1] for pid, box in timeline.bars.items()}
    assert ys["t1"] < ys["t2"] < ys["t2a"]  # cha rồi tới con ngay dưới


# ---------------- Calendar ----------------
@pytest.fixture
def calendar(root):
    recorder = Recorder()
    view = CalendarView(root, recorder.callbacks)
    view.anchor = date(2026, 12, 10)
    view.pack(fill="both", expand=True)
    view.render(props_for("calendar"))
    root.update()
    view.recorder = recorder
    return view


def test_calendar_month_places_records_on_every_day_they_cover(calendar):
    assert "Tháng 12/2026" in calendar.title_label.cget("text")
    assert calendar.chips[date(2026, 12, 2)] == ["t1"]
    assert calendar.chips[date(2026, 12, 5)] == ["t1"]
    assert calendar.chips[date(2026, 12, 6)] == ["t2"]
    assert calendar.chips[date(2026, 12, 10)] == ["t2", "t2a"]  # hai bản ghi trùng ngày
    assert calendar.chips[date(2026, 12, 1)] == []


def test_calendar_navigation_and_today(calendar):
    calendar.shift(1)
    assert calendar.anchor == date(2027, 1, 1) and "Tháng 1/2027" in calendar.title_label.cget("text")
    calendar.shift(-1)
    assert calendar.anchor == date(2026, 12, 1)
    calendar.go_today()
    assert calendar.anchor == date.today()


def test_calendar_week_mode_shows_seven_days_and_keeps_chosen_mode(calendar):
    calendar.set_mode("week")
    assert len(calendar.cells) == 7 and calendar.mode == "week"
    calendar.render(calendar.props)  # render lại không bị view_config đè về "month"
    assert calendar.mode == "week"
    calendar.mode_box.set("Tháng")
    calendar.mode_box.event_generate("<<ComboboxSelected>>")
    assert calendar.mode == "month" and len(calendar.cells) >= 28


def test_calendar_mode_from_view_config(root):
    view = CalendarView(root)
    view.pack(fill="both", expand=True)
    view.render(props_for("calendar", calendar_mode="week"))
    assert view.mode == "week" and len(view.cells) == 7


def test_calendar_chip_click_opens_record_and_overflow_is_summarised(root):
    props = props_for("calendar")
    for i in range(5):
        props["pages"].append({"id": f"x{i}", "title": f"Việc {i}", "task_code": f"T-{i}", "parent_page_id": None,
                               "values": {"p-due": {"start": "2026-12-20"}}})
    recorder = Recorder()
    view = CalendarView(root, recorder.callbacks)
    view.anchor = date(2026, 12, 10)
    view.pack(fill="both", expand=True)
    view.render(props)
    root.update()
    assert len(view.chips[date(2026, 12, 20)]) == 3  # tối đa 3 chip/ô ở chế độ tháng
    cell = view.cells[date(2026, 12, 20)]
    assert any("+2 nữa" in str(w.cget("text")) for w in cell.winfo_children())
    chip = [w for w in cell.winfo_children() if str(w.cget("text")).startswith("Việc")][0]
    chip.event_generate("<Button-1>")
    assert recorder.named("on_row_open") == [("x0",)]


def test_calendar_double_click_empty_day_creates_record_on_that_date(calendar):
    assert calendar.cells[date(2026, 12, 15)].bind("<Double-Button-1>")  # đã gắn thao tác nhấp đúp
    calendar.create_on(date(2026, 12, 15))
    assert calendar.recorder.named("on_page_create") == [({"p-due": {"start": "2026-12-15"}},)]


def test_calendar_lists_records_without_dates(root):
    props = props_for("calendar")
    props["pages"].append({"id": "n1", "title": "Chưa có hạn", "task_code": "T", "parent_page_id": None, "values": {}})
    view = CalendarView(root)
    view.pack(fill="both", expand=True)
    view.render(props)
    assert "Chưa có ngày (1)" in view.undated.heading.cget("text")
