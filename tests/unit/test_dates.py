"""Hàm thuần về ngày của Timeline/Calendar (không cần Tk)."""

from __future__ import annotations

from datetime import date

import pytest

from task_workspace.ui.mock_props import MOCK_VIEW_PROPS
from task_workspace.ui.views import dates
from task_workspace.ui.views.timeline_view import hit_zone, timeline_range

D = date.fromisoformat


def test_page_range_handles_open_end_swapped_and_missing_dates():
    page = {"values": {"d": {"start": "2026-12-05"}}}
    assert dates.page_range(page, "d") == (D("2026-12-05"), D("2026-12-05"))
    page = {"values": {"d": {"start": "2026-12-09", "end": "2026-12-02"}}}
    assert dates.page_range(page, "d") == (D("2026-12-02"), D("2026-12-09"))
    assert dates.page_range({"values": {}}, "d") is None
    assert dates.page_range({"values": {"d": {"start": "không phải ngày"}}}, "d") is None
    assert dates.page_range({"values": {"d": {"start": "2026-12-05"}}}, None) is None


@pytest.mark.parametrize(
    ("mode", "delta", "expected"),
    [
        ("end", 2, ("2026-12-06", "2026-12-14")),
        ("end", -2, ("2026-12-06", "2026-12-10")),
        ("end", -20, ("2026-12-06", "2026-12-06")),  # kéo mép phải qua mép trái: dừng ở 1 ngày
        ("start", -3, ("2026-12-03", "2026-12-12")),
        ("start", 30, ("2026-12-12", "2026-12-12")),
        ("move", 7, ("2026-12-13", "2026-12-19")),
    ],
)
def test_move_range(mode, delta, expected):
    assert dates.move_range(D("2026-12-06"), D("2026-12-12"), mode, delta) == (D(expected[0]), D(expected[1]))


def test_month_grid_starts_monday_and_covers_whole_month():
    weeks = dates.month_grid(D("2026-12-10"))
    assert all(len(w) == 7 and w[0].weekday() == 0 for w in weeks)
    assert weeks[0][0] == D("2026-11-30") and weeks[-1][-1] == D("2027-01-03")
    assert D("2026-12-31") in weeks[-1]
    assert dates.month_grid(D("2026-12-10"), "week") == [[D(f"2026-12-{d:02d}") for d in range(7, 14)]]


def test_shift_anchor_by_month_and_week_across_year_end():
    assert dates.shift_anchor(D("2026-12-15"), "month", 1) == D("2027-01-01")
    assert dates.shift_anchor(D("2026-01-15"), "month", -1) == D("2025-12-01")
    assert dates.shift_anchor(D("2026-12-15"), "week", 1) == D("2026-12-22")


def test_split_dated_separates_records_without_dates():
    dated, undated = dates.split_dated(MOCK_VIEW_PROPS["pages"] + [{"id": "x", "values": {}}], "p-due")
    assert [p["id"] for p, _, _ in dated] == ["t1", "t2", "t2a"] and [p["id"] for p in undated] == ["x"]


def test_ordered_with_depth_nests_children_under_parent():
    pages = MOCK_VIEW_PROPS["pages"]
    assert [(p["id"], d) for p, d in dates.ordered_with_depth(pages, True)] == [("t1", 0), ("t2", 0), ("t2a", 1)]
    assert [(p["id"], d) for p, d in dates.ordered_with_depth(pages, False)] == [("t1", 0), ("t2", 0), ("t2a", 0)]
    orphan = [{"id": "c", "parent_page_id": "gone"}]
    assert dates.ordered_with_depth(orphan, True) == [(orphan[0], 0)]


def test_record_color_follows_status_group():
    colors = {p["id"]: dates.record_color(MOCK_VIEW_PROPS, p) for p in MOCK_VIEW_PROPS["pages"]}
    assert len(set(colors.values())) == 3  # To-do / In Progress / Complete khác màu nhau


def test_timeline_range_includes_today_with_margins_and_minimum_span():
    first, last = timeline_range([(D("2026-12-02"), D("2026-12-05"))], D("2026-12-10"))
    assert first == D("2026-11-29") and last == D("2026-12-29")  # 25 ngày < tối thiểu 30 nên được kéo dài
    first, last = timeline_range([], D("2026-12-10"))
    assert (last - first).days >= 30


def test_hit_zone_edges_and_body():
    assert hit_zone(101, 100, 200) == "start"
    assert hit_zone(199, 100, 200) == "end"
    assert hit_zone(150, 100, 200) == "move"
    assert hit_zone(105, 100, 110) in ("start", "end", "move")  # thanh 1 ngày hẹp vẫn có thân để dời
