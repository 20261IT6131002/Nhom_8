"""ORG-03: Tk widget wiring for selection, multi-tag mode, and live counts."""

import os
import tkinter as tk
from types import SimpleNamespace

import pytest

from notes_app.exceptions import AuthenticationError
from notes_app.models import Notebook, Tag
from notes_app.ui.context import UIContext
from notes_app.ui.events import EventBus, Events
from notes_app.ui.widgets.sidebar import Sidebar

pytestmark = pytest.mark.gui


class FakeNotebookService:
    def __init__(self):
        self.items = [Notebook(2, 7, "Học", "#AABBCC", note_count=4)]
        self.list_calls = 0

    def list_notebooks(self):
        self.list_calls += 1
        return self.items


class FakeTagService:
    def __init__(self):
        self.items = [Tag(3, 7, "Python", "#DDEEFF", note_count=2), Tag(4, 7, "Đồ án", note_count=1)]
        self.list_calls = 0

    def list_tags(self):
        self.list_calls += 1
        return self.items


@pytest.fixture
def sidebar_setup():
    if os.name != "nt" and not os.environ.get("DISPLAY"):
        pytest.skip("Không có màn hình để chạy Tk")
    try:
        root = tk.Tk()
        root.withdraw()
    except tk.TclError as exc:  # pragma: no cover
        pytest.skip(f"Tk không khả dụng: {exc}")
    notebooks, tags = FakeNotebookService(), FakeTagService()
    bus = EventBus()
    ctx = UIContext(SimpleNamespace(notebooks=notebooks, tags=tags), bus)
    widget = Sidebar(root, ctx)
    yield root, widget, ctx, notebooks, tags
    widget.destroy()
    root.destroy()


def test_sidebar_lists_counts_and_keeps_keyword_when_selection_changes(sidebar_setup):
    _root, sidebar, ctx, notebooks, tags = sidebar_setup
    assert sidebar.tree.item("notebook:2", "text") == "● Học  (4)"
    assert sidebar.tree.item("tag:3", "text") == "● #Python  (2)"

    ctx.filters.update(keyword="bài", notebook_id=99, tag_ids=(8,), only_pinned=True)
    sidebar.tree.selection_set("notebook:2")
    sidebar._on_select()

    query = ctx.filters.query
    assert query.notebook_id == 2
    assert query.keyword == "bài"
    assert query.tag_ids == () and not query.only_pinned and not query.archived and not query.trashed
    assert notebooks.list_calls >= 1 and tags.list_calls >= 1


def test_fixed_item_switch_resets_mutually_exclusive_sidebar_filters(sidebar_setup):
    _root, sidebar, ctx, _notebooks, _tags = sidebar_setup
    sidebar.tree.selection_set("fixed:archived")
    sidebar._on_select()
    assert ctx.filters.query.archived

    sidebar.tree.selection_set("fixed:inbox")
    sidebar._on_select()
    assert ctx.filters.query.uncategorized_only
    assert not ctx.filters.query.archived and not ctx.filters.query.trashed

    sidebar.tree.selection_set("fixed:pinned")
    sidebar._on_select()
    assert ctx.filters.query.only_pinned
    assert not ctx.filters.query.uncategorized_only


def test_multi_tag_checkbox_updates_filter_without_losing_keyword(sidebar_setup):
    _root, sidebar, ctx, _notebooks, _tags = sidebar_setup
    ctx.filters.update(keyword="python")
    sidebar.tree.selection_set(("tag:3", "tag:4"))
    sidebar._on_select()
    sidebar.match_all.set(True)
    sidebar._update_selected_tags()

    assert ctx.filters.query.tag_ids == (3, 4)
    assert ctx.filters.query.tag_match_all
    assert ctx.filters.query.keyword == "python"


def test_relevant_events_refresh_sidebar_counts(sidebar_setup):
    _root, sidebar, ctx, notebooks, tags = sidebar_setup
    before = notebooks.list_calls, tags.list_calls

    ctx.bus.publish(Events.NOTE_SAVED, note=None)
    ctx.bus.publish(Events.TAGS_CHANGED)

    assert notebooks.list_calls > before[0]
    assert tags.list_calls > before[1]


def test_login_resets_sidebar_selection_and_shared_filters(sidebar_setup):
    _root, sidebar, ctx, _notebooks, _tags = sidebar_setup
    ctx.filters.update(keyword="từ khóa", tag_ids=(3,), notebook_id=2, archived=True)
    sidebar.tree.selection_set("tag:3")
    sidebar._on_select()

    ctx.bus.publish(Events.USER_LOGGED_IN, user=None)

    assert sidebar.tree.selection() == ("fixed:all",)
    assert ctx.filters.query.keyword is None
    assert ctx.filters.query.tag_ids == () and ctx.filters.query.notebook_id is None
    assert not ctx.filters.query.archived and not ctx.filters.query.trashed


def test_sidebar_survives_unready_or_unauthenticated_services(sidebar_setup):
    _root, sidebar, _ctx, notebooks, tags = sidebar_setup

    def not_ready():
        raise NotImplementedError("ORG-01")

    def not_logged_in():
        raise AuthenticationError("Chưa đăng nhập")

    notebooks.list_notebooks = not_ready
    tags.list_tags = not_logged_in

    sidebar.refresh()

    assert sidebar.tree.get_children("group:notebooks") == ()
    assert sidebar.tree.get_children("group:tags") == ()
    assert sidebar.tree.selection() == ("fixed:all",)
