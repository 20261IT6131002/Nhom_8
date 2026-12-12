"""VIEW-03: Board View — cột, thẻ, kéo thả, `+ New` theo cột, ẩn nhóm trống."""

from __future__ import annotations

import copy

import pytest
from helpers_tk import Recorder, mouse

from task_workspace.ui.mock_props import MOCK_VIEW_PROPS
from task_workspace.ui.views.board_view import BoardView, compute_columns, group_property, initial_values_for

SELECT = {
    "id": "p-prio", "name": "Ưu tiên", "type": "select", "position": 9,
    "config": {
        "options": [{"id": "hi", "label": "Cao", "color": "red"}, {"id": "lo", "label": "Thấp", "color": "gray"}]
    },
}
PERSON = {"id": "p-who", "name": "Người làm", "type": "person", "config": {}, "position": 10}


def board_props(group_by="p-status", **view_config):
    props = copy.deepcopy(MOCK_VIEW_PROPS)
    props["properties"] += [copy.deepcopy(SELECT), copy.deepcopy(PERSON)]
    props["pages"][0]["values"].update(
        {"p-prio": {"option_id": "hi", "label": "Cao"}, "p-who": {"user_id": "u1", "name": "An"}}
    )
    props["pages"][1]["values"].update(
        {"p-prio": {"option_id": "lo", "label": "Thấp"}, "p-who": {"user_id": "u2", "name": "Bình"}}
    )
    props["view"] = {"id": "v-board", "name": "Kanban", "layout_type": "board",
                     "view_config": {"board_group_by_property_id": group_by, **view_config}}
    return props


def test_status_columns_are_the_three_fixed_groups_plus_no_value():
    columns = compute_columns(board_props())
    assert [(c.key, c.label) for c in columns] == [
        ("todo", "To-do"), ("in_progress", "In Progress"), ("complete", "Complete"), (None, "Không có giá trị"),
    ]
    assert [c.page_ids for c in columns] == [["t2a"], ["t2"], ["t1"], []]


def test_select_columns_follow_options_and_collect_pages_without_value():
    columns = compute_columns(board_props("p-prio"))
    assert [(c.key, c.page_ids) for c in columns] == [("hi", ["t1"]), ("lo", ["t2"]), (None, ["t2a"])]


def test_person_columns_come_from_values_in_data():
    columns = compute_columns(board_props("p-who"))
    assert [(c.key, c.label, c.page_ids) for c in columns] == [
        ("u1", "An", ["t1"]), ("u2", "Bình", ["t2"]), (None, "Không có giá trị", ["t2a"]),
    ]


def test_hide_empty_groups_drops_empty_columns_including_no_value():
    props = board_props()
    props["view"]["group_config"] = {"property_id": "p-status", "hide_empty_groups": True}
    assert [c.key for c in compute_columns(props)] == ["todo", "in_progress", "complete"]


def test_backend_groups_take_precedence():
    props = board_props()
    props["groups"] = [{"key": "x", "label": "Nhóm X", "page_ids": ["t1", "t2"], "aggregates": {}}]
    assert [(c.key, c.label, c.page_ids) for c in compute_columns(props)] == [("x", "Nhóm X", ["t1", "t2"])]


def test_group_property_defaults_to_first_groupable_when_unset_or_unknown():
    assert group_property(board_props("khong-co"))["id"] == "p-status"
    props = board_props()
    props["properties"] = [p for p in props["properties"] if p["type"] not in ("status", "select", "person")]
    assert group_property(props) is None and compute_columns(props) == []


def test_initial_values_put_new_card_into_its_column():
    props = board_props()
    status = group_property(props)
    by_key = {c.key: c for c in compute_columns(props)}
    assert initial_values_for(status, by_key["in_progress"]) == {
        "p-status": {"option_id": "st_doing", "label": "Đang làm", "group": "in_progress"}
    }
    assert initial_values_for(status, by_key[None]) == {}
    select = group_property(board_props("p-prio"))
    assert initial_values_for(select, compute_columns(board_props("p-prio"))[1]) == {
        "p-prio": {"option_id": "lo", "label": "Thấp"}
    }
    assert initial_values_for(PERSON, compute_columns(board_props("p-who"))[0]) == {"p-who": {"user_id": "u1"}}


@pytest.fixture
def board(root):
    recorder = Recorder()
    view = BoardView(root, recorder.callbacks)
    view.pack(fill="both", expand=True)
    view.render(board_props())
    root.update()
    view.recorder = recorder
    return view


def center(widget):
    return widget.winfo_rootx() + widget.winfo_width() // 2, widget.winfo_rooty() + widget.winfo_height() // 2


def drag_card(board, page_id, x_root, y_root):
    """Kéo thẻ `page_id` tới toạ độ gốc (x_root, y_root) bằng sự kiện chuột thật."""
    card = board._cards[page_id]
    title = card.winfo_children()[0]
    sx, sy = center(title)
    mouse(title, "<ButtonPress-1>", title.winfo_width() // 2, title.winfo_height() // 2)
    for step in range(1, 6):
        x, y = sx + (x_root - sx) * step // 5, sy + (y_root - sy) * step // 5
        title.event_generate("<B1-Motion>", x=x - title.winfo_rootx(), y=y - title.winfo_rooty(), rootx=x, rooty=y)
    title.event_generate("<ButtonRelease-1>", x=x_root - title.winfo_rootx(), y=y_root - title.winfo_rooty(),
                         rootx=x_root, rooty=y_root)


@pytest.mark.gui
def test_board_draws_one_column_and_card_per_record(board):
    assert [c.key for c in board.columns] == ["todo", "in_progress", "complete", None]
    assert set(board._cards) == {"t1", "t2", "t2a"}
    assert board.group_picker.get() == "Trạng thái"


@pytest.mark.gui
def test_card_shows_title_and_configured_properties(root):
    view = BoardView(root)
    view.pack(fill="both", expand=True)
    view.render(board_props(card_properties=["p-hours"]))
    assert view.card_lines(view.props["pages"][0]) == ["Giờ ước tính: 16"]
    view.render(board_props())  # mặc định: tối đa 2 thuộc tính, bỏ cột đang chia nhóm
    assert view.card_lines(view.props["pages"][0]) == ["Hạn: 02/12/2026 → 05/12/2026", "Giờ ước tính: 16"]


@pytest.mark.gui
def test_dragging_card_from_todo_to_in_progress_emits_one_card_drop(board, root):
    target = board._column_frames["in_progress"]
    x, y = target.winfo_rootx() + 60, target.winfo_rooty() + target.winfo_height() - 5  # thả cuối cột
    drag_card(board, "t2a", x, y)
    assert board.recorder.named("on_card_drop") == [("t2a", "in_progress", None)]
    assert board.recorder.named("on_row_open") == []


@pytest.mark.gui
def test_drop_above_existing_card_reports_before_page(board):
    target = board._column_frames["in_progress"]
    card = board._cards["t2"]
    drag_card(board, "t2a", target.winfo_rootx() + 60, card.winfo_rooty() + 2)
    assert board.recorder.named("on_card_drop") == [("t2a", "in_progress", "t2")]


@pytest.mark.gui
def test_drop_outside_any_column_keeps_card_and_emits_nothing(board):
    drag_card(board, "t2a", board.canvas.winfo_rootx() - 40, board.canvas.winfo_rooty() + 50)
    below = board.canvas.winfo_rooty() + board.canvas.winfo_height() + 80
    drag_card(board, "t2a", board.canvas.winfo_rootx() + 50, below)
    assert board.recorder.named("on_card_drop") == []


@pytest.mark.gui
def test_drop_on_same_position_in_same_column_emits_nothing(board):
    card = board._cards["t2"]
    drag_card(board, "t2", card.winfo_rootx() + 20, card.winfo_rooty() + card.winfo_height() - 2)
    assert board.recorder.named("on_card_drop") == []


@pytest.mark.gui
def test_reorder_within_column(root):
    props = board_props()
    props["pages"].append(copy.deepcopy(props["pages"][1]))
    props["pages"][-1].update(id="t3", title="Thẻ thứ hai")
    recorder = Recorder()
    view = BoardView(root, recorder.callbacks)
    view.pack(fill="both", expand=True)
    view.render(props)
    root.update()
    first = view._cards["t2"]
    drag_card(view, "t3", first.winfo_rootx() + 20, first.winfo_rooty() + 2)
    assert recorder.named("on_card_drop") == [("t3", "in_progress", "t2")]


@pytest.mark.gui
def test_click_without_drag_opens_the_record(board):
    title = board._cards["t1"].winfo_children()[0]
    mouse(title, "<ButtonPress-1>", 5, 5)
    mouse(title, "<ButtonRelease-1>", 5, 5)
    assert board.recorder.named("on_row_open") == [("t1",)]
    assert board.recorder.named("on_card_drop") == []


@pytest.mark.gui
def test_plus_in_column_creates_page_with_that_columns_value(board):
    column = next(c for c in board.columns if c.key == "in_progress")
    board.add_card(column)
    assert board.recorder.named("on_page_create") == [
        ({"p-status": {"option_id": "st_doing", "label": "Đang làm", "group": "in_progress"}},)
    ]


@pytest.mark.gui
def test_choosing_group_property_emits_callback(root):
    recorder = Recorder()
    view = BoardView(root, recorder.callbacks)
    view.pack(fill="both", expand=True)
    view.render(board_props())
    view.group_picker.set("Ưu tiên")
    view.group_picker.event_generate("<<ComboboxSelected>>")
    assert recorder.named("on_board_group_by_change") == [("p-prio",)]
    assert list(view.group_picker.cget("values")) == ["Trạng thái", "Ưu tiên", "Người làm"]


@pytest.mark.gui
def test_board_without_groupable_property_shows_hint(root):
    view = BoardView(root)
    view.pack(fill="both", expand=True)
    props = board_props()
    props["properties"] = [p for p in props["properties"] if p["type"] in ("title", "date")]
    view.render(props)
    assert view.columns == [] and view.board.winfo_children()
