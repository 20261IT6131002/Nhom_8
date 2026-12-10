"""VIEW-02: Table View (cột, độ rộng, Calculate, sửa ô, OPEN, nhóm, hiệu năng) và List View."""

from __future__ import annotations

import copy
import time

import pytest
from helpers_tk import Recorder, click, drag, flatten

from task_workspace.ui.mock_props import MOCK_VIEW_PROPS
from task_workspace.ui.views.list_view import ListView
from task_workspace.ui.views.table_view import TableView

pytestmark = pytest.mark.gui


def make_props(**view_changes):
    props = copy.deepcopy(MOCK_VIEW_PROPS)
    props["view"] = {**props["view"], **view_changes}
    return props


def groups_props():
    props = make_props(group_config={"property_id": "p-status", "hide_empty_groups": False})
    props["groups"] = [
        {"key": "todo", "label": "To-do", "page_ids": ["t2a"], "aggregates": {}},
        {"key": "in_progress", "label": "In Progress", "page_ids": ["t2"], "aggregates": {}},
        {"key": "complete", "label": "Complete", "page_ids": ["t1"], "aggregates": {}},
        {"key": None, "label": "", "page_ids": [], "aggregates": {}},
    ]
    return props


@pytest.fixture
def table(root):
    recorder = Recorder()
    view = TableView(root, recorder.callbacks)
    view.pack(fill="both", expand=True)
    view.render(make_props())
    root.update()
    view.recorder = recorder
    return view


def heading(view, index):
    return view.tree.heading(view.column_id(index), "text")


def test_table_shows_columns_and_rows_from_props(table):
    assert [heading(table, i) for i in range(4)] == ["Tên", "Trạng thái", "Hạn", "Giờ ước tính"]
    assert flatten(table.tree) == ["t1", "t2", "t2a"]  # t2a là Sub-item của t2
    assert table.tree.item("t2", "text") == "Dựng Board View"
    assert table.tree.item("t2", "values") == ("Đang làm", "06/12/2026 → 12/12/2026", "24")


def test_table_hides_columns_turned_off_in_view_config(root):
    view = TableView(root)
    view.pack(fill="both", expand=True)
    view.render(make_props(view_config={"properties_visibility": [{"property_id": "p-status", "visible": False}]}))
    assert [heading(view, i) for i in range(3)] == ["Tên", "Hạn", "Giờ ước tính"]


def test_table_scrolls_horizontally_when_columns_are_wide(root):
    view = TableView(root)
    view.pack(fill="both", expand=True)
    widths = [{"property_id": p, "visible": True, "width": 900} for p in ("p-status", "p-due", "p-hours")]
    view.render(make_props(view_config={"properties_visibility": widths}))
    root.update()
    first, last = view.tree.xview()
    assert first == 0 and last < 1  # nội dung rộng hơn khung → có thể cuộn ngang
    assert view.hsb.winfo_ismapped()


def test_column_resize_emits_once_per_changed_column(table):
    table.tree.column("c1", width=222)
    table.tree.column("c2", width=180)  # 180 ≠ 140 mặc định
    edge = int(table.tree.column("#0", "width"))  # mép phải cột Title = một "separator"
    assert table.tree.identify_region(edge, 5) == "separator"
    click(table.tree, edge, 5)  # bấm + nhả tại mép cột (như vừa kéo xong)
    assert ("p-status", 222) in table.recorder.named("on_column_resize")
    assert ("p-due", 180) in table.recorder.named("on_column_resize")
    n = len(table.recorder.named("on_column_resize"))
    table.emit_column_widths()  # không đổi nữa → không phát lại
    assert len(table.recorder.named("on_column_resize")) == n


def test_footer_calculate_shows_hint_then_function_result(root):
    recorder = Recorder()
    view = TableView(root, recorder.callbacks)
    view.pack(fill="both", expand=True)
    props = make_props(aggregate_config={"p-hours": "sum"})
    props["totals"] = {}
    view.render(props)
    root.update()
    hours = next(p for p, _ in view._columns if p["id"] == "p-hours")
    status = next(p for p, _ in view._columns if p["id"] == "p-status")
    assert view.footer_text(hours) == "Sum  48"
    assert view.footer_text(status) == "Calculate"
    assert view._footer_cells["p-hours"].cget("text") == "Sum  48"
    view.choose_function(hours, "average")
    view.choose_function(hours, "")
    assert recorder.named("on_calculate_change") == [("p-hours", "average"), ("p-hours", "")]


def test_footer_uses_backend_totals_when_given(root):
    view = TableView(root)
    view.pack(fill="both", expand=True)
    props = make_props(aggregate_config={"p-hours": "sum"})
    props["totals"] = {"p-hours": 999}
    view.render(props)
    hours = next(p for p, _ in view._columns if p["id"] == "p-hours")
    assert view.footer_text(hours) == "Sum  999"


def test_footer_cells_line_up_with_columns(table, root):
    root.update()
    for index, (prop, _) in enumerate(table._columns):
        cell = table._footer_cells[prop["id"]]
        assert int(cell.place_info()["width"]) == int(table.tree.column(table.column_id(index), "width"))


def test_commit_text_builds_value_json_per_type(table):
    title, hours, due = (next(p for p, _ in table._columns if p["id"] == i) for i in ("p-title", "p-hours", "p-due"))
    table.commit_text("t1", title, "  Tên mới ")
    table.commit_text("t1", hours, "12,5")
    table.commit_text("t1", hours, "8")
    table.commit_text("t1", hours, "")
    table.commit_text("t1", due, "2026-12-01 → 2026-12-03")
    table.commit_text("t1", due, "2026-12-09")
    assert table.recorder.named("on_cell_edit") == [
        ("t1", "p-title", {"text": "Tên mới"}),
        ("t1", "p-hours", {"number": 12.5}),
        ("t1", "p-hours", {"number": 8}),
        ("t1", "p-hours", {}),
        ("t1", "p-due", {"start": "2026-12-01", "end": "2026-12-03"}),
        ("t1", "p-due", {"start": "2026-12-09"}),
    ]


def test_commit_text_ignores_invalid_number_and_date(table):
    hours, due = (next(p for p, _ in table._columns if p["id"] == i) for i in ("p-hours", "p-due"))
    table.commit_text("t1", hours, "abc")
    table.commit_text("t1", due, "ngày mai")
    assert table.recorder.named("on_cell_edit") == []


def test_begin_edit_opens_entry_and_checkbox_toggles(root):
    recorder = Recorder()
    view = TableView(root, recorder.callbacks)
    view.pack(fill="both", expand=True)
    props = make_props()
    props["properties"].append({"id": "p-done", "name": "Xong", "type": "checkbox", "config": {}, "position": 9})
    props["pages"][0]["values"]["p-done"] = {"checked": True}
    view.render(props)
    root.update()
    hours = next(p for p, _ in view._columns if p["id"] == "p-hours")
    view.begin_edit("t1", hours)
    assert view._editor is not None and view._editor.get() == "16"
    view.cancel_edit()
    assert view._editor is None
    done = next(p for p, _ in view._columns if p["id"] == "p-done")
    view.begin_edit("t1", done)
    view.begin_edit("t2", done)
    assert recorder.named("on_cell_edit") == [("t1", "p-done", {"checked": False}), ("t2", "p-done", {"checked": True})]


def test_hovering_title_shows_open_button_that_emits_on_row_open(table, root):
    x, y, w, h = table.tree.bbox("t2", "#0")
    table.tree.event_generate("<Motion>", x=x + 10, y=y + h // 2)
    root.update()
    assert table._open_target == "t2" and table._open_button.winfo_ismapped()
    table._open_current()
    assert table.recorder.named("on_row_open") == [("t2",)]
    table.tree.event_generate("<Motion>", x=x + 10, y=y + 10 * h)  # rê ra vùng trống
    root.update()
    assert not table._open_button.winfo_ismapped()


def test_new_button_emits_on_page_create(table):
    table.new_button.invoke()
    assert table.recorder.named("on_page_create") == [({},)]


def test_groups_render_with_counts_and_collapse_state_survives_rerender(root):
    view = TableView(root)
    view.pack(fill="both", expand=True)
    props = groups_props()
    view.render(props)
    root.update()
    assert [view.tree.item(g, "text") for g in view.tree.get_children()][:3] == [
        "To-do  (1)", "In Progress  (1)", "Complete  (1)",
    ]
    assert view.tree.get_children("group:1") == ("t2",)
    view.tree.item("group:0", open=False)
    view.tree.focus("group:0")
    view.tree.event_generate("<<TreeviewClose>>")
    view.render(props)
    assert not view.tree.item("group:0", "open") and view.tree.item("group:1", "open")


def test_hide_empty_groups_skips_empty_group(root):
    view = TableView(root)
    view.pack(fill="both", expand=True)
    props = groups_props()
    props["view"]["group_config"]["hide_empty_groups"] = True
    view.render(props)
    assert len(view.tree.get_children()) == 3


def test_group_header_shows_aggregate_of_its_pages(root):
    view = TableView(root)
    view.pack(fill="both", expand=True)
    props = groups_props()
    props["view"]["aggregate_config"] = {"p-hours": "sum"}
    props["groups"][1]["page_ids"] = ["t2", "t2a"]
    props["groups"][0]["page_ids"] = []
    view.render(props)
    assert view.tree.item("group:1", "values")[-1] == "32"


def test_dragging_row_to_other_group_emits_on_page_drop_group(root):
    recorder = Recorder()
    view = TableView(root, recorder.callbacks)
    view.pack(fill="both", expand=True)
    view.render(groups_props())
    root.update()
    src = view.tree.bbox("t1", "#0")
    dst = view.tree.bbox("group:1", "#0")
    drag(view.tree, (src[0] + 30, src[1] + 5), (dst[0] + 30, dst[1] + 5))
    assert recorder.named("on_page_drop_group") == [("t1", "in_progress")]
    drag(view.tree, (src[0] + 30, src[1] + 5), (src[0] + 40, src[1] + 8))  # kéo cùng nhóm: không phát
    assert len(recorder.named("on_page_drop_group")) == 1


def test_renders_500_records_quickly(root):
    view = TableView(root)
    view.pack(fill="both", expand=True)
    props = make_props()
    props["pages"] = [
        {"id": f"p{i}", "title": f"Công việc {i}", "task_code": f"TASK-{i}", "parent_page_id": None,
         "values": {"p-hours": {"number": i % 40}, "p-due": {"start": "2026-12-01", "end": "2026-12-09"}}}
        for i in range(600)
    ]
    start = time.perf_counter()
    view.render(props)
    root.update()
    assert time.perf_counter() - start < 2.0
    assert len(view.tree.get_children()) == 600


def test_list_view_shows_one_compact_line_per_record(root):
    view = ListView(root)
    view.pack(fill="both", expand=True)
    view.render(make_props(view_config={"properties_visibility": [{"property_id": "p-hours", "visible": False}]}))
    assert flatten(view.tree) == ["t1", "t2", "t2a"]
    meta = view.tree.item("t2", "values")[0]
    assert "Trạng thái: Đang làm" in meta and "Hạn: 06/12/2026" in meta and "Giờ ước tính" not in meta
    view.new_button.invoke()
    assert view.callbacks.on_page_create is not None
