from __future__ import annotations

import time

import pytest

from task_workspace.models import (
    AggregateFn,
    BoolOp,
    FilterCondition,
    FilterGroup,
    GroupConfig,
    LayoutType,
    PropertyType,
    SortRule,
    User,
    ViewQuery,
)
from task_workspace.repositories import DatabaseRepository, PageRepository, PropertyRepository, ViewRepository
from task_workspace.services.database_service import DatabaseService, PageService
from task_workspace.services.filter_engine import FilterEngine
from task_workspace.services.hooks import HookBus
from task_workspace.services.query_engine import QueryEngine
from task_workspace.services.schema_service import SchemaService
from task_workspace.services.session import SessionManager
from task_workspace.services.view_service import ViewService
from task_workspace.utils.ids import new_id

SEED_USER_ID = "00000001-0000-4000-8000-000000000001"
SEED_WORKSPACE_ID = "00000002-0000-4000-8000-000000000001"
SEED_LINKED_ME_VIEW_ID = "60000000-0000-4000-8000-000000000009"
SEED_TASKS_DB_ID = "10000000-0000-4000-8000-000000000002"
SEED_DASHBOARD_ID = "30000000-0000-4000-8000-000000000901"


@pytest.mark.integration
def test_seeded_linked_view_me_filter_and_query_engine_against_mysql(mysql_db):
    session = SessionManager()
    session.start(User(id=SEED_USER_ID, full_name="Nguyễn Minh Khôi", email="khoi@taskflow.vn"))
    pages = PageRepository(mysql_db)
    props = PropertyRepository(mysql_db)
    views = ViewRepository(mysql_db)
    dbs = DatabaseRepository(mysql_db)
    qe = QueryEngine(pages, props, views, FilterEngine(), session, dbs)

    view_props = qe.run_view(SEED_LINKED_ME_VIEW_ID)

    assert view_props["database"]["id"] == SEED_TASKS_DB_ID
    assert view_props["current_user_id"] == SEED_USER_ID
    assert isinstance(view_props["pages"], list)


@pytest.mark.integration
def test_schema_views_filters_and_500_record_query_against_mysql(mysql_db):
    user_id = new_id()
    workspace_id = new_id()
    session = SessionManager()
    session.start(User(id=user_id, full_name="TV04 E2E", email=f"{user_id}@example.test"))

    db_repo = DatabaseRepository(mysql_db)
    prop_repo = PropertyRepository(mysql_db)
    page_repo = PageRepository(mysql_db)
    view_repo = ViewRepository(mysql_db)

    db_svc = DatabaseService(db_repo, prop_repo, session)
    page_svc = PageService(page_repo, HookBus(), session)
    schema_svc = SchemaService(prop_repo, session)
    view_svc = ViewService(view_repo, db_repo, prop_repo, session, page_repo)
    qe = QueryEngine(page_repo, prop_repo, view_repo, FilterEngine(), session, db_repo)

    database_id: str | None = None
    dashboard_id: str | None = None
    try:
        with mysql_db.transaction() as cursor:
            cursor.execute(
                "INSERT INTO users (id, full_name, email, role) VALUES (%s, %s, %s, %s)",
                (user_id, "TV04 E2E", f"{user_id}@example.test", "member"),
            )
            cursor.execute(
                "INSERT INTO workspaces (id, name, slug, owner_id) VALUES (%s, %s, %s, %s)",
                (workspace_id, "TV04 E2E", f"tv04-e2e-{workspace_id}", user_id),
            )
        dashboard_id = new_id()
        with mysql_db.transaction() as cursor:
            cursor.execute(
                "INSERT INTO pages (id, workspace_id, database_id, page_kind, title, created_by) "
                "VALUES (%s, %s, NULL, 'dashboard', 'Dashboard', %s)",
                (dashboard_id, workspace_id, user_id),
            )

        database = db_svc.create_database(workspace_id, "Benchmark DB", "BMK")
        database_id = database.id
        defs = {p.slug: p for p in schema_svc.list_properties(database_id)}

        # Add properties & convert Select -> Status
        hours = schema_svc.add_property(database_id, "Hours", PropertyType.NUMBER)
        notes = schema_svc.add_property(database_id, "Notes", PropertyType.TEXT)
        stage = schema_svc.add_property(
            database_id,
            "Stage",
            PropertyType.SELECT,
            {"options": [{"id": "s1", "label": "Doing"}, {"id": "s2", "label": "Custom"}]},
        )

        # Create timeline view (already has due_date) + linked view
        v_table = view_svc.create_view(database_id, "Main Table", LayoutType.TABLE)
        linked = view_svc.create_linked_view(dashboard_id, database_id, "My Linked", LayoutType.LIST)
        view_svc.update_view_config(
            linked.id,
            filter_config={
                "operator": "AND",
                "conditions": [
                    {"property_id": defs["assignee"].id, "op": "equals", "value": "$ME"},
                    {"property_id": notes.id, "op": "is_empty"},
                    {"property_id": defs["due_date"].id, "op": "is_not_empty"},
                ],
            },
        )
        assert view_svc.resolve_linked_source(linked.id)[1] is True

        # Insert 500 pages in one batch for benchmark & filter/sort verification
        page_ids = [new_id() for _ in range(500)]
        with mysql_db.transaction() as cursor:
            for idx, pid in enumerate(page_ids):
                cursor.execute(
                    "INSERT INTO pages (id, workspace_id, database_id, page_kind, title, created_by) "
                    "VALUES (%s, %s, %s, 'record', %s, %s)",
                    (pid, workspace_id, database_id, f"Bench {idx}", user_id),
                )
            for idx, pid in enumerate(page_ids):
                if idx % 2 == 0:
                    page_repo._write_value(cursor, pid, hours.id, "number", {"number": idx % 10 + 1})
                    page_repo._write_value(
                        cursor, pid, defs["due_date"].id, "date", {"start": "2026-12-09", "end": None}
                    )
                    page_repo._write_value(
                        cursor, pid, defs["assignee"].id, "person", {"user_id": user_id, "user_ids": [user_id]}
                    )
                page_repo._write_value(
                    cursor,
                    pid,
                    stage.id,
                    "select",
                    {"option_id": "s1" if idx % 2 == 0 else "s2", "label": "Doing" if idx % 2 == 0 else "Custom"},
                )

        # Convert Select -> Status on 500 rows
        converted = schema_svc.change_type(stage.id, PropertyType.STATUS)
        assert converted.type == "status"

        # Add a page via PageService and verify hooks/values
        extra = page_svc.create_page(database_id, "Extra task", {hours.id: {"number": 5}})
        assert extra.task_code == "BMK-501"

        # Query 500+ records with multi-sort (including date!), filter, group, aggregate
        t0 = time.perf_counter()
        result = qe.run(
            ViewQuery(
                database_id=database_id,
                filter=FilterGroup(
                    BoolOp.AND,
                    (
                        FilterCondition(notes.id, "is_empty"),
                        FilterCondition(defs["due_date"].id, "is_not_empty"),
                    ),
                ),
                sorts=(SortRule(defs["due_date"].id, "asc"), SortRule(defs["status"].id, "asc")),
                group=GroupConfig(defs["status"].id, hide_empty_groups=True),
                aggregates={hours.id: AggregateFn.SUM},
                current_user_id=user_id,
            )
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000
        assert sum(len(g.pages) for g in result.groups) == 250
        assert result.total_aggregates[hours.id] == pytest.approx(sum((i % 10 + 1) for i in range(0, 500, 2)))
        assert elapsed_ms < 5000

        # Linked view $ME run_view
        linked_props = qe.run_view(linked.id)
        assert len(linked_props["pages"]) == 250
        assert v_table.id
    finally:
        with mysql_db.transaction() as cursor:
            if database_id:
                cursor.execute("DELETE FROM `databases` WHERE id = %s", (database_id,))
            if dashboard_id:
                cursor.execute("DELETE FROM pages WHERE id = %s", (dashboard_id,))
            cursor.execute("DELETE FROM workspaces WHERE id = %s", (workspace_id,))
            cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))
