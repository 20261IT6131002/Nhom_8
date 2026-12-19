from __future__ import annotations

import os
import re
import tkinter
from pathlib import Path

import mysql.connector
import pytest

from task_workspace.config import DatabaseConfig
from task_workspace.db import Database

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SQL_SCHEMA_PATH = PROJECT_ROOT / "database" / "01_schema_mysql.sql"
SQL_SEED_PATH = PROJECT_ROOT / "database" / "02_seed_data_mysql.sql"


def split_mysql_script(sql_text: str) -> list[str]:
    delimiter = ";"
    statements: list[str] = []
    buffer: list[str] = []

    for raw_line in sql_text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        delim_match = re.match(r"(?i)^DELIMITER\s+(\S+)$", stripped)
        if delim_match:
            delimiter = delim_match.group(1)
            continue
        buffer.append(raw_line)
        joined = "\n".join(buffer).rstrip()
        if joined.endswith(delimiter):
            stmt = joined[: -len(delimiter)].strip()
            if stmt:
                statements.append(stmt)
            buffer.clear()

    leftover = "\n".join(buffer).strip()
    if leftover:
        statements.append(leftover)
    return statements


def apply_sql_script(config: DatabaseConfig, script_path: Path) -> None:
    raw_sql = script_path.read_text(encoding="utf-8")
    target_sql = raw_sql.replace("`task_workspace_db`", f"`{config.database}`")
    statements = split_mysql_script(target_sql)

    conn = mysql.connector.connect(
        host=config.host,
        port=config.port,
        user=config.user,
        password=config.password,
        charset="utf8mb4",
        autocommit=True,
    )
    try:
        cur = conn.cursor()
        try:
            for stmt in statements:
                cur.execute(stmt)
                if cur.with_rows:
                    cur.fetchall()
        finally:
            cur.close()
    finally:
        conn.close()


@pytest.fixture
def test_db_config() -> DatabaseConfig:
    host = os.environ.get("TW_TEST_DB_HOST")
    if not host:
        pytest.skip("Chưa đặt TW_TEST_DB_HOST — bỏ qua integration test")
    return DatabaseConfig(
        host=host,
        port=int(os.environ.get("TW_TEST_DB_PORT", "3306")),
        user=os.environ.get("TW_TEST_DB_USER", "root"),
        password=os.environ.get("TW_TEST_DB_PASSWORD", ""),
        database=os.environ.get("TW_TEST_DB_NAME", "task_workspace_test_db"),
        pool_size=4,
    )


@pytest.fixture
def apply_schema_sql(test_db_config: DatabaseConfig):

    def _apply() -> None:
        apply_sql_script(test_db_config, SQL_SCHEMA_PATH)

    return _apply


@pytest.fixture
def seeded_test_db(test_db_config: DatabaseConfig):
    apply_sql_script(test_db_config, SQL_SCHEMA_PATH)
    apply_sql_script(test_db_config, SQL_SEED_PATH)
    db = Database(test_db_config)
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(scope="session")
def app():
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
    window = tkinter.Toplevel(app)
    window.geometry("900x520+40+40")
    yield window
    window.destroy()
