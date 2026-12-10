"""VIEW-05: Linked View nhúng trên Dashboard."""

from __future__ import annotations

import copy

import pytest
from helpers_tk import Recorder

from task_workspace.ui.mock_props import MOCK_VIEW_PROPS
from task_workspace.ui.views.linked_view_embed import DashboardPage, LinkedViewEmbed

pytestmark = pytest.mark.gui


def _top_child(container):
    """Widget con nằm trên cùng (thứ tự xếp chồng Tk: phần tử cuối là trên cùng)."""
    return container.nametowidget(container.tk.call("winfo", "children", container)[-1])


def block_props(name, layout, page_ids, **view_config):
    props = copy.deepcopy(MOCK_VIEW_PROPS)
    props["pages"] = [p for p in props["pages"] if p["id"] in page_ids]
    props["view"] = {"id": f"lv-{name}", "name": name, "layout_type": layout, "view_config": view_config}
    return props


def test_embed_shows_name_arrow_and_source_without_copying_data(root):
    embed = LinkedViewEmbed(root)
    embed.pack(fill="both", expand=True)
    embed.render(block_props("Việc của tôi hôm nay", "list", ["t2", "t2a"]))
    assert embed.name_label.cget("text") == "Việc của tôi hôm nay"
    assert embed.arrow.cget("text") == "↗" and embed.arrow.winfo_manager() == "pack"
    assert "Tasks" in embed.source_label.cget("text")
    assert embed.inner is not None and embed.inner.layout_type == "list"
    assert list(embed.inner.tree.get_children()) == ["t2", "t2a"]


def test_arrow_can_be_hidden_by_view_config(root):
    embed = LinkedViewEmbed(root)
    embed.pack(fill="both", expand=True)
    embed.render(block_props("Khối", "list", ["t1"], show_source_arrow=False))
    assert embed.arrow.winfo_manager() == ""


def test_two_embeds_of_same_database_with_different_filters_are_independent(root):
    page = DashboardPage(root)
    page.pack(fill="both", expand=True)
    page.render([
        {"props": block_props("Hôm nay", "list", ["t2", "t2a"])},
        {"props": block_props("Quá hạn", "board", ["t1"], board_group_by_property_id="p-status")},
    ])
    first, second = page.embeds
    assert first.inner.layout_type == "list" and second.inner.layout_type == "board"
    assert list(first.inner.tree.get_children()) == ["t2", "t2a"]
    assert set(second.inner._cards) == {"t1"}
    page.render([{"props": block_props("Chỉ một", "list", ["t1"])}])  # bớt khối: khối thừa bị gỡ
    assert len(page.embeds) == 1 and list(page.embeds[0].inner.tree.get_children()) == ["t1"]


def test_lost_source_shows_message_and_restore_button_emits_callback(root):
    recorder = Recorder()
    embed = LinkedViewEmbed(root, recorder.callbacks)
    embed.pack(fill="both", expand=True)
    embed.render(block_props("Dự án", "table", ["t1"]), source_available=False)
    root.update()
    assert embed.inner is None and embed.lost.winfo_ismapped()
    assert "thùng rác" in embed.lost_message.cget("text")
    embed.restore_button.invoke()
    assert recorder.named("on_linked_source_restore") == [("db-tasks",)]
    embed.render(block_props("Dự án", "table", ["t1"]), source_available=True)  # sau khi khôi phục
    root.update()
    assert embed.inner is not None and not embed.lost.winfo_ismapped()


def test_actions_inside_embed_use_the_same_callbacks_as_the_source_view(root):
    recorder = Recorder()
    embed = LinkedViewEmbed(root, recorder.callbacks)
    embed.pack(fill="both", expand=True)
    embed.render(block_props("Khối", "list", ["t1"]))
    embed.inner.new_button.invoke()
    embed.inner._open_target = "t1"
    embed.inner._open_current()
    assert recorder.named("on_page_create") == [({},)]
    assert recorder.named("on_row_open") == [("t1",)]


def test_timeline_embed_without_date_axis_shows_hint_instead_of_breaking(root):
    embed = LinkedViewEmbed(root)
    embed.pack(fill="both", expand=True)
    embed.render(block_props("Lịch trình", "timeline", ["t1"]))
    assert embed.inner is None and "Date" in embed.notice.cget("text")


def test_app_dashboard_has_independent_blocks_and_restore_flow(app):
    app.show_dashboard()
    app.update()
    assert [e.name_label.cget("text") for e in app.dashboard.embeds] == [
        "Việc của tôi hôm nay", "Việc quá hạn", "Dự án đang chạy",
    ]
    lost = app.dashboard.embeds[2]
    assert lost.inner is None
    lost.restore_button.invoke()  # → MockSession.restore_source → vẽ lại Dashboard
    app.update()
    assert app.dashboard.embeds[2].inner is not None
    assert app.current_page == "dashboard" and _top_child(app.screen.master) is app.dashboard
    app._on_database_selected("db-tasks")
    assert app.current_page == "database" and _top_child(app.screen.master) is app.screen


def test_app_opens_on_database_screen_not_on_empty_dashboard():
    """Hồi quy: DashboardPage tạo sau từng đè lên màn hình Database khiến ứng dụng mở ra trắng."""
    import tkinter

    from task_workspace.bootstrap import build_container
    from task_workspace.config import load_config
    from task_workspace.ui.app import TaskWorkspaceApp

    try:
        fresh = TaskWorkspaceApp(build_container(load_config(env_file=None, environ={})))
    except tkinter.TclError as exc:  # pragma: no cover
        pytest.skip(f"Tk không khả dụng: {exc}")
    try:
        assert fresh.current_page == "database" and _top_child(fresh.screen.master) is fresh.screen
    finally:
        fresh.destroy()
