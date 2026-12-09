from __future__ import annotations

import pytest

from task_workspace.exceptions import FilterError, NotFoundError, ValidationError
from task_workspace.models import (
    AggregateFn,
    DatabaseDef,
    DatabaseView,
    FilterCondition,
    FilterGroup,
    GroupConfig,
    Page,
    PageWithValues,
    PropertyDefinition,
    SortRule,
    User,
    ViewQuery,
)
from task_workspace.repositories.page_repository import PageRepository
from task_workspace.services.filter_engine import CompiledFilter, FilterEngine
from task_workspace.services.query_engine import QueryEngine
from task_workspace.services.session import SessionManager


def definition(pid: str, kind: str, config=None) -> PropertyDefinition:
    return PropertyDefinition(pid, "db", pid, pid, kind, config=config or {})


def engine():
    return QueryEngine(None, None, None, FilterEngine(), None)


def page(page_id: str, number, label=None) -> PageWithValues:
    return PageWithValues(
        Page(id=page_id, workspace_id="ws", database_id="db", created_by="u", title=page_id),
        {
            "hours": {"number": number} if number is not None else None,
            "assignee": {"user_id": label, "user_ids": [label]} if label else None,
        },
    )


def test_footer_aggregates_skip_empty_numbers_and_avoid_division_by_zero():
    service = engine()
    pages = [page("1", 2, "u1"), page("2", 4, "u1"), page("3", None, "u2")]
    definitions = {
        "hours": definition("hours", "number"),
        "due": definition("due", "date"),
        "title": definition("title", "title"),
    }
    pages[0].values["due"] = {"start": "2026-12-01", "end": "2026-12-05"}
    pages[1].values["due"] = {"start": "2026-12-03", "end": "2026-12-10"}
    pages[0].values["title"] = {"text": "A"}

    result = service._aggregate(
        pages,
        {
            "hours": AggregateFn.SUM,
            "due": AggregateFn.DATE_RANGE,
            "title": AggregateFn.COUNT_VALUES,
        },
        definitions,
    )
    assert result == {
        "hours": 6,
        "due": {"earliest": "2026-12-01", "latest": "2026-12-10"},
        "title": 1,
    }
    assert service._aggregate(pages, {"hours": AggregateFn.MIN}, definitions) == {"hours": 2}
    assert service._aggregate(pages, {"hours": AggregateFn.MAX}, definitions) == {"hours": 4}
    assert service._aggregate(pages, {"hours": AggregateFn.COUNT_ALL}, definitions) == {"hours": 3}
    assert service._aggregate(pages, {"hours": AggregateFn.PERCENT_NOT_EMPTY}, definitions) == {
        "hours": pytest.approx(200 / 3)
    }
    assert service._aggregate([], {"hours": AggregateFn.AVERAGE}, definitions) == {"hours": None}
    assert service._aggregate([], {"hours": AggregateFn.PERCENT_EMPTY}, definitions) == {"hours": 0}

    with pytest.raises(ValidationError):
        service._aggregate(pages, {"title": AggregateFn.SUM}, definitions)
    with pytest.raises(ValidationError):
        service._aggregate(pages, {"title": AggregateFn.MIN}, definitions)
    with pytest.raises(ValidationError):
        service._aggregate(pages, {"hours": AggregateFn.DATE_RANGE}, definitions)
    with pytest.raises(ValidationError):
        service._aggregate(pages, {"missing": AggregateFn.COUNT_ALL}, definitions)


def test_defaults_for_new_page_infers_and_equalities_but_ignores_conflicting_or_conditions():
    session = SessionManager()
    session.start(User("u-me", "Thao", "thao@example.test"))
    service = QueryEngine(None, None, None, FilterEngine(), session)
    priority = definition("priority", "select", {"options": [{"id": "high", "label": "High"}]})
    status = definition("status", "status", {"groups": {"todo": [{"id": "s1", "label": "Todo"}]}})
    hours = definition("hours", "number")
    done = definition("done", "checkbox")
    note = definition("note", "text")
    due = definition("due", "date")
    assignee = definition("assignee", "person")
    tags = definition("tags", "multi_select")
    definitions = {
        "priority": priority,
        "status": status,
        "hours": hours,
        "done": done,
        "note": note,
        "due": due,
        "assignee": assignee,
        "tags": tags,
    }
    and_tree = FilterGroup(conditions=(
        FilterCondition("priority", "equals", "High"),
        FilterCondition("status", "is", "s1"),
        FilterCondition("hours", "equals", 8),
        FilterCondition("done", "is", False),
        FilterCondition("note", "equals", "Sprint"),
        FilterCondition("due", "equals", "$TODAY"),
        FilterCondition("assignee", "equals", "$ME"),
        FilterCondition("tags", "equals", ["t1"]),
    ))
    defaults = service.defaults_for_new_page(and_tree, definitions)
    assert defaults["priority"] == {"option_id": "high", "label": "High"}
    assert defaults["status"] == {"option_id": "s1", "label": "Todo", "group": "todo"}
    assert defaults["hours"] == {"number": 8}
    assert defaults["done"] == {"checked": False}
    assert defaults["note"] == {"text": "Sprint"}
    assert "start" in defaults["due"]
    assert defaults["assignee"] == {"user_ids": ["u-me"]}
    assert defaults["tags"] == {"option_ids": ["t1"]}

    or_tree = FilterGroup(operator="OR", conditions=(
        FilterCondition("priority", "equals", "High"),
        FilterCondition("priority", "equals", "Low"),
    ))
    assert service.defaults_for_new_page(or_tree, definitions) == {}

    conflict_and = FilterGroup(conditions=(
        FilterCondition("priority", "equals", "High"),
        FilterCondition("priority", "equals", "Low"),
        FilterCondition("due", "equals", "$NEXT_7_DAYS"),
    ))
    assert service.defaults_for_new_page(conflict_and, definitions) == {}


def test_run_groups_by_status_and_calculates_group_and_total_footer_values():
    status = definition("status", "status", {"groups": {
        "todo": [{"id": "todo", "label": "To do"}],
        "in_progress": [{"id": "doing", "label": "Doing"}],
        "complete": [{"id": "done", "label": "Done"}],
    }})
    hours = definition("hours", "number")
    pages = [
        PageWithValues(
            Page("a", "ws", "u", database_id="db", title="A"),
            {"status": {"option_id": "doing", "label": "Doing", "group": "in_progress"}, "hours": {"number": 3}},
        ),
        PageWithValues(
            Page("b", "ws", "u", database_id="db", title="B"),
            {"status": {"option_id": "doing", "label": "Doing", "group": "in_progress"}, "hours": {"number": 5}},
        ),
        PageWithValues(Page("c", "ws", "u", database_id="db", title="C"), {}),
    ]

    class Properties:
        def list_definitions(self, database_id):
            return [status, hours]

    class Pages:
        def query(self, query, compiled):
            return pages

    service = QueryEngine(Pages(), Properties(), None, FilterEngine(), SessionManager())
    result = service.run(ViewQuery("db", group=GroupConfig("status"), aggregates={"hours": AggregateFn.SUM}))

    by_key = {group.key: group for group in result.groups}
    assert by_key["doing"].label == "Doing" and len(by_key["doing"].pages) == 2
    assert by_key["doing"].aggregates == {"hours": 8.0}
    assert by_key["todo"].pages == []
    assert by_key[None].label == "Không có giá trị"
    assert result.total_aggregates == {"hours": 8.0}

    with pytest.raises(FilterError):
        service.run(ViewQuery("db", group=GroupConfig("missing")))


def test_run_view_returns_the_viewprops_shape_expected_by_the_ui():
    hours = definition("hours", "number")
    view = DatabaseView("v", "db", "Table", "u", view_config={})
    item = PageWithValues(
        Page("a", "ws", "u", database_id="db", title="Task A", task_code="TASK-1"),
        {"hours": {"number": 2}},
    )

    class Properties:
        def list_definitions(self, database_id):
            return [hours]

    class Pages:
        def query(self, query, compiled):
            return [item]

    class Views:
        def get(self, view_id):
            return view if view_id == "v" else None

        def list_by_database(self, database_id):
            return [view]

    class Databases:
        def get(self, database_id, include_deleted=False):
            return DatabaseDef("db", "ws", "Tasks", "u")

    qe = QueryEngine(Pages(), Properties(), Views(), FilterEngine(), SessionManager(), Databases())
    result = qe.run_view("v")

    expected_keys = {
        "database", "properties", "view", "views", "groups", "pages", "dependencies", "totals", "current_user_id",
    }
    assert set(result) == expected_keys
    assert result["pages"][0]["values"] == {"hours": {"number": 2}}
    assert result["groups"] == []
    assert result["views"] == [{
        "id": "v", "name": "Table", "layout_type": "table", "view_config": {},
    }]

    with pytest.raises(NotFoundError):
        qe.run_view("missing")


def test_page_repository_query_avoids_datetime_empty_string_and_uses_batch_values():
    class QueryDB:
        def __init__(self) -> None:
            self.queries: list[tuple[str, object]] = []

        def fetch_all(self, sql: str, params=None):
            self.queries.append((sql, params))
            if "FROM property_definitions" in sql:
                return [
                    {"id": "due", "type": "date"},
                    {"id": "status", "type": "status"},
                ]
            if "FROM pages p" in sql:
                return [
                    {"id": f"p{i}", "workspace_id": "ws", "database_id": "db", "created_by": "u", "title": f"T{i}"}
                    for i in range(500)
                ]
            if "FROM property_values WHERE page_id IN" in sql:
                return [{"page_id": "p0", "property_id": "due", "value_json": {"start": "2026-12-09"}}]
            return []

    db = QueryDB()
    repo = PageRepository(db)
    vq = ViewQuery("db", sorts=(SortRule("due", "asc"), SortRule("status", "desc")))
    items = repo.query(vq, CompiledFilter("1=1", ()))

    assert len(items) == 500
    assert items[0].values["due"] == {"start": "2026-12-09"}
    # Only 3 queries total (definitions + pages + 1 batch property_values), never 500+ N+1 queries.
    assert len(db.queries) == 3
    page_sql = db.queries[1][0]
    assert "pv_sort_0.val_date_start = ''" not in page_sql
    assert "(pv_sort_0.val_date_start IS NULL) ASC" in page_sql
