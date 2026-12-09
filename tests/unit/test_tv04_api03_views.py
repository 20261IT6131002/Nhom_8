from __future__ import annotations

from contextlib import contextmanager

import pytest

from task_workspace.exceptions import FilterError, NotFoundError, ValidationError
from task_workspace.models import DatabaseDef, DatabaseView, LayoutType, Page, PropertyDefinition, User
from task_workspace.repositories.view_repository import ViewRepository
from task_workspace.services.session import SessionManager
from task_workspace.services.view_service import ViewService


class Views:
    def __init__(self) -> None:
        self.rows: dict[str, DatabaseView] = {}
        self.created_property: PropertyDefinition | None = None
        self.reordered: list[str] | None = None

    def insert(self, view: DatabaseView) -> DatabaseView:
        self.rows[view.id] = view
        return view

    def insert_with_date_property(self, view: DatabaseView, prop: PropertyDefinition) -> DatabaseView:
        self.rows[view.id] = view
        self.created_property = prop
        return view

    def set_date_property(
        self, view_id: str, prop: PropertyDefinition, view_config: dict
    ) -> DatabaseView:
        self.created_property = prop
        self.rows[view_id].view_config = view_config
        return self.rows[view_id]

    def get(self, view_id: str) -> DatabaseView | None:
        return self.rows.get(view_id)

    def update(self, view_id: str, **changes) -> DatabaseView:
        for key, value in changes.items():
            setattr(self.rows[view_id], key, value)
        return self.rows[view_id]

    def delete(self, view_id: str) -> None:
        self.rows.pop(view_id)

    def reorder(self, ids: list[str]) -> None:
        self.reordered = ids

    def list_by_database(self, database_id: str) -> list[DatabaseView]:
        return [
            row for row in self.rows.values()
            if row.database_id == database_id and not row.host_page_id
        ]


class Databases:
    def __init__(self) -> None:
        self.rows = {"db": DatabaseDef("db", "ws", "Tasks", "u")}

    def get(self, database_id: str, include_deleted: bool = False) -> DatabaseDef | None:
        db = self.rows.get(database_id)
        if db and db.is_deleted and not include_deleted:
            return None
        return db


class Properties:
    def __init__(self) -> None:
        self.rows: list[PropertyDefinition] = []

    def list_definitions(self, database_id: str) -> list[PropertyDefinition]:
        return self.rows


class Pages:
    def get(self, page_id: str) -> Page | None:
        if page_id == "dash":
            return Page("dash", "ws", "u", page_kind="dashboard")
        if page_id == "rec":
            return Page("rec", "ws", "u", database_id="db", page_kind="record")
        return None


def service():
    session = SessionManager()
    session.start(User("u", "Thao", "thao@example.test"))
    repos = Views()
    props = Properties()
    dbs = Databases()
    return ViewService(repos, dbs, props, session, Pages()), repos, props, dbs


def test_timeline_without_date_creates_axis_property_and_view_together():
    api, repo, _, _ = service()
    view = api.create_view("db", "Timeline", LayoutType.TIMELINE)
    assert repo.created_property is not None
    assert view.view_config["date_property_id"] == repo.created_property.id
    assert repo.created_property.type == "date"
    assert repo.created_property.config["allow_end_date"] is True


def test_empty_date_property_pick_creates_date_column_and_sets_view_config():
    api, repo, _, _ = service()
    timeline = DatabaseView("v-timeline", "db", "Timeline", "u", layout_type="timeline")
    repo.rows[timeline.id] = timeline

    updated = api.set_date_property(timeline.id, "")

    assert repo.created_property is not None
    assert repo.created_property.type == "date"
    assert updated.view_config["date_property_id"] == repo.created_property.id


def test_linked_view_points_at_source_database_and_rejects_nonexistent_filter_properties():
    api, repo, _, dbs = service()
    linked = api.create_linked_view("dash", "db", "Tasks on dashboard", LayoutType.TABLE)
    assert linked.database_id == "db" and linked.host_page_id == "dash" and linked.is_linked_view
    assert api.resolve_linked_source(linked.id)[1] is True

    dbs.rows["db"].is_deleted = True
    assert api.resolve_linked_source(linked.id)[1] is False

    repo.rows["bad"] = DatabaseView("bad", "db", "Bad", "u")
    with pytest.raises(FilterError):
        api.update_view_config(
            "bad",
            filter_config={
                "operator": "AND",
                "conditions": [{"property_id": "missing", "op": "equals", "value": "x"}],
            },
        )


def test_view_service_list_update_reorder_delete_and_validation():
    api, repo, props, _ = service()
    props.rows = [
        PropertyDefinition("p-status", "db", "Status", "status", "status"),
        PropertyDefinition("p-hours", "db", "Hours", "hours", "number"),
        PropertyDefinition("p-due", "db", "Due", "due", "date"),
    ]
    v1 = api.create_view("db", "Table", LayoutType.TABLE)
    v2 = api.create_view("db", "Board", LayoutType.BOARD)
    assert len(api.list_views("db")) == 2

    updated = api.update_view_config(
        v1.id,
        name="All Tasks",
        layout_type=LayoutType.LIST,
        sort_config=[{"property_id": "p-due", "direction": "asc"}],
        group_config={"property_id": "p-status", "hide_empty_groups": True},
        aggregate_config={"p-hours": "sum"},
        view_config={
            "date_property_id": "p-due",
            "board_group_by_property_id": "p-status",
            "card_properties": ["p-status"],
            "visible_properties": ["p-hours"],
            "properties_visibility": [{"property_id": "p-status", "visible": True}],
        },
        filter_config=None,
    )
    assert updated.name == "All Tasks"
    assert updated.layout_type == "list"
    assert updated.filter_config == {"operator": "AND", "conditions": []}

    api.reorder_views("db", [v2.id, v1.id])
    assert repo.reordered == [v2.id, v1.id]

    api.delete_view(v2.id)
    assert len(api.list_views("db")) == 1

    for bad_call in (
        lambda: api.list_views("missing"),
        lambda: api.create_view("missing", "X", LayoutType.TABLE),
        lambda: api.create_view("db", "   ", LayoutType.TABLE),
        lambda: api.create_view("db", "X", "invalid"),  # type: ignore[arg-type]
        lambda: api.update_view_config("missing", name="X"),
        lambda: api.update_view_config(v1.id, unknown_field=1),
        lambda: api.update_view_config(v1.id, sort_config=[{"property_id": "missing"}]),
        lambda: api.update_view_config(v1.id, sort_config=[{"property_id": "p-due", "direction": "up"}]),
        lambda: api.update_view_config(v1.id, group_config={"property_id": "missing"}),
        lambda: api.update_view_config(v1.id, aggregate_config={"p-hours": "median"}),
        lambda: api.update_view_config(v1.id, view_config={"date_property_id": "missing"}),
        lambda: api.reorder_views("db", [v1.id, "extra"]),
        lambda: api.delete_view("missing"),
        lambda: api.create_linked_view("rec", "db", "Invalid Host", LayoutType.TABLE),
        lambda: api.resolve_linked_source(v1.id),
    ):
        with pytest.raises((ValidationError, NotFoundError)):
            bad_call()


def test_view_repository_sql_operations():
    class ViewCursor:
        def __init__(self, db) -> None:
            self.db = db
            self.rowcount = 1
            self._rows: list[dict] = []

        def execute(self, sql: str, params=None) -> None:
            self.db.statements.append((sql, params))
            if "COALESCE(MAX(position), -1) + 1" in sql:
                self._rows = [{"next_pos": 0}]
            elif "SELECT id FROM" in sql:
                self._rows = [{"id": params[0]}]
            else:
                self._rows = []

        def fetchone(self):
            return self._rows[0] if self._rows else None

    class ViewDB:
        def __init__(self) -> None:
            self.statements: list[tuple[str, object]] = []
            self.row = {
                "id": "v1",
                "database_id": "db",
                "host_page_id": None,
                "is_linked_view": 0,
                "name": "Board",
                "layout_type": "board",
                "position": 0,
                "is_default": 0,
                "view_config": {},
                "created_by": "u",
            }

        @contextmanager
        def transaction(self):
            yield ViewCursor(self)

        def fetch_one(self, sql: str, params=None):
            self.statements.append((sql, params))
            return dict(self.row)

        def fetch_all(self, sql: str, params=None):
            self.statements.append((sql, params))
            return [dict(self.row)]

        def execute(self, sql: str, params=None):
            self.statements.append((sql, params))
            return 1

    db = ViewDB()
    repo = ViewRepository(db)
    view = DatabaseView("v1", "db", "Board", "u", layout_type="board")
    assert repo.insert(view).id == "v1"
    prop = PropertyDefinition("d1", "db", "Date", "date", "date")
    assert repo.insert_with_date_property(view, prop).id == "v1"
    assert repo.update("v1", name="Updated").id == "v1"
    assert len(repo.list_by_database("db")) == 1
    assert len(repo.list_by_host_page("dash")) == 1
    repo.reorder(["v1"])
    repo.delete("v1")
    with pytest.raises(ValidationError):
        repo.reorder(["v1", "v1"])
