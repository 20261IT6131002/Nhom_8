"""Unit & GUI tests cho CMP-04 (FilterPopover, SortGroupPopover)."""

from __future__ import annotations

import os
import tkinter as tk
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest

from task_workspace.models import VAR_ME, VAR_TODAY, BoolOp, FilterCondition, FilterGroup, GroupConfig, SortRule
from task_workspace.ui.components import FilterPopover, SortGroupPopover
from task_workspace.ui.components._popover_common import ChoiceCombo
from task_workspace.ui.components.filter_popover import (
    DEFAULT_OPS_BY_TYPE,
    coerce_value,
    value_kind,
)

pytestmark = pytest.mark.gui

STATUS_CFG = {
    "groups": {
        "todo": [{"id": "st_todo", "label": "Chưa làm", "color": "default"}],
        "in_progress": [{"id": "st_doing", "label": "Đang làm", "color": "blue"}],
        "complete": [{"id": "st_done", "label": "Hoàn thành", "color": "green"}],
    }
}
PROPS: list[dict[str, Any]] = [
    {"id": "p-title", "name": "Tên", "type": "title", "config": {}, "position": 0},
    {"id": "p-status", "name": "Status", "type": "status", "config": STATUS_CFG, "position": 1},
    {
        "id": "p-prio",
        "name": "Priority",
        "type": "select",
        "config": {"options": [{"id": "pri_high", "label": "High"}, {"id": "pri_low", "label": "Low"}]},
        "position": 2,
    },
    {"id": "p-due", "name": "Due Date", "type": "date", "config": {}, "position": 3},
    {"id": "p-who", "name": "Assignee", "type": "person", "config": {}, "position": 4},
    {"id": "p-hours", "name": "Giờ", "type": "number", "config": {}, "position": 5},
    {"id": "p-done", "name": "Xong", "type": "checkbox", "config": {}, "position": 6},
    {"id": "p-rel", "name": "Dự án", "type": "relation", "config": {}, "position": 7},
]

# Cây của UC-03.1 đúng như `filter_config` lưu trong seed
UC_031_JSON = {
    "operator": "AND",
    "conditions": [
        {"property_id": "p-status", "op": "group_is_not", "value": "complete"},
        {
            "operator": "OR",
            "conditions": [
                {"property_id": "p-prio", "op": "equals", "value": "pri_high"},
                {"property_id": "p-due", "op": "on_or_before", "value": "$TODAY"},
            ],
        },
    ],
}


@pytest.fixture
def root():
    if os.name != "nt" and not os.environ.get("DISPLAY"):
        pytest.skip("Không có màn hình để chạy Tk")
    try:
        win = tk.Tk()
    except tk.TclError as exc:  # pragma: no cover
        pytest.skip(f"Tk không khả dụng: {exc}")
    win.withdraw()
    yield win
    win.destroy()


def _walk(widget: tk.Misc) -> Iterator[tk.Misc]:
    for child in widget.winfo_children():
        yield child
        yield from _walk(child)


def _combos(widget: tk.Misc) -> list[ChoiceCombo]:
    return [w for w in _walk(widget) if isinstance(w, ChoiceCombo)]


def _filter(root: tk.Tk, tree: FilterGroup | None = None, **kwargs: Any) -> tuple[FilterPopover, list[FilterGroup]]:
    applied: list[FilterGroup] = []
    popover = FilterPopover(root, PROPS, tree or FilterGroup(), applied.append, **kwargs)
    popover.pack()
    root.update_idletasks()
    return popover, applied


# ---------------------------------------------------------------- FilterPopover
def test_build_uc_031_tree_matches_filter_config(root: tk.Tk) -> None:
    popover, applied = _filter(root)
    popover.add_rule(property_id="p-status", op="group_is_not", value="complete")
    sub = popover.add_group(operator=BoolOp.OR)
    popover.add_rule(sub, "p-prio", "equals", "pri_high")
    popover.add_rule(sub, "p-due", "on_or_before", VAR_TODAY)

    assert popover.apply() is True
    assert len(applied) == 1
    assert applied[0].to_json() == UC_031_JSON


def test_reopen_from_saved_filter_config_rebuilds_tree(root: tk.Tk) -> None:
    saved = FilterGroup.from_json(UC_031_JSON)
    popover, applied = _filter(root, saved)

    assert popover.get_tree() == saved
    assert popover.apply() and applied[0].to_json() == UC_031_JSON
    shown = {c.get() for c in _combos(popover)}
    assert {"Status", "Group is not", "Complete", "Priority", "Due Date"} <= shown
    assert "Is on or before" in shown and "Today" in shown and "High" in shown and "Or" in shown


def test_empty_tree_applies_without_filter(root: tk.Tk) -> None:
    popover, applied = _filter(root)
    assert popover.apply()
    assert applied[0] == FilterGroup()


def test_ops_depend_on_property_type_and_provider(root: tk.Tk) -> None:
    popover, _ = _filter(root)
    by_id = {p["id"]: p for p in PROPS}
    assert "within" in popover.ops_for(by_id["p-due"])
    assert "group_is_not" in popover.ops_for(by_id["p-status"])
    assert popover.ops_for(by_id["p-done"]) == ["equals"]
    assert set(DEFAULT_OPS_BY_TYPE) >= {p["type"] for p in PROPS}

    def broken(_definition: dict[str, Any]) -> list[str]:
        raise NotImplementedError("API-04")

    fallback, _ = _filter(root, ops_provider=broken)
    assert fallback.ops_for(by_id["p-due"]) == DEFAULT_OPS_BY_TYPE["date"]
    custom, _ = _filter(root, ops_provider=lambda d: ["equals"] if d["type"] == "date" else [])
    assert custom.ops_for(by_id["p-due"]) == ["equals"]
    assert custom.ops_for(by_id["p-hours"]) == DEFAULT_OPS_BY_TYPE["number"]


def test_defaults_per_type_person_me_date_today_status_group(root: tk.Tk) -> None:
    popover, _ = _filter(root)
    person = popover.add_rule(property_id="p-who")
    due = popover.add_rule(property_id="p-due")
    status = popover.add_rule(property_id="p-status", op="group_is_set_to")
    assert (person.op, person.value) == ("equals", VAR_ME)
    assert (due.op, due.value) == ("equals", VAR_TODAY)
    assert status.value == "complete"


def test_changing_op_resets_value_only_when_kind_changes(root: tk.Tk) -> None:
    popover, _ = _filter(root)
    rule = popover.add_rule(property_id="p-due", op="before", value="2026-12-31")
    popover.set_rule_op(rule, "after")
    assert rule.value == "2026-12-31"  # cùng loại ô nhập → giữ nguyên
    popover.set_rule_op(rule, "within")
    assert rule.value == "$NEXT_7_DAYS"
    popover.set_rule_op(rule, "is_empty")
    popover.set_rule_property(rule, "p-who")
    assert (rule.op, rule.value) == ("equals", VAR_ME)


def test_is_empty_has_no_value_and_serialises_null(root: tk.Tk) -> None:
    popover, applied = _filter(root)
    popover.add_rule(property_id="p-who", op="is_empty")
    assert popover.apply()
    assert applied[0].to_json()["conditions"] == [{"property_id": "p-who", "op": "is_empty", "value": None}]


def test_validation_blocks_apply_and_shows_message(root: tk.Tk) -> None:
    popover, applied = _filter(root)
    rule = popover.add_rule(property_id="p-hours", op="gt")
    assert popover.apply() is False
    assert not applied and "Giờ" in popover.error_var.get() and "số" in popover.error_var.get()
    popover.set_rule_value(rule, "12,5")
    assert popover.apply() is True
    assert applied[0].conditions[0] == FilterCondition("p-hours", "gt", 12.5)


def test_deleted_property_is_kept_but_blocks_apply(root: tk.Tk) -> None:
    tree = FilterGroup(BoolOp.AND, (FilterCondition("p-ghost", "equals", "x"),))
    popover, applied = _filter(root, tree)  # không được văng lỗi khi dựng
    assert popover.apply() is False and not applied
    assert "đã bị xoá" in popover.error_var.get()
    popover.remove_node(popover.root_group.children[0])
    assert popover.apply() is True


def test_empty_nested_group_is_pruned_on_apply(root: tk.Tk) -> None:
    popover, applied = _filter(root)
    popover.add_group()
    popover.add_rule(property_id="p-done", op="equals", value=True)
    assert popover.apply()
    assert applied[0].to_json() == {
        "operator": "AND",
        "conditions": [{"property_id": "p-done", "op": "equals", "value": True}],
    }


def test_toggle_and_remove_and_clear(root: tk.Tk) -> None:
    popover, _ = _filter(root, FilterGroup.from_json(UC_031_JSON))
    nested = popover.root_group.children[1]
    popover.set_group_operator(nested, BoolOp.AND)
    assert popover.get_tree().conditions[1].operator is BoolOp.AND
    popover.remove_node(nested.children[0])
    assert len(popover.get_tree().conditions[1].conditions) == 1
    popover.remove_node(nested)
    assert len(popover.get_tree().conditions) == 1
    popover.clear()
    assert popover.get_tree() == FilterGroup()


def test_live_mode_applies_each_valid_change(root: tk.Tk) -> None:
    popover, applied = _filter(root, live=True)
    popover.add_rule(property_id="p-done", op="equals", value=True)
    assert len(applied) == 1
    rule = popover.add_rule(property_id="p-hours", op="gt")  # thiếu giá trị → chưa áp dụng
    assert len(applied) == 1
    popover.set_rule_value(rule, "5")
    assert len(applied) == 2 and applied[-1].conditions[1].value == 5


def test_widget_interaction_changes_operator_and_value(root: tk.Tk) -> None:
    popover, applied = _filter(root, FilterGroup.from_json(UC_031_JSON))
    or_combo = next(c for c in _combos(popover) if c.get() == "Or")
    or_combo.set("And")
    or_combo.event_generate("<<ComboboxSelected>>")
    root.update_idletasks()
    assert popover.get_tree().conditions[1].operator is BoolOp.AND
    high = next(c for c in _combos(popover) if c.get() == "High")
    high.set("Low")
    high.event_generate("<<ComboboxSelected>>")
    assert popover.apply()
    assert applied[0].conditions[1].conditions[0].value == "pri_low"


def test_exact_date_entry_is_validated(root: tk.Tk) -> None:
    popover, applied = _filter(root)
    rule = popover.add_rule(property_id="p-due", op="before", value="2026-12-31")
    entry = next(w for w in _walk(popover) if w.winfo_class() == "TEntry")
    entry.delete(0, "end")
    entry.insert(0, "31/12/2026")
    assert rule.value == "31/12/2026" and not popover.apply()
    entry.delete(0, "end")
    entry.insert(0, "2026-12-24")
    assert popover.apply() and applied[0].conditions[0].value == "2026-12-24"


def test_unknown_property_type_does_not_break_ui(root: tk.Tk) -> None:
    props = [*PROPS, {"id": "p-x", "name": "Lạ", "type": "hologram", "config": {}}]
    popover = FilterPopover(root, props, FilterGroup(), lambda _t: None)
    rule = popover.add_rule(property_id="p-x")
    popover.set_rule_value(rule, "abc")
    assert popover.apply()


def test_coerce_and_kind_helpers() -> None:
    assert coerce_value("number", "3") == 3 and coerce_value("number", "3.5") == 3.5
    with pytest.raises(ValueError):
        coerce_value("number", "abc")
    with pytest.raises(ValueError):
        coerce_value("number", "nan")
    assert coerce_value("date", "$TODAY") == "$TODAY"
    assert value_kind("status", "group_is_not") == "status_group"
    assert value_kind("status", "equals") == "option"
    assert value_kind("date", "within") == "date_range"
    assert value_kind("date", "is_empty") is None


# ---------------------------------------------------------------- SortGroupPopover
def _sort(root: tk.Tk, sorts=(), group=None, **kwargs: Any):
    applied: list[tuple[tuple[SortRule, ...], GroupConfig | None]] = []
    popover = SortGroupPopover(root, PROPS, tuple(sorts), group, lambda s, g: applied.append((s, g)), **kwargs)
    popover.pack()
    root.update_idletasks()
    return popover, applied


def test_sort_stack_add_direction_and_priority_order(root: tk.Tk) -> None:
    popover, applied = _sort(root)
    popover.add_sort("p-prio", "desc")
    popover.add_sort()  # tự chọn thuộc tính chưa dùng đầu tiên
    popover.set_sort_direction(1, "desc")
    assert [s.property_id for s in popover.get_result()[0]] == ["p-prio", "p-title"]

    popover.move_sort(1, 0)
    assert popover.apply()
    sorts, group = applied[0]
    assert sorts == (SortRule("p-title", "desc"), SortRule("p-prio", "desc")) and group is None
    assert [s.to_json() for s in sorts] == [
        {"property_id": "p-title", "direction": "desc"},
        {"property_id": "p-prio", "direction": "desc"},
    ]


def test_sort_prevents_duplicates_and_relation(root: tk.Tk) -> None:
    popover, _ = _sort(root)
    for _ in range(len(PROPS)):
        popover.add_sort()
    ids = [s.property_id for s in popover.get_result()[0]]
    assert len(ids) == len(set(ids)) and "p-rel" not in ids
    assert popover.add_sort() is None
    assert popover.validate() == []
    popover.set_sort_property(0, ids[1])  # ép trùng → validate báo lỗi, không áp dụng
    assert popover.apply() is False and "hai lần" in popover.error_var.get()


def test_sort_move_remove_clear(root: tk.Tk) -> None:
    initial = (SortRule("p-title"), SortRule("p-due"), SortRule("p-hours", "desc"))
    popover, _ = _sort(root, initial)
    popover.move_sort(0, 99)  # kẹp vào cuối
    assert [s.property_id for s in popover.get_result()[0]] == ["p-due", "p-hours", "p-title"]
    popover.remove_sort(1)
    assert [s.property_id for s in popover.get_result()[0]] == ["p-due", "p-title"]
    popover.clear_sorts()
    assert popover.get_result()[0] == ()


def test_sort_drag_and_drop_reorders(root: tk.Tk) -> None:
    root.deiconify()
    popover, _ = _sort(root, (SortRule("p-title"), SortRule("p-due"), SortRule("p-hours")))
    root.update()
    rows = popover._sort_rows
    last_y = rows[2].winfo_rooty() + rows[2].winfo_height() // 2
    popover._drag_start(SimpleNamespace(), 0)
    popover._drag_motion(SimpleNamespace(y_root=last_y))
    popover._drag_end(SimpleNamespace(y_root=last_y))
    assert [s.property_id for s in popover.get_result()[0]] == ["p-due", "p-hours", "p-title"]


def test_group_select_and_hide_empty(root: tk.Tk) -> None:
    popover, applied = _sort(root)
    popover.set_group("p-who")
    popover.set_hide_empty(True)
    assert popover.apply()
    assert applied[0][1] == GroupConfig("p-who", True)
    popover.set_group(None)
    assert popover.get_result()[1] is None and popover._hide_empty.get() is False


def test_reopen_from_saved_sort_group(root: tk.Tk) -> None:
    sorts = (SortRule("p-prio", "desc"), SortRule("p-due", "asc"))
    group = GroupConfig("p-who", True)
    popover, applied = _sort(root, sorts, group)
    shown = {c.get() for c in _combos(popover)}
    assert {"Priority", "Descending", "Due Date", "Ascending", "Assignee"} <= shown
    assert popover.apply() and applied[0] == (sorts, group)


def test_deleted_property_in_sort_group_is_kept_but_blocks_apply(root: tk.Tk) -> None:
    popover, applied = _sort(root, (SortRule("p-ghost"),), GroupConfig("p-ghost2"))
    assert popover.apply() is False and not applied
    popover.clear_sorts()
    popover.set_group(None)
    assert popover.apply() is True


def test_only_group_or_only_sort_sections(root: tk.Tk) -> None:
    group_only, _ = _sort(root, show_sort=False)
    sort_only, _ = _sort(root, show_group=False)
    group_texts = {w.cget("text") for w in _walk(group_only) if w.winfo_class() == "TCheckbutton"}
    assert group_texts == {"Hide empty groups"}
    assert not any(w.winfo_class() == "TCheckbutton" for w in _walk(sort_only))
    assert not [w for w in _walk(group_only) if w.winfo_class() == "TButton" and w.cget("text") == "+ Add sort"]


def test_live_mode_sort_group(root: tk.Tk) -> None:
    popover, applied = _sort(root, live=True)
    popover.add_sort("p-due")
    popover.set_group("p-status")
    assert len(applied) == 2 and applied[-1][1] == GroupConfig("p-status", False)
