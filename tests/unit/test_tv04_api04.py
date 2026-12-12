from __future__ import annotations

from datetime import date, datetime

import pytest

from task_workspace.exceptions import FilterError
from task_workspace.models import BoolOp, FilterCondition, FilterGroup, PropertyDefinition
from task_workspace.services.filter_engine import FilterEngine


def prop(property_id: str, kind: str, config=None) -> PropertyDefinition:
    return PropertyDefinition(property_id, "db", property_id, property_id, kind, config=config or {})


def test_filter_engine_compiles_nested_status_priority_and_date_with_bound_values():
    definitions = {
        "status": prop("status", "status"),
        "priority": prop("priority", "select", {"options": [{"id": "pri_high", "label": "High"}]}),
        "due": prop("due", "date"),
    }
    tree = FilterGroup(BoolOp.AND, (
        FilterCondition("status", "group_is_not", "complete"),
        FilterGroup(BoolOp.OR, (
            FilterCondition("priority", "equals", "High"),
            FilterCondition("due", "on_or_before", "$TODAY"),
        )),
    ))

    result = FilterEngine().compile(tree, definitions, None, datetime(2026, 12, 9, 10, 30))

    assert "AND" in result.sql and "OR" in result.sql
    assert result.sql.count("%s") == len(result.params) == 6
    assert "' OR 1=1 --" not in result.sql
    assert "pv.pv." not in result.sql
    assert result.params == (
        "status",
        "complete",
        "priority",
        "pri_high",
        "due",
        datetime(2026, 12, 9, 23, 59, 59, 999999),
    )


def test_filter_engine_me_and_empty_group_and_unknown_property():
    engine = FilterEngine()
    definition = prop("assignee", "person")
    assert engine.compile(FilterGroup(), {}, None).sql == "1=1"
    me = engine.compile(
        FilterGroup(conditions=(FilterCondition("assignee", "equals", "$ME"),)),
        {"assignee": definition},
        "u-1",
    )
    assert me.params == ("assignee", "u-1")
    me_list = engine.compile(
        FilterGroup(conditions=(FilterCondition("assignee", "contains_any", ["$ME", "u-2"]),)),
        {"assignee": definition},
        "u-1",
    )
    assert me_list.params == ("assignee", "u-1", "u-2")
    with pytest.raises(FilterError, match="người dùng hiện tại"):
        engine.compile(
            FilterGroup(conditions=(FilterCondition("assignee", "contains", "$ME"),)),
            {"assignee": definition},
            None,
        )
    with pytest.raises(FilterError, match="Không tìm thấy"):
        engine.compile(FilterGroup(conditions=(FilterCondition("missing", "equals", "x"),)), {}, None)


def test_filter_engine_rejects_invalid_operator_and_keeps_injection_in_params():
    engine = FilterEngine()
    definition = prop("text", "text")
    tree = FilterGroup(conditions=(FilterCondition("text", "contains", "' OR 1=1 --"),))
    compiled = engine.compile(tree, {"text": definition}, None)
    assert "' OR 1=1 --" not in compiled.sql
    assert compiled.params == ("text", "%' OR 1=1 --%")
    with pytest.raises(FilterError, match="không hỗ trợ"):
        engine.compile(
            FilterGroup(conditions=(FilterCondition("text", "greater_than", 1),)),
            {"text": definition},
            None,
        )


@pytest.mark.parametrize(("kind", "op", "value", "expected"), [
    ("text", "equals", "abc", ("p", "abc")),
    ("text", "not_equals", "abc", ("p", "abc")),
    ("text", "starts_with", "ab", ("p", "ab%")),
    ("text", "ends_with", "yz", ("p", "%yz")),
    ("text", "does_not_contain", "zz", ("p", "%zz%")),
    ("url", "contains", "https", ("p", "%https%")),
    ("title", "contains", "Task", ("%Task%",)),
    ("id", "starts_with", "TASK-", ("TASK-%",)),
    ("number", "greater_than", 2, ("p", 2)),
    ("number", "is_at_most", 10, ("p", 10)),
    ("checkbox", "is", True, ("p", True)),
    ("select", "is_not", "o1", ("p", "o1")),
    ("status", "group_is", "todo", ("p", "todo")),
    ("multi_select", "contains", "tag-1", ("p", "tag-1")),
    ("multi_select", "contains_all", ["t1", "t2"], ("p", "t1", "t2")),
    ("multi_select", "does_not_contain", "t1", ("p", "t1")),
    ("person", "equals", "user-1", ("p", "user-1")),
    ("person", "not_equals", "user-1", ("p", "user-1")),
    ("person", "contains", "user-1", ("p", "user-1")),
    ("relation", "contains", "page-1", ("p", "page-1")),
    ("relation", "does_not_contain", "page-1", ("p", "page-1")),
])
def test_filter_engine_emits_bound_values_for_dynamic_property_types(kind, op, value, expected):
    engine = FilterEngine()
    definition = prop("p", kind)
    compiled = engine.compile(FilterGroup(conditions=(FilterCondition("p", op, value),)), {"p": definition}, None)
    assert compiled.sql.count("%s") == len(compiled.params)
    assert compiled.params == expected


@pytest.mark.parametrize(("kind", "op"), [
    ("title", "is_empty"),
    ("title", "is_not_empty"),
    ("text", "is_empty"),
    ("url", "is_not_empty"),
    ("date", "is_empty"),
    ("date", "is_not_empty"),
    ("multi_select", "is_empty"),
    ("person", "is_not_empty"),
    ("relation", "is_empty"),
    ("number", "is_not_empty"),
])
def test_filter_engine_is_empty_subqueries_keep_pv_inside_exists(kind, op):
    compiled = FilterEngine().compile(
        FilterGroup(conditions=(FilterCondition("p", op),)),
        {"p": prop("p", kind)},
        None,
    )
    assert compiled.sql.count("%s") == len(compiled.params)
    # Ensure no dangling `pv.` reference appears outside EXISTS (...)
    if "EXISTS" in compiled.sql:
        outside = compiled.sql.rsplit(")", 1)[-1]
        assert "pv." not in outside


@pytest.mark.parametrize(("token", "op", "expected_day"), [
    ("$TODAY", "today", datetime(2026, 12, 9)),
    ("$TOMORROW", "tomorrow", datetime(2026, 12, 10)),
    (None, "yesterday", datetime(2026, 12, 8)),
    ("$NEXT_7_DAYS", "within", datetime(2026, 12, 9)),
    ("$PAST_WEEK", "within", datetime(2026, 12, 2)),
    (["2026-12-01", "2026-12-05"], "within", datetime(2026, 12, 1)),
    ({"start": "2026-12-03", "end": "2026-12-04"}, "within", datetime(2026, 12, 3)),
])
def test_relative_date_ranges_are_stable_for_injected_clock(token, op, expected_day):
    compiled = FilterEngine().compile(
        FilterGroup(conditions=(FilterCondition("due", op, token),)),
        {"due": prop("due", "date")},
        None,
        datetime(2026, 12, 9, 10),
    )
    assert "pv.pv." not in compiled.sql
    assert compiled.params[0] == "due"
    assert compiled.params[1] == expected_day


def test_date_operators_and_system_timestamps_and_errors():
    engine = FilterEngine()
    now = datetime(2026, 12, 9, 10, 30)
    defs = {
        "due": prop("due", "date"),
        "created": prop("created", "created_time"),
        "updated": prop("updated", "last_edited_time"),
        "rollup": prop("rollup", "rollup"),
    }

    not_today = engine.compile(
        FilterGroup(conditions=(FilterCondition("due", "not_equals", "$TODAY"),)), defs, None, now
    )
    assert not_today.sql.startswith("(NOT (EXISTS")
    assert "pv.pv." not in not_today.sql

    for op, val in (
        ("equals", "2026-12-09"),
        ("not_equals", date(2026, 12, 9)),
        ("before", "$TODAY"),
        ("after", "$TOMORROW"),
        ("on_or_after", "$PAST_WEEK"),
        ("equals", "$NOW"),
        ("before", "2026-12-10"),
    ):
        compiled = engine.compile(FilterGroup(conditions=(FilterCondition("due", op, val),)), defs, None, now)
        assert "pv.pv." not in compiled.sql
        assert compiled.sql.count("%s") == len(compiled.params)

    sys_date = engine.compile(
        FilterGroup(conditions=(FilterCondition("created", "on_or_after", "$TODAY"),)), defs, None, now
    )
    assert "p.created_at >=" in sys_date.sql
    assert engine.supported_ops(defs["rollup"]) == []
    assert "equals" in engine.supported_ops(defs["due"])
    assert "starts_with" in engine.supported_ops(prop("code", "id"))

    with pytest.raises(FilterError):
        engine.compile("not-a-group", defs, None)  # type: ignore[arg-type]
    with pytest.raises(FilterError):
        engine.compile(FilterGroup(operator="XOR"), defs, None)  # type: ignore[arg-type]
    with pytest.raises(FilterError):
        engine.compile(
            FilterGroup(conditions=(FilterCondition("due", "within", ["2026-12-10", "2026-12-01"]),)),
            defs,
            None,
        )
    with pytest.raises(FilterError):
        engine.compile(FilterGroup(conditions=(FilterCondition("due", "before", "bad-date"),)), defs, None)
    with pytest.raises(FilterError):
        engine.compile(FilterGroup(conditions=(FilterCondition("due", "within", "bad-range"),)), defs, None)
    with pytest.raises(FilterError):
        engine.compile(
            FilterGroup(conditions=(FilterCondition("assignee", "contains", None),)),
            {"assignee": prop("assignee", "person")},
            None,
        )
