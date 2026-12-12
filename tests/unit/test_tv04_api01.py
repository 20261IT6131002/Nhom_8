from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime

import pytest

from task_workspace.exceptions import DatabaseError, DuplicateError, NotFoundError, ValidationError
from task_workspace.models import DatabaseDef, Page, PageBlock, PropertyDefinition, User
from task_workspace.repositories.block_repository import BlockRepository
from task_workspace.repositories.database_repository import DatabaseRepository
from task_workspace.repositories.page_repository import PageRepository
from task_workspace.repositories.property_repository import PropertyRepository
from task_workspace.services.database_service import BlockService, DatabaseService, PageService
from task_workspace.services.hooks import HookBus, Hooks
from task_workspace.services.session import SessionManager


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
        if "FROM `databases` WHERE id" in sql:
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


def _session(user_id: str = "user") -> SessionManager:
    session = SessionManager()
    session.start(User(id=user_id, full_name="User", email="user@example.test"))
    return session


def test_database_service_crud_and_validation():
    db = FakeDatabase()
    repo = DatabaseRepository(db)
    service = DatabaseService(repo, PropertyRepository(db), _session())

    created = service.create_database("ws-1", "  Sprint   Tasks  ", "spr")
    db_insert = next(params for s, params in db.statements if "INSERT INTO `databases`" in s)
    assert db_insert[2] == "Sprint Tasks"
    assert db_insert[5] == "SPR"
    assert created.id == db_insert[0]
    prop_inserts = [s for s, _ in db.statements if "INSERT INTO property_definitions" in s]
    assert len(prop_inserts) == 5

    renamed = service.rename_database(created.id, "Sprint Backlog")
    assert renamed.id == created.id
    service.delete_database(created.id)
    restored = service.restore_database(created.id)
    assert restored.id == created.id
    assert service.list_databases("ws-1") == []

    with pytest.raises(ValidationError):
        service.list_databases("")
    with pytest.raises(ValidationError):
        service.create_database("ws-1", "   ")
    with pytest.raises(ValidationError):
        service.create_database("ws-1", "Tasks", "bad prefix!")
    with pytest.raises(ValidationError):
        service.rename_database(created.id, "")


def test_database_repository_update_and_not_found():
    db = FakeDatabase()
    repo = DatabaseRepository(db)
    with pytest.raises(ValidationError):
        repo.update("db", unknown="x")
    db.fetch_one = lambda sql, params=None: None
    db.execute = lambda sql, params=None: 0
    with pytest.raises(NotFoundError):
        repo.update("missing", name="New")
    with pytest.raises(NotFoundError):
        repo.set_deleted("missing", True)


def test_page_service_create_update_move_delete_and_list():
    hooks = HookBus()
    events: list[tuple[str, dict]] = []
    hooks.subscribe(Hooks.PAGE_ADDED, lambda **kw: events.append(("added", kw)))
    hooks.subscribe(Hooks.PAGE_DELETED, lambda **kw: events.append(("deleted", kw)))

    class FakePages:
        def __init__(self) -> None:
            self.pages = {
                "p1": Page("p1", "ws", "user", database_id="db", title="One", sort_order=1000.0),
                "p2": Page("p2", "ws", "user", database_id="db", title="Two", sort_order=1000.000005),
                "p3": Page("p3", "ws", "user", database_id="db", title="Three", sort_order=2000.0),
            }
            self.moved: list[tuple[str, float]] = []

        def database_context(self, database_id):
            return {"id": database_id, "workspace_id": "ws"}

        def get(self, page_id):
            return self.pages.get(page_id)

        def get_with_values(self, page_id):
            return self.pages[page_id]

        def list_by_database(self, database_id):
            return list(self.pages.values())

        def list_children(self, parent_page_id):
            return [p for p in self.pages.values() if p.parent_page_id == parent_page_id]

        def insert(self, page, values):
            self.pages[page.id] = page
            return page

        def update(self, page_id, **changes):
            self.pages[page_id].title = changes["title"]
            return self.pages[page_id]

        def siblings(self, page_id):
            return sorted(self.pages.values(), key=lambda p: p.sort_order)

        def move(self, page_id, sort_order):
            self.pages[page_id].sort_order = sort_order
            self.moved.append((page_id, sort_order))

        def set_deleted(self, page_id, deleted):
            if deleted:
                self.pages.pop(page_id, None)

    pages_repo = FakePages()
    service = PageService(pages_repo, hooks, _session())

    created = service.create_page("db", "Child", parent_page_id="p1", template_id="tpl-1")
    assert created.parent_page_id == "p1"
    assert events[0][0] == "added" and events[0][1]["template_id"] == "tpl-1"
    assert len(service.list_sub_items("p1")) == 1
    assert len(service.list_pages("db")) == 4
    assert service.get_page("p1").id == "p1"
    assert service.update_title("p1", "Updated").title == "Updated"

    # Rebalances when gap < 0.00001
    service.move_page("p3", "p2")
    assert len(pages_repo.moved) >= 3
    # Move to end
    service.move_page("p1", None)
    assert pages_repo.moved[-1][0] == "p1"

    service.delete_page("p1")
    assert events[-1][0] == "deleted"

    with pytest.raises(ValidationError):
        service.create_page("db", "x" * 501)
    with pytest.raises(NotFoundError):
        service.create_page("db", "Bad", parent_page_id="missing")
    with pytest.raises(ValidationError):
        service.move_page("p2", "missing")
    with pytest.raises(NotFoundError):
        service.delete_page("missing")


def test_block_service_and_repository_crud_and_reorder():
    class FakeBlocks:
        def __init__(self) -> None:
            self.rows = {
                "b1": PageBlock("b1", "page", "paragraph", {"text": "1"}, position=1000.0),
                "b2": PageBlock("b2", "page", "paragraph", {"text": "2"}, position=2000.0),
            }

        def require_active_page(self, page_id):
            return Page(page_id, "ws", "user", database_id="db")

        def list_by_page(self, page_id):
            return list(self.rows.values())

        def list_siblings(self, page_id, parent_block_id):
            return sorted(
                [b for b in self.rows.values() if b.parent_block_id == parent_block_id],
                key=lambda b: b.position,
            )

        def insert(self, block):
            self.rows[block.id] = block
            return block

        def update(self, block_id, **changes):
            for k, v in changes.items():
                setattr(self.rows[block_id], k, v)
            return self.rows[block_id]

        def delete(self, block_id):
            self.rows.pop(block_id)

        def move_after(self, block_id, after_block_id):
            self.rows[block_id].position = 1500.0
            return self.rows[block_id]

    service = BlockService(FakeBlocks())
    added = service.add_block("page", "to_do", {"text": "Check"}, after_block_id="b1")
    assert added.position == 1500.0
    assert len(service.list_blocks("page")) == 3
    assert service.update_block(added.id, {"text": "Done"}).content == {"text": "Done"}
    assert service.move_block("b1", "b2").position == 1500.0
    service.delete_block(added.id)

    with pytest.raises(ValidationError):
        service.add_block("page", "bad_type", {})
    with pytest.raises(ValidationError):
        service.add_block("page", "paragraph", "not-dict")  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        service.add_block("page", "paragraph", {}, after_block_id="missing")
    with pytest.raises(ValidationError):
        service.update_block("b1", "not-dict")  # type: ignore[arg-type]


def test_block_and_page_repository_methods():
    class RepoCursor(FakeCursor):
        def execute(self, sql: str, params=None) -> None:
            super().execute(sql, params)
            if "SELECT page_id FROM page_blocks WHERE id" in sql:
                row = next((r for r in self.db.rows if r["id"] == params[0]), None)
                self._rows = [{"page_id": row["page_id"]}] if row else []

    class RepoDB(FakeDatabase):
        def __init__(self) -> None:
            super().__init__()
            self.rows = [
                {
                    "id": "b1",
                    "page_id": "p1",
                    "parent_block_id": None,
                    "block_type": "paragraph",
                    "content": {"text": "1"},
                    "position": 1000.0,
                },
                {
                    "id": "b2",
                    "page_id": "p1",
                    "parent_block_id": None,
                    "block_type": "paragraph",
                    "content": {"text": "2"},
                    "position": 1000.000005,
                },
            ]

        @contextmanager
        def transaction(self):
            yield RepoCursor(self)

        def fetch_one(self, sql: str, params=None):
            if "FROM page_blocks WHERE id" in sql:
                return next((r for r in self.rows if r["id"] == params[0]), None)
            if "FROM `databases` WHERE id" in sql:
                return {"id": params[0], "workspace_id": "ws"}
            if "FROM pages WHERE id" in sql:
                return {
                    "id": params[0],
                    "workspace_id": "ws",
                    "database_id": "db",
                    "created_by": "u",
                    "title": "T",
                }
            return super().fetch_one(sql, params)

        def fetch_all(self, sql: str, params=None):
            if "FROM page_blocks" in sql:
                return list(self.rows)
            return []

    db = RepoDB()
    block_repo = BlockRepository(db)
    assert len(block_repo.list_by_page("p1")) == 2
    rebalanced = block_repo.move_after("b1", "b2")
    assert rebalanced.id == "b1"
    block_repo.delete("b1")
    with pytest.raises(ValidationError):
        block_repo.insert(PageBlock("b3", "p1", "invalid", {}))

    page_repo = PageRepository(db)
    assert page_repo.get("p1") is not None
    assert page_repo.database_context("db")["id"] == "db"
    assert page_repo.get_with_values("p1").page.id == "p1"
    page_repo.set_deleted("p1", True)
    page_repo.move("p1", 500.0)
