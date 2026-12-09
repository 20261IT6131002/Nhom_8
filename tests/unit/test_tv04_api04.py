from __future__ import annotations

from datetime import datetime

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
    assert result.params == ("status", "complete", "priority", "pri_high", "due", datetime(2026, 12, 9, 23, 59, 59, 999999))


def test_filter_engine_me_and_empty_group_and_unknown_property():
    engine = FilterEngine()
    definition = prop("assignee", "person")
    assert engine.compile(FilterGroup(), {}, None).sql == "1=1"
    me = engine.compile(FilterGroup(conditions=(FilterCondition("assignee", "contains", "$ME"),)), {"assignee": definition}, "u-1")
    assert me.params == ("assignee", "u-1")
    with pytest.raises(FilterError, match="người dùng hiện tại"):
        engine.compile(FilterGroup(conditions=(FilterCondition("assignee", "contains", "$ME"),)), {"assignee": definition}, None)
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
        engine.compile(FilterGroup(conditions=(FilterCondition("text", "greater_than", 1),)), {"text": definition}, None)


@pytest.mark.parametrize(("kind", "op", "value", "expected"), [
    ("number", "greater_than", 2, ("p", 2)),
    ("checkbox", "is", True, ("p", True)),
    ("multi_select", "contains", "tag-1", ("p", "tag-1")),
    ("person", "contains", "user-1", ("p", "user-1")),
    ("relation", "contains", "page-1", ("p", "page-1")),
])
def test_filter_engine_emits_bound_values_for_dynamic_property_types(kind, op, value, expected):
    engine = FilterEngine()
    definition = prop("p", kind)
    compiled = engine.compile(FilterGroup(conditions=(FilterCondition("p", op, value),)), {"p": definition}, None)
    assert compiled.sql.count("%s") == len(compiled.params)
    assert compiled.params == expected


@pytest.mark.parametrize(("token", "op", "expected_day"), [
    ("$TODAY", "today", datetime(2026, 12, 9)),
    ("$NEXT_7_DAYS", "within", datetime(2026, 12, 9)),
    ("$PAST_WEEK", "within", datetime(2026, 12, 2)),
])
def test_relative_date_ranges_are_stable_for_injected_clock(token, op, expected_day):
    compiled = FilterEngine().compile(
        FilterGroup(conditions=(FilterCondition("due", op, token),)),
        {"due": prop("due", "date")}, None, datetime(2026, 12, 9, 10),
    )
    assert compiled.params[0] == "due"
    assert compiled.params[1] == expected_day
