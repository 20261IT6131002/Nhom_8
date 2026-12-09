from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime

import pytest

from task_workspace.exceptions import DatabaseError, DuplicateError
from task_workspace.models import DatabaseDef, Page, PropertyDefinition, User
from task_workspace.repositories.database_repository import DatabaseRepository
from task_workspace.repositories.page_repository import PageRepository
from task_workspace.services.database_service import PageService
from task_workspace.services.hooks import HookBus, Hooks
from task_workspace.services.session import SessionManager
from task_workspace.utils.ids import new_id


class FakeCursor:
    def __init__(self, db: FakeDatabase) -> None:
        self.db = db
        self.rowcount = 1
        self._rows: list[dict] = []

    def execute(self, sql: str, params=None) -> None:
        self.db.statements.append((sql, params))
        if self.db.fail_on and self.db.fail_on in sql:
            raise self.db.failure
        if "SELECT id, type, config FROM property_definitions" in sql:
            self._rows = self.db.property_definitions
        elif "SELECT id FROM property_definitions" in sql and "type = 'title'" in sql:
            self._rows = [{"id": self.db.title_property_id}]
        else:
            self._rows = []

    def fetchall(self) -> list[dict]:
        return list(self._rows)

    def fetchone(self) -> dict | None:
        return self._rows[0] if self._rows else None


class FakeDatabase:
    def __init__(self) -> None:
        self.statements: list[tuple[str, object]] = []
        self.property_definitions: list[dict] = []
        self.title_property_id = "title-property"
        self.fail_on: str | None = None
        self.failure: Exception = RuntimeError("db failure")
        self.committed = False
        self.rolled_back = False

    @contextmanager
    def transaction(self):
        cursor = FakeCursor(self)
        try:
            yield cursor
        except Exception:
            self.rolled_back = True
            raise
        else:
            self.committed = True

    def fetch_one(self, sql: str, params=None):
        self.statements.append((sql, params))
        if self.fail_on and self.fail_on in sql:
            raise self.failure
        if "FROM databases WHERE id" in sql:
            return {
                "id": params[0], "workspace_id": "workspace", "name": "Tasks", "created_by": "user",
                "id_prefix": "TASK", "is_deleted": 0,
            }
        if "FROM pages WHERE id" in sql:
            return {
                "id": params[0], "workspace_id": "workspace", "database_id": "database",
                "created_by": "user", "title": "A task", "task_code": "TASK-1", "task_seq": 1,
                "sort_order": 1000.0, "is_archived": 0, "is_deleted": 0,
            }
        return None

    def fetch_all(self, sql: str, params=None):
        self.statements.append((sql, params))
        return []

    def execute(self, sql: str, params=None):
        self.statements.append((sql, params))
        return 1


def test_database_insert_persists_defaults_in_one_transaction():
    db = FakeDatabase()
    repo = DatabaseRepository(db)
    database = DatabaseDef("db", "ws", "Tasks", "user")
    title = PropertyDefinition("title", "db", "Name", "name", "title", is_system=True)
    status = PropertyDefinition("status", "db", "Status", "status", "status", position=1)

    result = repo.insert(database, [title, status])

    inserts = [sql for sql, _ in db.statements if sql.startswith("INSERT")]
    assert len(inserts) == 3
    assert db.committed and not db.rolled_back
    assert result.id == "db"


def test_database_insert_rolls_back_all_rows_on_failure():
    db = FakeDatabase()
    db.fail_on = "INSERT INTO property_definitions"
    db.failure = type("ConnectorFailure", (Exception,), {"errno": 1062})()
    repo = DatabaseRepository(db)

    with pytest.raises(DuplicateError):
        repo.insert(DatabaseDef("db", "ws", "Tasks", "user"), [
            PropertyDefinition("title", "db", "Name", "name", "title", is_system=True),
        ])

    assert db.rolled_back and not db.committed


def test_page_insert_writes_title_and_values_atomically_and_uses_trigger_code():
    db = FakeDatabase()
    db.property_definitions = [
        {"id": "title-property", "type": "title", "config": {}},
        {"id": "due", "type": "date", "config": {"include_time": False}},
    ]
    repo = PageRepository(db)
    page = Page("page", "workspace", "user", database_id="database", title="Prepare release")

    saved = repo.insert(page, {"due": {"start": "2026-12-10"}})

    writes = [(sql, params) for sql, params in db.statements if sql.startswith("INSERT INTO property_values")]
    assert len(writes) == 2
    assert any('"text":"Prepare release"' in params[3] for _, params in writes)
    assert any(params[4] == datetime(2026, 12, 10) for _, params in writes)
    assert saved.task_code == "TASK-1"
    assert db.committed


def test_page_insert_rolls_back_if_initial_property_value_fails():
    db = FakeDatabase()
    db.property_definitions = [
        {"id": "title-property", "type": "title", "config": {}},
        {"id": "p", "type": "text", "config": {}},
    ]
    db.fail_on = "INSERT INTO property_values"
    db.failure = type("ConnectorFailure", (Exception,), {"errno": 1062})()
    repo = PageRepository(db)

    with pytest.raises(DuplicateError):
        repo.insert(Page("page", "workspace", "user", database_id="database"), {"p": {"text": "x"}})

    assert db.rolled_back and not db.committed


def test_unexpected_repository_error_is_wrapped_as_database_error():
    db = FakeDatabase()
    db.fail_on = "SELECT * FROM pages"
    repo = PageRepository(db)

    with pytest.raises(DatabaseError):
        repo.get("missing")


def test_page_property_write_publishes_old_and_new_values_and_date_hook():
    session = SessionManager()
    session.start(User(id="user", full_name="User", email="user@example.test"))
    hooks = HookBus()
    received: list[tuple[str, dict]] = []
    hooks.subscribe(Hooks.PROPERTY_EDITED, lambda **payload: received.append(("property", payload)))
    hooks.subscribe(Hooks.DATES_CHANGED, lambda **payload: received.append(("date", payload)))

    class Pages:
        def set_property_value(self, page_id, property_id, value):
            return {"start": "2026-12-01"}, value, "date", "database"

        def get_with_values(self, page_id):
            return "page-with-values"

    result = PageService(Pages(), hooks, session).set_property_value("page", "due", {"start": "2026-12-10"})

    assert result == "page-with-values"
    assert [event for event, _ in received] == ["property", "date"]
    assert received[0][1]["old"] == {"start": "2026-12-01"}
    assert received[0][1]["new"] == {"start": "2026-12-10"}

