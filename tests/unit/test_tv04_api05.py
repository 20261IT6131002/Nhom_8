from __future__ import annotations

from task_workspace.models import AggregateFn, DatabaseDef, DatabaseView, FilterCondition, FilterGroup, GroupConfig, Page, PageWithValues, PropertyDefinition, ViewQuery
from task_workspace.services.filter_engine import FilterEngine
from task_workspace.services.query_engine import QueryEngine
from task_workspace.services.session import SessionManager


def definition(pid: str, kind: str, config=None) -> PropertyDefinition:
    return PropertyDefinition(pid, "db", pid, pid, kind, config=config or {})


def engine():
    return QueryEngine(None, None, None, FilterEngine(), None)


def page(page_id: str, number, label=None) -> PageWithValues:
    return PageWithValues(
        Page(id=page_id, workspace_id="ws", database_id="db", created_by="u", title=page_id),
        {"hours": {"number": number} if number is not None else None,
         "assignee": {"user_id": label, "user_ids": [label]} if label else None},
    )


def test_footer_aggregates_skip_empty_numbers_and_avoid_division_by_zero():
    service = engine()
    pages = [page("1", 2, "u1"), page("2", 4, "u1"), page("3", None, "u2")]
    definitions = {"hours": definition("hours", "number")}
    result = service._aggregate(pages, {
        "hours": AggregateFn.SUM,
    }, definitions)
    assert result == {"hours": 6}
    assert service._aggregate([], {"hours": AggregateFn.AVERAGE}, definitions) == {"hours": None}
    assert service._aggregate([], {"hours": AggregateFn.PERCENT_EMPTY}, definitions) == {"hours": 0}


def test_defaults_for_new_page_infers_and_equalities_but_ignores_conflicting_or_conditions():
    service = engine()
    priority = definition("priority", "select", {"options": [{"id": "high", "label": "High"}]})
    definitions = {"priority": priority}
    and_tree = FilterGroup(conditions=(FilterCondition("priority", "equals", "High"),))
    assert service.defaults_for_new_page(and_tree, definitions) == {"priority": {"option_id": "high", "label": "High"}}
    or_tree = FilterGroup(operator="OR", conditions=(
        FilterCondition("priority", "equals", "High"),
        FilterCondition("priority", "equals", "Low"),
    ))
    assert service.defaults_for_new_page(or_tree, definitions) == {}


def test_run_groups_by_status_and_calculates_group_and_total_footer_values():
    status = definition("status", "status", {"groups": {
        "todo": [{"id": "todo", "label": "To do"}],
        "in_progress": [{"id": "doing", "label": "Doing"}],
        "complete": [{"id": "done", "label": "Done"}],
    }})
    hours = definition("hours", "number")
    pages = [
        PageWithValues(Page("a", "ws", "u", database_id="db", title="A"), {"status": {"option_id": "doing", "label": "Doing", "group": "in_progress"}, "hours": {"number": 3}}),
        PageWithValues(Page("b", "ws", "u", database_id="db", title="B"), {"status": {"option_id": "doing", "label": "Doing", "group": "in_progress"}, "hours": {"number": 5}}),
    ]

    class Properties:
        def list_definitions(self, database_id): return [status, hours]
    class Pages:
        def query(self, query, compiled): return pages

    service = QueryEngine(Pages(), Properties(), None, FilterEngine(), SessionManager())
    result = service.run(ViewQuery("db", group=GroupConfig("status"), aggregates={"hours": AggregateFn.SUM}))

    by_key = {group.key: group for group in result.groups}
    assert by_key["doing"].label == "Doing" and len(by_key["doing"].pages) == 2
    assert by_key["doing"].aggregates == {"hours": 8.0}
    assert by_key["todo"].pages == []
    assert result.total_aggregates == {"hours": 8.0}


def test_run_view_returns_the_viewprops_shape_expected_by_the_ui():
    hours = definition("hours", "number")
    view = DatabaseView("v", "db", "Table", "u", view_config={})
    item = PageWithValues(Page("a", "ws", "u", database_id="db", title="Task A", task_code="TASK-1"), {"hours": {"number": 2}})

    class Properties:
        def list_definitions(self, database_id): return [hours]
    class Pages:
        def query(self, query, compiled): return [item]
    class Views:
        def get(self, view_id): return view
        def list_by_database(self, database_id): return [view]
    class Databases:
        def get(self, database_id, include_deleted=False): return DatabaseDef("db", "ws", "Tasks", "u")

    result = QueryEngine(Pages(), Properties(), Views(), FilterEngine(), SessionManager(), Databases()).run_view("v")

    assert set(result) == {"database", "properties", "view", "views", "groups", "pages", "dependencies", "totals", "current_user_id"}
    assert result["pages"][0]["values"] == {"hours": {"number": 2}}
    assert result["groups"] == []
