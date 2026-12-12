"""VIEW-06: Sub-items dạng cây trên bảng và đường nối Dependencies trên Timeline."""

from __future__ import annotations

import copy
import tkinter as tk

import pytest
from helpers_tk import Recorder, flatten, mouse

from task_workspace.ui.mock_props import MOCK_VIEW_PROPS
from task_workspace.ui.views.table_view import TableView
from task_workspace.ui.views.timeline_view import DOT_OFFSET, TimelineView, dependency_path

pytestmark = pytest.mark.gui


def three_level_props(**database):
    props = copy.deepcopy(MOCK_VIEW_PROPS)
    props["pages"].append({
        "id": "t2a1", "title": "Hiệu ứng kéo", "task_code": "TASK-4", "parent_page_id": "t2a",
        "values": {"p-due": {"start": "2026-12-11", "end": "2026-12-12"}},
    })
    props["database"].update(database)
    return props


@pytest.fixture
def table(root):
    recorder = Recorder()
    view = TableView(root, recorder.callbacks)
    view.pack(fill="both", expand=True)
    view.render(three_level_props())
    root.update()
    view.recorder = recorder
    return view


def test_three_level_tree_nests_children_under_parents(table):
    assert table.tree.get_children() == ("t1", "t2")
    assert table.tree.get_children("t2") == ("t2a",)
    assert table.tree.get_children("t2a") == ("t2a1",)
    assert table.tree.parent("t2a1") == "t2a" and table.tree.item("t2", "open")


def test_without_sub_items_enabled_the_table_is_flat(root):
    view = TableView(root)
    view.pack(fill="both", expand=True)
    view.render(three_level_props(sub_items_enabled=False))
    assert view.tree.get_children() == ("t1", "t2", "t2a", "t2a1")
    assert view.tree.parent("t2a") == ""
    props = three_level_props()
    props["view"]["view_config"] = {"show_sub_items": False}
    view.render(props)
    assert view.tree.parent("t2a") == ""


def test_toggle_emits_callback_and_state_survives_rerender(table):
    table.tree.item("t2", open=False)
    table.tree.focus("t2")
    table.tree.event_generate("<<TreeviewClose>>")
    assert table.recorder.named("on_subitem_toggle") == [("t2", False)]
    table.render(table.props)
    assert not table.tree.item("t2", "open") and table.tree.item("t2a", "open")
    table.tree.item("t2", open=True)
    table.tree.focus("t2")
    table.tree.event_generate("<<TreeviewOpen>>")
    assert table.recorder.named("on_subitem_toggle")[-1] == ("t2", True)


def test_new_subitem_emits_on_subitem_create_with_parent_id(table):
    table.new_subitem("t2a")
    assert table.recorder.named("on_subitem_create") == [("t2a",)]


def test_hover_shows_dropdown_button_that_opens_new_sub_item_menu(table, root, monkeypatch):
    popups = []
    monkeypatch.setattr(tk.Menu, "tk_popup", lambda self, x, y: popups.append(self))  # tk_popup chặn luồng khi test
    x, y, w, h = table.tree.bbox("t2", "#0")
    table.tree.event_generate("<Motion>", x=x + 10, y=y + h // 2)
    root.update()
    assert table._menu_button.winfo_ismapped()
    table._menu_button.event_generate("<Button-1>")
    assert len(popups) == 1
    popups[0].invoke(0)
    assert table.recorder.named("on_subitem_create") == [("t2",)]


def test_dropdown_button_hidden_when_sub_items_disabled(table, root):
    x, y, w, h = table.tree.bbox("t2", "#0")
    table.render(three_level_props(sub_items_enabled=False))
    root.update()
    table.tree.event_generate("<Motion>", x=x + 10, y=y + h // 2)
    root.update()
    assert table._open_button.winfo_ismapped() and not table._menu_button.winfo_ismapped()


def test_circular_parent_data_does_not_lose_records(root):
    props = three_level_props()
    props["pages"][1]["parent_page_id"] = "t2a"  # t2 ⇄ t2a: dữ liệu hỏng
    view = TableView(root)
    view.pack(fill="both", expand=True)
    view.render(props)
    assert sorted(flatten(view.tree)) == sorted(p["id"] for p in props["pages"])


def test_sub_items_stay_inside_their_group(root):
    props = three_level_props()
    props["groups"] = [
        {"key": "g1", "label": "Nhóm 1", "page_ids": ["t2", "t2a"], "aggregates": {}},
        {"key": "g2", "label": "Nhóm 2", "page_ids": ["t2a1"], "aggregates": {}},
    ]
    view = TableView(root)
    view.pack(fill="both", expand=True)
    view.render(props)
    assert view.tree.get_children("group:0") == ("t2",) and view.tree.get_children("t2") == ("t2a",)
    assert view.tree.get_children("group:1") == ("t2a1",)  # cha ở nhóm khác → hiện ở cấp trên cùng của nhóm


# ---------------- Timeline: đường nối ----------------
def test_dependency_path_goes_straight_when_blocked_bar_is_to_the_right():
    path = dependency_path((0, 0, 100, 20), (200, 40, 300, 60))
    assert path[:2] == [100, 10] and path[-2:] == [200, 50]  # từ cạnh phải thanh chặn → cạnh trái thanh bị chặn
    assert len(path) == 8


def test_dependency_path_detours_around_overlapping_bars_without_crossing_them():
    blocking, blocked = (0, 0, 100, 20), (60, 40, 160, 60)  # chồng nhau về ngày
    path = dependency_path(blocking, blocked)
    assert path[:2] == [100, 10] and path[-2:] == [60, 50]
    xs, ys = path[0::2], path[1::2]
    assert max(xs) > 100 and min(xs[2:]) < 60  # ra phải rồi vòng qua trái thanh đích
    assert 20 <= ys[2] <= 40  # đi trong rãnh giữa hai dòng, không cắt qua thân thanh


def test_dependency_path_same_row_goes_below():
    path = dependency_path((0, 0, 100, 20), (50, 0, 150, 20))
    assert path[-2:] == [50, 10] and max(path[1::2]) > 20


@pytest.fixture
def timeline(root):
    recorder = Recorder()
    view = TimelineView(root, recorder.callbacks)
    view.pack(fill="both", expand=True)
    props = three_level_props()
    props["view"] = {"id": "v", "name": "T", "layout_type": "timeline", "view_config": {"date_property_id": "p-due"}}
    view.render(props)
    root.update()
    view.recorder = recorder
    return view


def widget_xy(view, x, y):
    return int(x - view.chart.canvasx(0)), int(y - view.chart.canvasy(0))


def test_timeline_draws_an_arrow_per_dependency(timeline):
    arrows = timeline.chart.find_withtag("dep")
    assert len(arrows) == 1
    assert timeline.chart.itemcget(arrows[0], "arrow") == "last"
    coords = timeline.chart.coords(arrows[0])
    x1, y1, x2, y2 = timeline.bars["t1"]
    bx1, by1, _, by2 = timeline.bars["t2"]
    assert coords[:2] == [x2, (y1 + y2) / 2] and coords[-2:] == [bx1, (by1 + by2) / 2]


def test_dependencies_hidden_when_disabled_by_database_or_view(root):
    view = TimelineView(root)
    view.pack(fill="both", expand=True)
    props = three_level_props(dependencies_enabled=False)
    props["view"] = {"id": "v", "name": "T", "layout_type": "timeline", "view_config": {"date_property_id": "p-due"}}
    view.render(props)
    assert view.chart.find_withtag("dep") == ()
    props = three_level_props()
    props["view"] = {"id": "v", "name": "T", "layout_type": "timeline",
                     "view_config": {"date_property_id": "p-due", "show_dependencies": False}}
    view.render(props)
    assert view.chart.find_withtag("dep") == ()


def test_arrow_follows_bar_while_it_is_being_resized(timeline):
    before = timeline.chart.coords(timeline.chart.find_withtag("dep")[0])
    x1, y1, x2, y2 = timeline.bars["t1"]
    sx, sy = widget_xy(timeline, x2 - 3, (y1 + y2) / 2)
    mouse(timeline.chart, "<ButtonPress-1>", sx, sy)
    mouse(timeline.chart, "<B1-Motion>", sx + 2 * timeline.day_px, sy)
    after = timeline.chart.coords(timeline.chart.find_withtag("dep")[0])
    assert after[0] == before[0] + 2 * timeline.day_px  # đầu mũi tên dời theo mép phải thanh chặn
    mouse(timeline.chart, "<ButtonRelease-1>", sx + 2 * timeline.day_px, sy)
    assert timeline.recorder.named("on_date_range_resize") == [("t1", "2026-12-02", "2026-12-07")]


def drag_link(view, source_id, target_id):
    _, y1, x2, y2 = view.bars[source_id]
    sx, sy = widget_xy(view, x2 + DOT_OFFSET, (y1 + y2) / 2)
    bx1, by1, bx2, by2 = view.bars[target_id]
    tx, ty = widget_xy(view, bx1 + 6, (by1 + by2) / 2)
    mouse(view.chart, "<Motion>", sx, sy)
    mouse(view.chart, "<ButtonPress-1>", sx, sy)
    for step in range(1, 5):
        mouse(view.chart, "<B1-Motion>", sx + (tx - sx) * step // 4, sy + (ty - sy) * step // 4)
    mouse(view.chart, "<ButtonRelease-1>", tx, ty)


def test_dragging_connector_dot_onto_another_bar_emits_dependency_create(timeline):
    drag_link(timeline, "t2", "t2a")
    assert timeline.recorder.named("on_dependency_create") == [("t2", "t2a")]
    assert timeline.recorder.named("on_date_range_resize") == []
    assert timeline.chart.find_withtag("link") == ()  # đường tạm đã xoá


def test_connector_dot_appears_on_hover_and_cursor_changes(timeline):
    x1, y1, x2, y2 = timeline.bars["t2"]
    mouse(timeline.chart, "<Motion>", *widget_xy(timeline, (x1 + x2) / 2, (y1 + y2) / 2))
    assert len(timeline.chart.find_withtag("dot")) == 1
    mouse(timeline.chart, "<Motion>", *widget_xy(timeline, x2 + DOT_OFFSET, (y1 + y2) / 2))
    assert str(timeline.chart.cget("cursor")) == "crosshair"


def test_releasing_connector_outside_any_bar_or_on_itself_creates_nothing(timeline):
    _, y1, x2, y2 = timeline.bars["t2"]
    sx, sy = widget_xy(timeline, x2 + DOT_OFFSET, (y1 + y2) / 2)
    mouse(timeline.chart, "<ButtonPress-1>", sx, sy)
    mouse(timeline.chart, "<B1-Motion>", sx + 30, sy + 90)
    mouse(timeline.chart, "<ButtonRelease-1>", sx + 30, sy + 90)
    assert timeline.recorder.named("on_dependency_create") == []
    assert timeline.create_dependency("t2", "t2") is False
    assert timeline.create_dependency("t1", "t2") is False  # đã tồn tại
    assert timeline.recorder.named("on_dependency_create") == []


def test_no_connector_dot_when_dependencies_disabled(root):
    view = TimelineView(root)
    view.pack(fill="both", expand=True)
    props = three_level_props(dependencies_enabled=False)
    props["view"] = {"id": "v", "name": "T", "layout_type": "timeline", "view_config": {"date_property_id": "p-due"}}
    view.render(props)
    root.update()
    assert view.dot_at(*[v + DOT_OFFSET if i == 0 else v for i, v in enumerate((view.bars["t2"][2], 50))]) is None


def test_mock_session_rejects_circular_dependency_with_status_message(app):
    messages = []
    from task_workspace.ui.events import Events

    off = app.ctx.bus.subscribe(Events.STATUS_MESSAGE, lambda text: messages.append(text))
    session = app.session
    session.select_database("db-tasks")
    session.create_dependency("t2", "t2a")  # t1→t2→t2a
    count = len(session.props["dependencies"])
    session.create_dependency("t2a", "t1")  # t1→t2→t2a→t1: vòng lặp
    off()
    assert len(session.props["dependencies"]) == count
    assert messages and "vòng lặp" in messages[-1]
    session.create_subitem("t1")
    assert session.props["pages"][-1]["parent_page_id"] == "t1"
