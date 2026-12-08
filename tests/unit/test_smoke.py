"""Smoke test: mọi module import được và container dựng được mà không cần MySQL."""

import importlib
import os
import pkgutil

import pytest

import notes_app
from notes_app.bootstrap import build_container
from notes_app.config import load_config


def _modules(skip_ui: bool):
    for info in pkgutil.walk_packages(notes_app.__path__, "notes_app."):
        if skip_ui and ".ui" in info.name:
            continue
        yield info.name


@pytest.mark.parametrize("name", list(_modules(skip_ui=True)))
def test_import_non_ui_modules(name):
    importlib.import_module(name)


def test_build_container_does_not_touch_database():
    container = build_container(load_config(env_file=None, environ={}))
    assert container.auth is not None and container.notes is not None


@pytest.mark.gui
def test_app_builds_and_shows_every_view():
    import tkinter

    from notes_app.ui.app import NotesApp

    if os.name != "nt" and not os.environ.get("DISPLAY"):
        pytest.skip("Không có màn hình để chạy Tk")
    try:
        app = NotesApp(build_container(load_config(env_file=None, environ={})))
    except tkinter.TclError as exc:  # pragma: no cover
        pytest.skip(f"Tk không khả dụng: {exc}")
    try:
        for name in ("login", "register", "main"):
            app.views.show(name)
            app.update_idletasks()
            assert app.views.current == name
    finally:
        app.destroy()
