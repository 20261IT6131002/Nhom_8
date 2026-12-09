"""VIEW-01: thanh Tab View, toolbar, lời nhắc chọn Date, danh sách Database (cần Tk — đánh dấu `gui`)."""

from __future__ import annotations

import copy
import os
import tkinter

import pytest

from task_workspace.ui.callbacks import ViewCallbacks
from task_workspace.ui.mock_props import MOCK_VIEW_PROPS
from task_workspace.ui.views import view_tabs
from task_workspace.ui.views.database_screen import DatabaseScreen
from task_workspace.ui.views.view_tabs import NewViewDialog

pytestmark = pytest.mark.gui


class Recorder:
    """Callback giả: ghi lại (tên, đối số) theo thứ tự gọi."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple]] = []
        self.callbacks = ViewCallbacks(**{
            name: self._make(name)
            for name in (
                "on_view_select", "on_view_create", "on_view_rename", "on_view_reorder", "on_open_filter",
                "on_open_sort", "on_open_group", "on_open_properties", "on_page_create", "on_date_property_pick",
            )
        })

    def _make(self, name: str):
        def record(*args):
            self.calls.append((name, args))

        return record

    def named(self, name: str) -> list[tuple]:
        return [args for n, args in self.calls if n == name]


@pytest.fixture(scope="module")
def app():
    """Một cửa sổ Tk dùng chung cho cả file (tạo nhiều Tk liên tiếp dễ lỗi nạp Tcl trên Windows)."""
    from task_workspace.bootstrap import build_container
    from task_workspace.config import load_config
    from task_workspace.ui.app import TaskWorkspaceApp

    if os.name != "nt" and not os.environ.get("DISPLAY"):
        pytest.skip("Không có màn hình để chạy Tk")
    try:
        window = TaskWorkspaceApp(build_container(load_config(env_file=None, environ={})))
    except tkinter.TclError as exc:  # pragma: no cover
        pytest.skip(f"Tk không khả dụng: {exc}")
    window.geometry("900x500")
    yield window
    window.destroy()


@pytest.fixture
def root(app):
    """Khung con sạch cho từng test, nằm trong cửa sổ dùng chung."""
    frame = tkinter.Frame(app)
    frame.pack(fill="both", expand=True)
    yield frame
    frame.destroy()


@pytest.fixture
def screen(root):
    recorder = Recorder()
    widget = DatabaseScreen(root, recorder.callbacks)
    widget.pack(fill="both", expand=True)
    widget.render(copy.deepcopy(MOCK_VIEW_PROPS))
    root.update()
    widget.recorder = recorder  # type: ignore[attr-defined]
    return widget


def _click(widget: tkinter.Misc, x: int = 5, y: int = 5) -> None:
    rootx, rooty = widget.winfo_rootx() + x, widget.winfo_rooty() + y
    widget.event_generate("<ButtonPress-1>", x=x, y=y, rootx=rootx, rooty=rooty)
    widget.event_generate("<ButtonRelease-1>", x=x, y=y, rootx=rootx, rooty=rooty)


def _drag(widget: tkinter.Misc, to_root_x: int) -> None:
    y = widget.winfo_height() // 2
    start = widget.winfo_rootx() + widget.winfo_width() // 2
    widget.event_generate("<ButtonPress-1>", x=widget.winfo_width() // 2, y=y, rootx=start, rooty=0)
    for step in range(1, 6):
        x_root = start + (to_root_x - start) * step // 5
        widget.event_generate("<B1-Motion>", x=x_root - widget.winfo_rootx(), y=y, rootx=x_root, rooty=0)
    widget.event_generate(
        "<ButtonRelease-1>", x=to_root_x - widget.winfo_rootx(), y=y, rootx=to_root_x, rooty=0
    )


def test_tabs_show_all_five_layouts_and_selected_one(screen):
    assert screen.tabs.order == ["v-table", "v-board", "v-timeline", "v-calendar", "v-list"]
    assert screen.tabs.selected == "v-table"
    assert screen.current is not None and screen.current.layout_type == "table"


def test_clicking_each_tab_emits_on_view_select(screen, root):
    for view_id in screen.tabs.order:
        _click(screen.tabs._tabs[view_id])
    assert screen.recorder.named("on_view_select") == [(v,) for v in screen.tabs.order]


def test_render_keeps_selected_tab_and_layout(screen):
    props = copy.deepcopy(MOCK_VIEW_PROPS)
    props["view"] = dict(props["views"][1])
    screen.render(props)
    assert screen.tabs.selected == "v-board" and screen.current.layout_type == "board"
    screen.render(props)  # render lại cùng props: không đổi tab, không dựng lại layout
    layout = screen.current
    screen.render(props)
    assert screen.tabs.selected == "v-board" and screen.current is layout


def test_drag_tab_reorders_and_emits_final_order_once(screen, root):
    first, third = screen.tabs._tabs["v-table"], screen.tabs._tabs["v-timeline"]
    _drag(first, third.winfo_rootx() + third.winfo_width() - 2)
    root.update()
    expected = ["v-board", "v-timeline", "v-table", "v-calendar", "v-list"]
    assert screen.tabs.order == expected
    assert screen.recorder.named("on_view_reorder") == [(expected,)]
    assert screen.recorder.named("on_view_select") == []  # kéo thả không bị tính là bấm chọn


def test_drag_without_moving_selects_instead_of_reordering(screen):
    _click(screen.tabs._tabs["v-list"])
    assert screen.recorder.named("on_view_reorder") == []
    assert screen.recorder.named("on_view_select") == [("v-list",)]


def test_move_tab_clamps_index(screen):
    screen.tabs.move_tab("v-table", 99)
    assert screen.tabs.order[-1] == "v-table"
    screen.tabs.move_tab("v-table", -5)
    assert screen.tabs.order[0] == "v-table"


def test_rename_tab_emits_on_view_rename_only_when_changed(screen):
    screen.tabs.begin_rename("v-board")
    screen.tabs.commit_rename("v-board", "  Việc đang làm  ")
    assert screen.recorder.named("on_view_rename") == [("v-board", "Việc đang làm")]
    screen.tabs.begin_rename("v-board")
    screen.tabs.commit_rename("v-board", "Kanban")  # không đổi
    screen.tabs.begin_rename("v-board")
    screen.tabs.commit_rename("v-board", "   ")  # rỗng
    assert len(screen.recorder.named("on_view_rename")) == 1


def test_plus_button_asks_name_and_layout_then_emits_on_view_create(screen, monkeypatch):
    monkeypatch.setattr(view_tabs, "ask_new_view", lambda _parent: ("Kanban Board", "board"))
    _click(screen.tabs.add_button)
    assert screen.recorder.named("on_view_create") == [("Kanban Board", "board")]
    monkeypatch.setattr(view_tabs, "ask_new_view", lambda _parent: None)  # huỷ
    _click(screen.tabs.add_button)
    assert len(screen.recorder.named("on_view_create")) == 1


def test_new_view_dialog_defaults_name_to_layout_until_typed(root):
    dialog = NewViewDialog(root)
    dialog.layout_box.set("Kanban")
    dialog._on_layout_changed()
    assert dialog._title_var.get() == "Kanban"
    dialog.update()
    dialog.name_entry.focus_force()
    dialog.update()
    dialog.name_entry.event_generate("<Key>", keysym="a")
    dialog.layout_box.set("Lịch")
    dialog._on_layout_changed()
    assert dialog._title_var.get() == "aKanban"  # đã gõ tay → không bị đè bởi tên layout
    dialog.submit()
    assert dialog.result == ("aKanban", "calendar")


def test_new_view_dialog_blank_name_falls_back_to_layout_label(root):
    dialog = NewViewDialog(root)
    dialog._title_var.set("   ")
    dialog.layout_box.set("Timeline")
    dialog.submit()
    assert dialog.result == ("Timeline", "timeline")


def test_toolbar_buttons_emit_callbacks(screen):
    for key in ("filter", "sort", "group", "properties", "new"):
        screen.toolbar.buttons[key].invoke()
    assert [n for n, _ in screen.recorder.calls] == [
        "on_open_filter", "on_open_sort", "on_open_group", "on_open_properties", "on_page_create",
    ]
    assert screen.recorder.named("on_page_create") == [({},)]
    assert screen.toolbar.title.cget("text") == "Tasks"


def test_timeline_without_date_axis_shows_prompt_and_picks_existing_date_property(screen):
    props = copy.deepcopy(MOCK_VIEW_PROPS)
    props["view"] = {"id": "v-timeline", "name": "Timeline", "layout_type": "timeline", "view_config": {}}
    screen.render(props)
    assert screen.current is None and screen.date_prompt.winfo_manager() == "grid"
    screen.date_prompt.button.invoke()
    assert screen.recorder.named("on_date_property_pick") == [("p-due",)]


def test_calendar_without_any_date_property_asks_backend_to_create_one(screen):
    props = copy.deepcopy(MOCK_VIEW_PROPS)
    props["properties"] = [p for p in props["properties"] if p["type"] != "date"]
    props["view"] = {"id": "v-calendar", "name": "Lịch", "layout_type": "calendar", "view_config": {}}
    screen.render(props)
    assert screen.current is None
    screen.date_prompt.button.invoke()
    assert screen.recorder.named("on_date_property_pick") == [("",)]


def test_prompt_disappears_once_date_axis_is_set(screen):
    props = copy.deepcopy(MOCK_VIEW_PROPS)
    props["view"] = {"id": "v-timeline", "name": "Timeline", "layout_type": "timeline", "view_config": {}}
    screen.render(props)
    props["view"] = dict(props["views"][2])  # đã có date_property_id
    screen.render(props)
    assert screen.date_prompt.winfo_manager() == "" and screen.current.layout_type == "timeline"


def test_app_switches_between_all_five_tabs_and_databases(app):
    from task_workspace.ui.events import Events

    app.update()
    seen = []
    for view_id in list(app.screen.tabs.order):
        _click(app.screen.tabs._tabs[view_id])
        app.update()
        seen.append(app.screen.current.layout_type)
    assert seen == ["table", "board", "timeline", "calendar", "list"]

    # tạo / đổi tên / sắp xếp đi qua MockSession và vẽ lại đúng
    app.session.create_view("Việc của tôi", "board")
    app.update()
    assert app.screen.tabs.selected == app.screen.tabs.order[-1]
    new_id = app.screen.tabs.selected
    app.session.rename_view(new_id, "Việc hôm nay")
    app.update()
    assert app.screen.tabs._views[new_id]["name"] == "Việc hôm nay"
    app.session.reorder_views([new_id] + [v for v in app.screen.tabs.order if v != new_id])
    app.update()
    assert app.screen.tabs.order[0] == new_id

    app.database_list.selection_clear(0, "end")
    app.database_list.selection_set(1)
    app.database_list.event_generate("<<ListboxSelect>>")
    app.update()
    assert app.screen.toolbar.title.cget("text") == "Projects"
    assert app.screen.tabs.order == ["pv-table", "pv-board"]

    got = []
    app.ctx.bus.subscribe(Events.VIEW_CHANGED, lambda database_id, view_id: got.append((database_id, view_id)))
    app.session.select_view("pv-board")
    assert got == [("db-projects", "pv-board")]
    app.session.callbacks.on_open_filter()
    assert "Filter" in app.status.cget("text")
