"""Smoke test: mọi module import được, container dựng được và các hàm chưa làm ném đúng mã nhiệm vụ."""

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


def test_stubs_raise_their_task_code(container):
    with pytest.raises(NotImplementedError, match="API-01"):
        container.databases.list_databases("w")
    with pytest.raises(NotImplementedError, match="API-04"):
        container.filters.supported_ops(None)
    with pytest.raises(NotImplementedError, match="ENG-05"):
        container.automations.attach()


def test_task_codes_in_source_belong_to_known_codes():
    """Mọi `NotImplementedError("X")` / `TODO(X)` phải dùng mã nhiệm vụ có trong docs/issues."""
    known = set(re.findall(r"`((?:DB|VIEW|CMP|API|ENG)-\d{2})`", "".join(
        p.read_text(encoding="utf-8") for p in (SRC.parents[1] / "docs" / "issues").glob("TV-*.md")
    )))
    used = set()
    for path in SRC.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        used |= set(re.findall(r'NotImplementedError\("([A-Z]+-\d+)"\)|TODO\(([A-Z]+-\d+)\)', text))
    flat = {code for pair in used for code in pair if code}
    assert flat, "khung xương phải còn mã nhiệm vụ chưa làm"
    assert flat <= known, f"Mã không có trong docs/issues: {sorted(flat - known)}"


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
