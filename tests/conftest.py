from __future__ import annotations

import os
import tkinter

import pytest

from task_workspace.config import DatabaseConfig


@pytest.fixture
def test_db_config() -> DatabaseConfig:
    """Cấu hình MySQL dành riêng cho integration test (KHÔNG dùng DB thật của bạn!).

    Đặt TW_TEST_DB_HOST / _PORT / _USER / _PASSWORD / _NAME; thiếu HOST → test tự bỏ qua.
    """
    host = os.environ.get("TW_TEST_DB_HOST")
    if not host:
        pytest.skip("Chưa đặt TW_TEST_DB_HOST — bỏ qua integration test")
    return DatabaseConfig(
        host=host,
        port=int(os.environ.get("TW_TEST_DB_PORT", "3306")),
        user=os.environ.get("TW_TEST_DB_USER", "root"),
        password=os.environ.get("TW_TEST_DB_PASSWORD", ""),
        database=os.environ.get("TW_TEST_DB_NAME", "task_workspace_test_db"),
        pool_size=2,
    )


@pytest.fixture(scope="session")
def app():
    """Một cửa sổ Tk dùng chung cho mọi test GUI (tạo nhiều Tk liên tiếp dễ lỗi nạp Tcl trên Windows)."""
    from task_workspace.bootstrap import build_container
    from task_workspace.config import load_config
    from task_workspace.ui.app import TaskWorkspaceApp

    if os.name != "nt" and not os.environ.get("DISPLAY"):
        pytest.skip("Không có màn hình để chạy Tk")
    try:
        window = TaskWorkspaceApp(build_container(load_config(env_file=None, environ={})))
    except tkinter.TclError as exc:  # pragma: no cover
        pytest.skip(f"Tk không khả dụng: {exc}")
    window.geometry("1000x560")
    yield window
    window.destroy()


@pytest.fixture
def root(app):
    """Cửa sổ con (Toplevel) sạch cho từng test, đủ lớn để các widget có kích thước thật."""
    window = tkinter.Toplevel(app)
    window.geometry("900x520+40+40")
    yield window
    window.destroy()
