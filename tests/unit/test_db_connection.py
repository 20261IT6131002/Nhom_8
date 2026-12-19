from __future__ import annotations

from typing import Any

import mysql.connector
import pytest

from task_workspace.config import DatabaseConfig
from task_workspace.db import Database
from task_workspace.db import connection as conn_module
from task_workspace.exceptions import DatabaseError, DuplicateError


class FakeCursor:
    def __init__(
        self,
        *,
        rows: list[dict[str, Any]] | None = None,
        rowcount: int = 1,
        execute_error: Exception | None = None,
        close_error: Exception | None = None,
    ) -> None:
        self._rows = list(rows or [])
        self.rowcount = rowcount
        self._execute_error = execute_error
        self._close_error = close_error
        self.executed: list[tuple[str, Any]] = []
        self.closed = False

    def execute(self, sql: str, params: Any = None) -> None:
        self.executed.append((sql, params))
        if self._execute_error is not None:
            raise self._execute_error

    def fetchone(self) -> dict[str, Any] | None:
        return self._rows[0] if self._rows else None

    def fetchall(self) -> list[dict[str, Any]]:
        return list(self._rows)

    def close(self) -> None:
        self.closed = True
        if self._close_error is not None:
            raise self._close_error


class FakeRawConnection:
    def __init__(self) -> None:
        self.cmd_queries: list[str] = []

    def cmd_query(self, sql: str) -> None:
        self.cmd_queries.append(sql)


class FakePooledConnection:
    def __init__(
        self,
        cursor: FakeCursor,
        *,
        commit_error: Exception | None = None,
        rollback_error: Exception | None = None,
        close_error: Exception | None = None,
        support_buffered: bool = True,
    ) -> None:
        self._cursor = cursor
        self._cnx = FakeRawConnection()
        self._commit_error = commit_error
        self._rollback_error = rollback_error
        self._close_error = close_error
        self._support_buffered = support_buffered
        self.committed = False
        self.rolled_back = False
        self.closed = False
        self.cursor_kwargs: list[dict[str, Any]] = []

    def cursor(self, dictionary: bool = False, **kwargs: Any) -> FakeCursor:
        if not self._support_buffered and "buffered" in kwargs:
            raise TypeError("buffered not supported")
        self.cursor_kwargs.append({"dictionary": dictionary, **kwargs})
        return self._cursor

    def commit(self) -> None:
        if self._commit_error is not None:
            raise self._commit_error
        self.committed = True

    def rollback(self) -> None:
        if self._rollback_error is not None:
            raise self._rollback_error
        self.rolled_back = True

    def close(self) -> None:
        self.closed = True
        if self._close_error is not None:
            raise self._close_error


class FakePool:
    def __init__(self, connections: list[FakePooledConnection], *, init_kwargs: dict[str, Any]) -> None:
        self.init_kwargs = init_kwargs
        self._connections = list(connections)
        self.removed = False

    def get_connection(self) -> FakePooledConnection:
        return self._connections.pop(0)

    def _remove_connections(self) -> int:
        self.removed = True
        return 0


def _cfg() -> DatabaseConfig:
    return DatabaseConfig(
        host="127.0.0.1",
        port=3306,
        user="tw_user",
        password="secret",
        database="task_workspace_db",
        pool_size=3,
    )


def _patch_pool(monkeypatch: pytest.MonkeyPatch, connections: list[FakePooledConnection]) -> list[FakePool]:
    created: list[FakePool] = []

    def factory(**kwargs: Any) -> FakePool:
        pool = FakePool(connections, init_kwargs=kwargs)
        created.append(pool)
        return pool

    monkeypatch.setattr(conn_module.pooling, "MySQLConnectionPool", factory)
    return created


def test_init_is_lazy_and_does_not_create_pool(monkeypatch: pytest.MonkeyPatch) -> None:
    called = False

    def fail_factory(**kwargs: Any) -> Any:
        nonlocal called
        called = True
        raise AssertionError("Không được tạo pool trong __init__")

    monkeypatch.setattr(conn_module.pooling, "MySQLConnectionPool", fail_factory)
    db = Database(_cfg())
    assert called is False
    db.close()


def test_pool_config_sets_utf8mb4_and_plus07_timezone(monkeypatch: pytest.MonkeyPatch) -> None:
    cur = FakeCursor(rows=[{"ok": 1}])
    conn = FakePooledConnection(cur)
    pools = _patch_pool(monkeypatch, [conn])

    db = Database(_cfg())
    assert db.ping() is True
    assert len(pools) == 1
    kwargs = pools[0].init_kwargs
    assert kwargs["charset"] == "utf8mb4"
    assert kwargs["time_zone"] == "+07:00"
    assert kwargs["pool_size"] == 3
    assert kwargs["pool_reset_session"] is True
    assert kwargs["autocommit"] is False
    assert conn._cnx.cmd_queries == ["SET @@session.time_zone = '+07:00'"]
    assert conn.closed is True and cur.closed is True


def test_ping_returns_false_when_mysql_unreachable(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken_pool(**kwargs: Any) -> Any:
        raise mysql.connector.InterfaceError(errno=2003, msg="Can't connect to MySQL server")

    monkeypatch.setattr(conn_module.pooling, "MySQLConnectionPool", broken_pool)
    db = Database(_cfg())
    assert db.ping() is False


def test_fetch_one_and_fetch_all(monkeypatch: pytest.MonkeyPatch) -> None:
    cur1 = FakeCursor(rows=[{"id": "p1", "title": "Task A"}])
    cur2 = FakeCursor(rows=[])
    cur3 = FakeCursor(rows=[{"id": "p1"}, {"id": "p2"}])
    c1, c2, c3 = FakePooledConnection(cur1), FakePooledConnection(cur2), FakePooledConnection(cur3)
    _patch_pool(monkeypatch, [c1, c2, c3])

    db = Database(_cfg())
    assert db.fetch_one("SELECT * FROM pages WHERE id = %s", ("p1",)) == {"id": "p1", "title": "Task A"}
    assert db.fetch_one("SELECT * FROM pages WHERE id = %s", ("missing",)) is None
    assert db.fetch_all("SELECT id FROM pages") == [{"id": "p1"}, {"id": "p2"}]
    assert cur1.executed == [("SELECT * FROM pages WHERE id = %s", ("p1",))]
    assert cur3.executed == [("SELECT id FROM pages", None)]
    assert all(c.closed for c in (c1, c2, c3))


def test_execute_commits_and_returns_rowcount(monkeypatch: pytest.MonkeyPatch) -> None:
    cur = FakeCursor(rowcount=2)
    conn = FakePooledConnection(cur)
    _patch_pool(monkeypatch, [conn])

    db = Database(_cfg())
    affected = db.execute("UPDATE pages SET is_deleted = 1 WHERE database_id = %s", ("db-1",))
    assert affected == 2
    assert conn.committed is True and conn.rolled_back is False and conn.closed is True


def test_transaction_rolls_back_and_wraps_duplicate_1062(monkeypatch: pytest.MonkeyPatch) -> None:
    dup_err = mysql.connector.IntegrityError(errno=1062, msg="Duplicate entry 'title' for key 'uq_prop_def_one_title'")
    cur = FakeCursor(execute_error=dup_err)
    conn = FakePooledConnection(cur)
    _patch_pool(monkeypatch, [conn])

    db = Database(_cfg())
    with pytest.raises(DuplicateError, match="trùng lặp"), db.transaction() as tx:
        tx.execute("INSERT INTO property_definitions VALUES (...)")

    assert conn.rolled_back is True and conn.committed is False and conn.closed is True and cur.closed is True


def test_transaction_rolls_back_and_wraps_generic_mysql_error(monkeypatch: pytest.MonkeyPatch) -> None:
    op_err = mysql.connector.OperationalError(errno=1205, msg="Lock wait timeout exceeded")
    cur = FakeCursor(execute_error=op_err)
    conn = FakePooledConnection(cur)
    _patch_pool(monkeypatch, [conn])

    db = Database(_cfg())
    with pytest.raises(DatabaseError, match="MySQL"):
        db.execute("UPDATE pages SET title = %s", ("X",))

    assert conn.rolled_back is True and conn.committed is False and conn.closed is True


def test_transaction_rolls_back_and_preserves_python_exception(monkeypatch: pytest.MonkeyPatch) -> None:
    cur = FakeCursor()
    conn = FakePooledConnection(cur)
    _patch_pool(monkeypatch, [conn])

    db = Database(_cfg())
    with pytest.raises(ValueError, match="nghiệp vụ lỗi"), db.transaction() as tx:
        tx.execute("INSERT INTO pages VALUES (%s)", ("p1",))
        raise ValueError("nghiệp vụ lỗi")

    assert conn.rolled_back is True and conn.committed is False and conn.closed is True


def test_cursor_fallback_without_buffered_kwarg(monkeypatch: pytest.MonkeyPatch) -> None:
    cur = FakeCursor(rows=[{"n": 42}])
    conn = FakePooledConnection(cur, support_buffered=False)
    _patch_pool(monkeypatch, [conn])

    db = Database(_cfg())
    assert db.fetch_one("SELECT 42 AS n") == {"n": 42}
    assert conn.cursor_kwargs == [{"dictionary": True}]


def test_close_removes_connections_and_is_idempotent(monkeypatch: pytest.MonkeyPatch) -> None:
    cur1, cur2 = FakeCursor(rows=[{"ok": 1}]), FakeCursor(rows=[{"ok": 1}])
    c1, c2 = FakePooledConnection(cur1), FakePooledConnection(cur2)
    pools = _patch_pool(monkeypatch, [c1, c2])

    db = Database(_cfg())
    assert db.ping() is True
    db.close()
    assert pools[0].removed is True
    db.close()

    _patch_pool(monkeypatch, [c2])
    assert db.ping() is True
