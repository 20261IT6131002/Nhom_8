import json

import pytest

from task_workspace.models import (
    AggregateFn,
    BoolOp,
    DatabaseDef,
    DatabaseView,
    FilterCondition,
    FilterGroup,
    Page,
    PropertyDefinition,
    PropertyType,
    StatusGroup,
)


def test_from_row_decodes_json_and_bool():
    row = {
        "id": "d1", "database_id": "db", "name": "Status", "slug": "status", "type": "status",
        "is_system": 1, "is_required": 0, "position": 3, "config": json.dumps({"groups": {"todo": []}}),
        "title_guard": None,  # cột thừa phải bị bỏ qua
    }
    prop = PropertyDefinition.from_row(row)
    assert prop.config == {"groups": {"todo": []}}
    assert prop.is_system is True and prop.is_required is False


def test_from_row_requires_mandatory_columns():
    with pytest.raises(KeyError, match="thiếu cột bắt buộc"):
        Page.from_row({"id": "p1"})


def test_from_row_uses_defaults():
    db = DatabaseDef.from_row({"id": "d", "workspace_id": "w", "name": "Tasks", "created_by": "u"})
    assert db.id_prefix == "TASK" and db.sub_items_enabled is False


def test_enums_match_schema_values():
    assert PropertyType("multi_select") is PropertyType.MULTI_SELECT
    assert [g.value for g in StatusGroup] == ["todo", "in_progress", "complete"]
    assert AggregateFn("percent_not_empty") is AggregateFn.PERCENT_NOT_EMPTY


NESTED = {
    "operator": "AND",
    "conditions": [
        {"property_id": "status", "op": "group_is_not", "value": "complete"},
        {
            "operator": "OR",
            "conditions": [
                {"property_id": "prio", "op": "equals", "value": "high"},
                {"property_id": "due", "op": "on_or_before", "value": "$TODAY"},
            ],
        },
    ],
}


def test_filter_tree_roundtrip_nested():
    tree = FilterGroup.from_json(NESTED)
    assert tree.operator is BoolOp.AND
    assert isinstance(tree.conditions[0], FilterCondition)
    assert isinstance(tree.conditions[1], FilterGroup) and tree.conditions[1].operator is BoolOp.OR
    assert tree.to_json() == NESTED


def test_filter_from_json_empty_means_no_filter():
    assert FilterGroup.from_json(None) == FilterGroup()
    assert FilterGroup.from_json({}).conditions == ()


def test_filter_from_json_rejects_malformed_condition():
    with pytest.raises(ValueError, match="sai cấu trúc"):
        FilterGroup.from_json({"operator": "AND", "conditions": [{"foo": 1}]})


def test_view_to_query():
    view = DatabaseView.from_row(
        {
            "id": "v", "database_id": "db", "name": "Kanban", "created_by": "u", "layout_type": "board",
            "view_config": "{}", "filter_config": json.dumps(NESTED),
            "sort_config": json.dumps([{"property_id": "prio", "direction": "desc"}]),
            "group_config": json.dumps({"property_id": "status", "hide_empty_groups": True}),
            "aggregate_config": json.dumps({"hours": "sum"}),
        }
    )
    query = view.to_query(current_user_id="me")
    assert query.database_id == "db" and query.current_user_id == "me"
    assert query.sorts[0].direction == "desc"
    assert query.group and query.group.hide_empty_groups is True
    assert query.aggregates == {"hours": AggregateFn.SUM}


def test_view_without_configs_gives_empty_query():
    view = DatabaseView(id="v", database_id="db", name="Bảng", created_by="u")
    query = view.to_query()
    assert query.filter == FilterGroup() and query.sorts == () and query.group is None and query.aggregates == {}
