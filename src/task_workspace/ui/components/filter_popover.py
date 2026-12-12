"""Popover Advanced Filter — chủ sở hữu: TV-03 (CMP-04, US-03.1, UC-03.1).

Dựng/sửa cây `FilterGroup` (AND/OR lồng nhau); toán tử hiển thị theo kiểu thuộc tính (`FilterEngine.supported_ops`);
Date có bộ lọc tương đối (Today, Tomorrow, Past week, Next 7 days...), Person có giá trị động Me.
Trả cây qua `on_apply`.

Component thuần: không gọi service. Lớp cửa sổ/app nối `on_apply` → `ViewService` rồi phát
`Events.VIEW_CONFIG_CHANGED`. Danh sách toán tử lấy từ `ops_provider` (vd. bọc `FilterEngine.supported_ops`, API-04);
chưa truyền thì dùng bảng tạm `DEFAULT_OPS_BY_TYPE`.

Chạy thử không cần Backend: `python -m task_workspace.ui.components.filter_popover`.
"""

from __future__ import annotations

import math
import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from tkinter import ttk
from typing import Any

from ...models import VAR_ME, VAR_NEXT_7_DAYS, VAR_TODAY, BoolOp, FilterCondition, FilterGroup
from ._popover_common import (
    ERROR_COLOR,
    MISSING_PROPERTY_LABEL,
    Choice,
    ChoiceCombo,
    normalize_properties,
    open_popover_window,
    with_current,
)
from .property_cells import DEFAULT_MOCK_USERS, STATUS_GROUP_LABELS, STATUS_GROUP_ORDER

# ----- biến ngày tương đối: ngoài `VARIABLES` của models, cần TV-04 hỗ trợ ở API-04 và ghi vào data-contract -----
VAR_TOMORROW = "$TOMORROW"
VAR_YESTERDAY = "$YESTERDAY"
VAR_PAST_WEEK = "$PAST_WEEK"

EXACT_DATE = "__exact__"  # sentinel của combobox: người dùng tự nhập ngày YYYY-MM-DD
MAX_GROUP_DEPTH = 3  # tầng lồng tối đa của Filter group (gốc = 0)

DATE_POINT_CHOICES: tuple[Choice, ...] = (
    (VAR_TODAY, "Today"),
    (VAR_TOMORROW, "Tomorrow"),
    (VAR_YESTERDAY, "Yesterday"),
    (EXACT_DATE, "Ngày cụ thể…"),
)
DATE_RANGE_CHOICES: tuple[Choice, ...] = (
    (VAR_PAST_WEEK, "Past week"),
    (VAR_NEXT_7_DAYS, "Next 7 days"),
)

NO_VALUE_OPS = frozenset({"is_empty", "is_not_empty"})

OP_LABELS: dict[str, str] = {
    "equals": "Is",
    "not_equals": "Is not",
    "contains": "Contains",
    "not_contains": "Does not contain",
    "starts_with": "Starts with",
    "ends_with": "Ends with",
    "is_empty": "Is empty",
    "is_not_empty": "Is not empty",
    "gt": "> (greater than)",
    "gte": "≥ (at least)",
    "lt": "< (less than)",
    "lte": "≤ (at most)",
    "before": "Is before",
    "on_or_before": "Is on or before",
    "after": "Is after",
    "on_or_after": "Is on or after",
    "within": "Is within",
    "group_is_set_to": "Group is",
    "group_is_not": "Group is not",
}

_TEXT_OPS = ["equals", "not_equals", "contains", "not_contains", "starts_with", "ends_with", "is_empty", "is_not_empty"]
_NUMBER_OPS = ["equals", "not_equals", "gt", "gte", "lt", "lte", "is_empty", "is_not_empty"]
_DATE_OPS = ["equals", "before", "on_or_before", "after", "on_or_after", "within", "is_empty", "is_not_empty"]
_OPTION_OPS = ["equals", "not_equals", "is_empty", "is_not_empty"]

# BẢNG TẠM — trong lúc chờ `FilterEngine.supported_ops` (API-04). Khi API-04 xong, truyền `ops_provider` thay thế.
DEFAULT_OPS_BY_TYPE: dict[str, list[str]] = {
    "title": _TEXT_OPS,
    "text": _TEXT_OPS,
    "url": _TEXT_OPS,
    "id": ["equals", "contains", "starts_with", "is_empty", "is_not_empty"],
    "number": _NUMBER_OPS,
    "rollup": _NUMBER_OPS,
    "select": _OPTION_OPS,
    "multi_select": ["contains", "not_contains", "is_empty", "is_not_empty"],
    "status": ["equals", "not_equals", "group_is_set_to", "group_is_not", "is_empty", "is_not_empty"],
    "person": ["equals", "not_equals", "contains", "not_contains", "is_empty", "is_not_empty"],
    "date": _DATE_OPS,
    "created_time": _DATE_OPS,
    "last_edited_time": _DATE_OPS,
    "checkbox": ["equals"],
    "relation": ["is_empty", "is_not_empty"],
}
_DATE_TYPES = frozenset({"date", "created_time", "last_edited_time"})

OpsProvider = Callable[[dict[str, Any]], list[str]]


# ----- trạng thái chỉnh sửa (có thể thay đổi), tách khỏi `FilterGroup` bất biến -----
@dataclass
class RuleState:
    property_id: str
    op: str
    value: Any = None


@dataclass
class GroupState:
    operator: BoolOp = BoolOp.AND
    children: list[RuleState | GroupState] = field(default_factory=list)


def tree_to_state(tree: FilterGroup | None) -> GroupState:
    group = GroupState(tree.operator if tree else BoolOp.AND)
    for child in tree.conditions if tree else ():
        if isinstance(child, FilterGroup):
            group.children.append(tree_to_state(child))
        else:
            group.children.append(RuleState(child.property_id, child.op, child.value))
    return group


def value_kind(property_type: str, op: str) -> str | None:
    """Loại ô nhập giá trị theo (kiểu thuộc tính, toán tử); `None` nếu toán tử không cần giá trị."""
    if op in NO_VALUE_OPS:
        return None
    if property_type == "status":
        return "status_group" if op in ("group_is_set_to", "group_is_not") else "option"
    if property_type in ("select", "multi_select"):
        return "option"
    if property_type == "person":
        return "person"
    if property_type in _DATE_TYPES:
        return "date_range" if op == "within" else "date"
    if property_type == "checkbox":
        return "checkbox"
    if property_type in ("number", "rollup"):
        return "number"
    return "text"


def option_choices(definition: dict[str, Any]) -> list[Choice]:
    """Nhãn của Select/Multi-select/Status theo `property_definitions.config` (data-contract §2)."""
    config = definition.get("config") or {}
    if definition.get("type") == "status":
        groups = config.get("groups") or {}
        return [
            (option["id"], f"{option['label']}  ·  {STATUS_GROUP_LABELS[group]}")
            for group in STATUS_GROUP_ORDER
            for option in groups.get(group, [])
        ]
    return [(option["id"], option["label"]) for option in config.get("options", [])]


def _number_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def coerce_value(kind: str | None, value: Any) -> Any:
    """Chuẩn hoá giá trị nhập về đúng kiểu JSON của `filter_config`; sai → `ValueError` (thông báo tiếng Việt)."""
    if kind is None:
        return None
    if kind == "checkbox":
        if isinstance(value, bool):
            return value
        raise ValueError("chưa chọn Checked / Unchecked")
    if kind == "number":
        if isinstance(value, bool):
            raise ValueError("giá trị phải là số")
        if isinstance(value, int | float):
            number = float(value)
        else:
            try:
                number = float(str(value or "").strip().replace(",", "."))
            except ValueError:
                raise ValueError("giá trị phải là số") from None
        if not math.isfinite(number):
            raise ValueError("giá trị phải là số hữu hạn")
        return int(number) if number.is_integer() else number
    if kind in ("date", "date_range"):
        text = str(value or "").strip()
        if text.startswith("$"):
            return text
        try:
            return date.fromisoformat(text).isoformat()
        except ValueError:
            raise ValueError("ngày phải có dạng YYYY-MM-DD") from None
    text = value.strip() if isinstance(value, str) else value
    if text in (None, ""):
        raise ValueError("chưa nhập giá trị" if kind == "text" else "chưa chọn giá trị")
    return text


class FilterPopover(ttk.Frame):
    task_code = "CMP-04"

    def __init__(
        self,
        parent,
        properties: list[dict],
        tree: FilterGroup,
        on_apply: Callable[[FilterGroup], None],
        *,
        ops_provider: OpsProvider | None = None,
        members: list[dict[str, str]] | None = None,
        live: bool = False,
    ) -> None:
        """`live=True`: gọi `on_apply` ngay sau mỗi thay đổi hợp lệ (View cập nhật theo thời gian thực)."""
        super().__init__(parent, padding=10)
        self.properties = normalize_properties(properties)
        self.tree, self.on_apply = tree, on_apply
        self.ops_provider = ops_provider
        self.live = live
        self._members = [dict(m) for m in (members if members is not None else DEFAULT_MOCK_USERS)]
        self._props_by_id = {p["id"]: p for p in self.properties}
        self._state = tree_to_state(tree)
        self.error_var = tk.StringVar(master=self, value="")

        self._body = ttk.Frame(self)
        self._body.pack(fill="both", expand=True)
        footer = ttk.Frame(self)
        footer.pack(fill="x", pady=(10, 0))
        ttk.Button(footer, text="Xoá tất cả", command=self.clear).pack(side="left")
        ttk.Button(footer, text="Áp dụng", command=self.apply).pack(side="right")
        ttk.Label(footer, textvariable=self.error_var, foreground=ERROR_COLOR, wraplength=360, justify="left").pack(
            side="right", padx=8
        )
        self._render()

    # ------------------------------------------------------------------ API công khai
    @classmethod
    def show(cls, anchor: tk.Misc, properties: list[dict], tree: FilterGroup, on_apply, **kwargs) -> tk.Toplevel:
        """Mở popover dưới `anchor`; bấm "Áp dụng" thành công thì đóng cửa sổ."""
        win = open_popover_window(anchor, "Filter")

        def _apply_and_close(result: FilterGroup) -> None:
            on_apply(result)
            win.destroy()

        cls(win, properties, tree, _apply_and_close, **kwargs).pack(fill="both", expand=True)
        return win

    @property
    def root_group(self) -> GroupState:
        return self._state

    def get_tree(self) -> FilterGroup:
        """Cây hiện tại (bỏ qua nhóm lồng nhau rỗng). Điều kiện thiếu giá trị → `ValueError`."""
        return self._build_group(self._state)

    def validate(self) -> list[str]:
        errors: list[str] = []
        self._collect_errors(self._state, errors)
        return errors

    def apply(self) -> bool:
        errors = self.validate()
        if errors:
            self.error_var.set(errors[0] + (f"  (+{len(errors) - 1} lỗi khác)" if len(errors) > 1 else ""))
            return False
        self.error_var.set("")
        self.tree = self.get_tree()
        self.on_apply(self.tree)
        return True

    def clear(self) -> None:
        self._state.children.clear()
        self._changed(structural=True)

    def ops_for(self, definition: dict[str, Any]) -> list[str]:
        if self.ops_provider is not None:
            try:
                ops = list(self.ops_provider(definition))
            except Exception:  # engine lỗi/chưa xong (NotImplementedError) → dùng bảng tạm
                ops = []
            if ops:
                return ops
        return list(DEFAULT_OPS_BY_TYPE.get(definition.get("type", "text"), _TEXT_OPS))

    def add_rule(
        self, group: GroupState | None = None, property_id: str | None = None, op: str | None = None, value: Any = None
    ) -> RuleState | None:
        """Thêm điều kiện vào `group` (mặc định nhóm gốc). Không có thuộc tính nào → trả `None`."""
        if property_id is None:
            if not self.properties:
                return None
            property_id = self.properties[0]["id"]
        definition = self._props_by_id.get(property_id)
        if op is None:
            op = self.ops_for(definition)[0] if definition else "equals"
        rule = RuleState(property_id, op, value)
        if value is None and definition is not None:
            rule.value = self._default_value(definition, op)
        (group or self._state).children.append(rule)
        self._changed(structural=True)
        return rule

    def add_group(self, parent: GroupState | None = None, operator: BoolOp = BoolOp.AND) -> GroupState:
        group = GroupState(operator)
        (parent or self._state).children.append(group)
        self._changed(structural=True)
        return group

    def remove_node(self, node: RuleState | GroupState) -> None:
        self._remove_from(self._state, node)
        self._changed(structural=True)

    def set_group_operator(self, group: GroupState, operator: BoolOp) -> None:
        group.operator = BoolOp(operator)
        self._changed(structural=True)

    def set_rule_property(self, rule: RuleState, property_id: str) -> None:
        definition = self._props_by_id.get(property_id)
        rule.property_id = property_id
        rule.op = self.ops_for(definition)[0] if definition else rule.op
        rule.value = self._default_value(definition, rule.op) if definition else None
        self._changed(structural=True)

    def set_rule_op(self, rule: RuleState, op: str) -> None:
        definition = self._props_by_id.get(rule.property_id)
        old_kind = value_kind(definition["type"], rule.op) if definition else None
        rule.op = op
        if definition is not None:
            new_kind = value_kind(definition["type"], op)
            if new_kind != old_kind:
                rule.value = self._default_value(definition, op)
        self._changed(structural=True)

    def set_rule_value(self, rule: RuleState, value: Any) -> None:
        rule.value = value
        self._changed(structural=False)

    # ------------------------------------------------------------------ logic nội bộ
    def _default_value(self, definition: dict[str, Any], op: str) -> Any:
        kind = value_kind(definition["type"], op)
        if kind == "option":
            choices = option_choices(definition)
            return choices[0][0] if choices else None
        if kind == "status_group":
            return STATUS_GROUP_ORDER[-1]
        if kind == "person":
            return VAR_ME
        if kind == "date":
            return VAR_TODAY
        if kind == "date_range":
            return VAR_NEXT_7_DAYS
        if kind == "checkbox":
            return True
        return None

    def _remove_from(self, group: GroupState, node: RuleState | GroupState) -> bool:
        for index, child in enumerate(group.children):
            if child is node:
                del group.children[index]
                return True
            if isinstance(child, GroupState) and self._remove_from(child, node):
                return True
        return False

    def _rule_error(self, rule: RuleState) -> str | None:
        definition = self._props_by_id.get(rule.property_id)
        if definition is None:
            return "thuộc tính đã bị xoá — chọn lại hoặc xoá điều kiện"
        try:
            coerce_value(value_kind(definition["type"], rule.op), rule.value)
        except ValueError as exc:
            return str(exc)
        return None

    def _collect_errors(self, group: GroupState, errors: list[str]) -> None:
        for child in group.children:
            if isinstance(child, GroupState):
                self._collect_errors(child, errors)
                continue
            message = self._rule_error(child)
            if message:
                definition = self._props_by_id.get(child.property_id)
                name = definition["name"] if definition else "?"
                errors.append(f"Điều kiện “{name}”: {message}.")

    def _build_group(self, group: GroupState) -> FilterGroup:
        conditions: list[FilterCondition | FilterGroup] = []
        for child in group.children:
            if isinstance(child, GroupState):
                nested = self._build_group(child)
                if nested.conditions:
                    conditions.append(nested)
                continue
            definition = self._props_by_id.get(child.property_id)
            if definition is None:
                raise ValueError(f"Thuộc tính {child.property_id} không còn tồn tại.")
            value = coerce_value(value_kind(definition["type"], child.op), child.value)
            conditions.append(FilterCondition(child.property_id, child.op, value))
        return FilterGroup(group.operator, tuple(conditions))

    def _changed(self, structural: bool) -> None:
        self.error_var.set("")
        if structural:
            self._render()
        if self.live and not self.validate():
            self.apply()

    # ------------------------------------------------------------------ giao diện
    def _render(self) -> None:
        for child in self._body.winfo_children():
            child.destroy()
        self._draw_group(self._body, self._state, depth=0)

    def _draw_group(self, parent: tk.Misc, group: GroupState, depth: int) -> None:
        if depth == 0:
            frame = ttk.Frame(parent)
            frame.pack(fill="x")
        else:
            frame = ttk.Frame(parent, relief="groove", borderwidth=1, padding=6)
            frame.pack(fill="x", expand=True)
        if not group.children:
            text = "Chưa có điều kiện — View hiển thị tất cả" if depth == 0 else "Nhóm trống (bị bỏ qua khi áp dụng)"
            ttk.Label(frame, text=text, style="Muted.TLabel").pack(anchor="w", pady=2)
        for index, node in enumerate(group.children):
            row = ttk.Frame(frame)
            row.pack(fill="x", pady=2)
            self._draw_prefix(row, group, index)
            if isinstance(node, GroupState):
                self._icon_button(row, "✕", lambda n=node: self.remove_node(n)).pack(side="right", padx=(4, 0))
                holder = ttk.Frame(row)
                holder.pack(side="left", fill="x", expand=True)
                self._draw_group(holder, node, depth + 1)
            else:
                self._draw_rule(row, node)
        actions = ttk.Frame(frame)
        actions.pack(fill="x", pady=(4, 0))
        add_rule = ttk.Button(actions, text="+ Add filter rule", command=lambda g=group: self.add_rule(g))
        add_rule.pack(side="left")
        if not self.properties:
            add_rule.state(["disabled"])
        if depth < MAX_GROUP_DEPTH:
            ttk.Button(actions, text="+ Add filter group", command=lambda g=group: self.add_group(g)).pack(
                side="left", padx=(6, 0)
            )

    def _draw_prefix(self, row: tk.Misc, group: GroupState, index: int) -> None:
        """Nhãn "Where" cho dòng đầu; dòng thứ hai chọn And/Or của cả nhóm; các dòng sau hiển thị lại nối đó."""
        if index == 0:
            ttk.Label(row, text="Where", width=7, style="Muted.TLabel").pack(side="left")
        elif index == 1:
            choices = [(BoolOp.AND, "And"), (BoolOp.OR, "Or")]
            ChoiceCombo(row, choices, group.operator, lambda op, g=group: self.set_group_operator(g, op), width=5).pack(
                side="left", padx=(0, 2)
            )
        else:
            ttk.Label(row, text=group.operator.value.capitalize(), width=7, style="Muted.TLabel").pack(side="left")

    def _draw_rule(self, row: tk.Misc, rule: RuleState) -> None:
        definition = self._props_by_id.get(rule.property_id)
        self._icon_button(row, "✕", lambda r=rule: self.remove_node(r)).pack(side="right", padx=(4, 0))
        prop_choices: list[Choice] = [(p["id"], p["name"]) for p in self.properties]
        if definition is None:
            prop_choices.append((rule.property_id, MISSING_PROPERTY_LABEL))
        ChoiceCombo(
            row, prop_choices, rule.property_id, lambda pid, r=rule: self.set_rule_property(r, pid), width=16
        ).pack(side="left", padx=2)
        if definition is None:
            ttk.Label(row, text=OP_LABELS.get(rule.op, rule.op), style="Muted.TLabel").pack(side="left", padx=4)
            return
        op_choices = with_current([(op, OP_LABELS.get(op, op)) for op in self.ops_for(definition)], rule.op)
        ChoiceCombo(row, op_choices, rule.op, lambda op, r=rule: self.set_rule_op(r, op), width=16).pack(
            side="left", padx=2
        )
        self._draw_value(row, rule, definition)

    def _draw_value(self, row: tk.Misc, rule: RuleState, definition: dict[str, Any]) -> None:
        kind = value_kind(definition["type"], rule.op)
        if kind is None:
            return
        if kind in ("option", "status_group", "person", "checkbox"):
            choices = with_current(self._value_choices(kind, definition), rule.value)
            ChoiceCombo(row, choices, rule.value, lambda v, r=rule: self.set_rule_value(r, v), width=22).pack(
                side="left", padx=2
            )
        elif kind in ("date", "date_range"):
            self._draw_date_value(row, rule, kind)
        else:
            self._entry(row, rule, width=24)

    def _value_choices(self, kind: str, definition: dict[str, Any]) -> list[Choice]:
        if kind == "option":
            return option_choices(definition)
        if kind == "status_group":
            return [(group, STATUS_GROUP_LABELS[group]) for group in STATUS_GROUP_ORDER]
        if kind == "person":
            others = [(m["id"], m.get("full_name") or m["id"]) for m in self._members if m["id"] != "u-me"]
            return [(VAR_ME, "Me"), *others]
        return [(True, "Checked"), (False, "Unchecked")]

    def _draw_date_value(self, row: tk.Misc, rule: RuleState, kind: str) -> None:
        presets = DATE_RANGE_CHOICES if kind == "date_range" else DATE_POINT_CHOICES
        is_exact = kind == "date" and isinstance(rule.value, str) and not rule.value.startswith("$")
        selected = EXACT_DATE if is_exact else rule.value

        def _picked(value: Any, r: RuleState = rule) -> None:
            r.value = date.today().isoformat() if value == EXACT_DATE else value
            self._changed(structural=True)

        ChoiceCombo(row, with_current(presets, selected), selected, _picked, width=14).pack(side="left", padx=2)
        if is_exact:
            self._entry(row, rule, width=12)

    def _entry(self, row: tk.Misc, rule: RuleState, width: int) -> None:
        text = rule.value if isinstance(rule.value, str) else _number_text(rule.value)
        var = tk.StringVar(master=row, value=text)
        var.trace_add("write", lambda *_a, r=rule, v=var: self.set_rule_value(r, v.get()))
        entry = ttk.Entry(row, textvariable=var, width=width)
        entry._var = var  # type: ignore[attr-defined]  # giữ tham chiếu: StringVar bị GC thì Tcl xoá biến
        entry.pack(side="left", padx=2)

    @staticmethod
    def _icon_button(parent: tk.Misc, text: str, command: Callable[[], None]) -> ttk.Button:
        return ttk.Button(parent, text=text, width=3, command=command)


def _demo() -> None:
    import json

    from ..mock_props import MOCK_VIEW_PROPS
    from ..theme import apply_theme

    root = tk.Tk()
    root.title("CMP-04 — Filter popover (demo)")
    apply_theme(root)
    tree = FilterGroup(
        BoolOp.AND,
        (
            FilterCondition("p-status", "group_is_not", "complete"),
            FilterGroup(
                BoolOp.OR,
                (FilterCondition("p-hours", "gt", 8), FilterCondition("p-due", "on_or_before", VAR_TODAY)),
            ),
        ),
    )
    popover = FilterPopover(
        root,
        MOCK_VIEW_PROPS["properties"],
        tree,
        lambda t: print(json.dumps(t.to_json(), ensure_ascii=False, indent=2)),
    )
    popover.pack(fill="both", expand=True)
    root.mainloop()


if __name__ == "__main__":
    _demo()
