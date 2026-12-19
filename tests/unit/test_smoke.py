import importlib
import os
import pkgutil
import re
from pathlib import Path

import pytest

import task_workspace
from task_workspace.bootstrap import build_container
from task_workspace.config import load_config

SRC = Path(task_workspace.__file__).parent


def _modules(skip_ui: bool):
    for info in pkgutil.walk_packages(task_workspace.__path__, "task_workspace."):
        if skip_ui and ".ui" in info.name:
            continue
        yield info.name


@pytest.mark.parametrize("name", list(_modules(skip_ui=True)))
def test_import_non_ui_modules(name):
    importlib.import_module(name)


@pytest.fixture
def container():
    return build_container(load_config(env_file=None, environ={}))


def test_build_container_does_not_touch_database(container):
    assert container.pages is not None and container.automations is not None
    assert container.db._pool is None


def test_filter_engine_and_engines_are_wired(container):
    from task_workspace.models import PropertyDefinition

    status_def = PropertyDefinition(id="p1", database_id="db", name="Status", slug="status", type="status")
    assert "group_is_set_to" in container.filters.supported_ops(status_def)
    assert container.rollups._attached is True
    assert container.graph._attached is True
    assert container.automations._attached is True


def test_no_unimplemented_task_stubs_remain():
    leftover = []
    for path in SRC.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        matches = re.findall(r'NotImplementedError\("([A-Z]+-\d+)"\)', text)
        if matches:
            leftover.append((path.name, matches))
    assert leftover == [], f"Còn hàm chưa hiện thực: {leftover}"


@pytest.mark.gui
def test_app_builds_and_renders_mock_props(container):
    import tkinter

    from task_workspace.ui.app import TaskWorkspaceApp

    if os.name != "nt" and not os.environ.get("DISPLAY"):
        pytest.skip("Không có màn hình để chạy Tk")
    try:
        app = TaskWorkspaceApp(container)
    except tkinter.TclError as exc:  # pragma: no cover
        pytest.skip(f"Tk không khả dụng: {exc}")
    try:
        app.update_idletasks()
        assert app.screen.current is not None and app.screen.current.layout_type == "table"
    finally:
        app.destroy()


@pytest.mark.gui
@pytest.mark.parametrize("layout", ["table", "list", "board", "timeline", "calendar"])
def test_every_layout_renders_mock_props(layout):
    import tkinter

    from task_workspace.ui.mock_props import MOCK_VIEW_PROPS
    from task_workspace.ui.views.database_screen import LAYOUTS

    if os.name != "nt" and not os.environ.get("DISPLAY"):
        pytest.skip("Không có màn hình để chạy Tk")
    try:
        root = tkinter.Tk()
    except tkinter.TclError as exc:  # pragma: no cover
        pytest.skip(f"Tk không khả dụng: {exc}")
    try:
        view = LAYOUTS[layout](root)
        view.render(MOCK_VIEW_PROPS)
        assert view.layout_type == layout
    finally:
        root.destroy()
