"""Popover Advanced Filter"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass, field
from tkinter import ttk
from typing import Any

from ...models import BoolOp, FilterCondition, FilterGroup, PropertyDefinition, PropertyType
from ...services.filter_engine import FilterEngine

_DATE_PRESETS = ["$TODAY", "$TOMORROW", "$YESTERDAY", "$NEXT_7_DAYS", "$PAST_WEEK"]
_PERSON_PRESETS = ["$ME"]
_STATUS_GROUP_PRESETS = ["todo", "in_progress", "complete"]

_OP_LABELS: dict[str, str] = {
    "equals": "Bằng",
    "not_equals": "Khác",
    "contains": "Chứa",
    "not_contains": "Không chứa",
    "starts_with": "Bắt đầu bằng",
    "is_empty": "Để trống",
    "is_not_empty": "Không trống",
    "group_is_set_to": "Nhóm trạng thái là",
    "group_is_not": "Nhóm trạng thái khác",
    "before": "Trước ngày",
    "on_or_before": "Trước hoặc bằng ngày",
    "after": "Sau ngày",
    "on_or_after": "Sau hoặc bằng ngày",
    "within": "Trong khoảng",
    "gt": "Lớn hơn (>)",
    "gte": "Lớn hơn hoặc bằng (≥)",
    "lt": "Nhỏ hơn (<)",
    "lte": "Nhỏ hơn hoặc bằng (≤)",
}
_LABEL_TO_OP: dict[str, str] = {v: k for k, v in _OP_LABELS.items()}

_VAL_LABELS: dict[str, str] = {
    "$TODAY": "Hôm nay",
    "$TOMORROW": "Ngày mai",
    "$YESTERDAY": "Hôm qua",
    "$NEXT_7_DAYS": "7 ngày tới",
    "$PAST_WEEK": "Tuần vừa qua",
    "$ME": "Tôi",
    "todo": "Chưa làm",
    "in_progress": "Đang làm",
    "complete": "Hoàn thành",
    "True": "Đã đánh dấu",
    "False": "Chưa đánh dấu",
}
_LABEL_TO_VAL: dict[str, str] = {v: k for k, v in _VAL_LABELS.items()}

_BOOL_LABELS: dict[str, str] = {"AND": "VÀ (thỏa tất cả)", "OR": "HOẶC (thỏa 1 trong số)"}
_LABEL_TO_BOOL: dict[str, str] = {v: k for k, v in _BOOL_LABELS.items()}


@dataclass
class _RuleState:
    property_id: str
    op: str
    value: Any = ""


@dataclass
class _GroupState:
    operator: str = "AND"
    children: list[_RuleState | _GroupState] = field(default_factory=list)


def _state_from_tree(tree: FilterGroup) -> _GroupState:
    items: list[_RuleState | _GroupState] = []
    for child in tree.conditions:
        if isinstance(child, FilterGroup):
            items.append(_state_from_tree(child))
        else:
            items.append(_RuleState(child.property_id, child.op, "" if child.value is None else child.value))
    return _GroupState(operator=tree.operator.value, children=items)


def _tree_from_state(state: _GroupState) -> FilterGroup:
    out: list[FilterCondition | FilterGroup] = []
    for child in state.children:
        if isinstance(child, _GroupState):
            sub = _tree_from_state(child)
            if sub.conditions:
                out.append(sub)
        else:
            val: Any = None if child.op in ("is_empty", "is_not_empty") else child.value
            out.append(FilterCondition(child.property_id, child.op, val))
    return FilterGroup(operator=BoolOp(state.operator), conditions=tuple(out))


class FilterPopover(ttk.Frame):
    task_code = "CMP-04"

    def __init__(
        self,
        parent: tk.Misc,
        properties: list[dict[str, Any]],
        tree: FilterGroup,
        on_apply: Callable[[FilterGroup], None],
    ) -> None:
        super().__init__(parent, padding=10)
        self.properties = list(properties)
        self.tree = tree or FilterGroup()
        self.on_apply = on_apply
        self._engine = FilterEngine()
        self._prop_by_id = {p["id"]: p for p in self.properties}
        self._state = _state_from_tree(self.tree)

        footer = ttk.Frame(self)
        footer.pack(side="bottom", fill="x", pady=(8, 0))
        ttk.Separator(self, orient="horizontal").pack(side="bottom", fill="x")
        ttk.Button(footer, text="Xoá lọc", command=self.clear_all).pack(side="left")
        ttk.Button(footer, text="Áp dụng", style="Accent.TButton", command=self.apply).pack(side="right")

        header = ttk.Frame(self)
        header.pack(side="top", fill="x", pady=(0, 6))
        ttk.Label(header, text="Bộ lọc nâng cao", font=("Segoe UI", 11, "bold")).pack(side="left")

        scroll_wrap = ttk.Frame(self)
        scroll_wrap.pack(side="top", fill="both", expand=True)
        scroll_wrap.columnconfigure(0, weight=1)
        scroll_wrap.rowconfigure(0, weight=1)
        bg_color = ttk.Style(self).lookup("TFrame", "background") or "#FFFFFF"
        self._canvas = tk.Canvas(scroll_wrap, highlightthickness=0, background=bg_color)
        vsb = ttk.Scrollbar(scroll_wrap, orient="vertical", command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=vsb.set)
        self._canvas.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        self.body = ttk.Frame(self._canvas, padding=(2, 2, 8, 6))
        self._body_win = self._canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda _e: self._canvas.configure(scrollregion=self._canvas.bbox("all")))
        self._canvas.bind("<Configure>", lambda e: self._canvas.itemconfigure(self._body_win, width=e.width))
        self._canvas.bind(
            "<MouseWheel>",
            lambda e: self._canvas.yview_scroll(int(-e.delta / 120), "units") if e.delta else None,
        )

        self._render()

    def _ops_for_prop(self, prop_id: str) -> list[str]:
        prop = self._prop_by_id.get(prop_id)
        if prop is None:
            return ["equals"]
        defn = PropertyDefinition(
            id=prop["id"],
            database_id=str(prop.get("database_id") or ""),
            name=str(prop.get("name") or ""),
            slug=str(prop.get("slug") or prop["id"]),
            type=str(prop.get("type") or PropertyType.TEXT.value),
            config=dict(prop.get("config") or {}),
        )
        return self._engine.supported_ops(defn)

    def _value_presets(self, prop_id: str, op: str) -> list[str]:
        prop = self._prop_by_id.get(prop_id) or {}
        ptype = prop.get("type")
        if ptype == PropertyType.DATE.value:
            return list(_DATE_PRESETS)
        if ptype == PropertyType.PERSON.value:
            return list(_PERSON_PRESETS)
        if ptype == PropertyType.STATUS.value:
            if op in ("group_is_set_to", "group_is_not"):
                return list(_STATUS_GROUP_PRESETS)
            return [o["id"] for opts in (prop.get("config", {}).get("groups") or {}).values() for o in opts]
        if ptype in (PropertyType.SELECT.value, PropertyType.MULTI_SELECT.value):
            return [o["id"] for o in (prop.get("config", {}).get("options") or [])]
        if ptype == PropertyType.CHECKBOX.value:
            return ["True", "False"]
        return []

    def add_rule(
        self,
        group: _GroupState | None = None,
        *,
        property_id: str | None = None,
        op: str | None = None,
        value: Any = "",
    ) -> _RuleState:
        target = group if group is not None else self._state
        pid = property_id or (self.properties[0]["id"] if self.properties else "")
        ops = self._ops_for_prop(pid)
        chosen_op = op or (ops[0] if ops else "equals")
        rule = _RuleState(property_id=pid, op=chosen_op, value=value)
        target.children.append(rule)
        self._render()
        return rule

    def add_group(self, parent_group: _GroupState | None = None, operator: str = "OR") -> _GroupState:
        target = parent_group if parent_group is not None else self._state
        sub = _GroupState(operator=operator)
        target.children.append(sub)
        self._render()
        return sub

    def remove_child(self, group: _GroupState, index: int) -> None:
        if 0 <= index < len(group.children):
            group.children.pop(index)
            self._render()

    def clear_all(self) -> None:
        self._state = _GroupState(operator="AND", children=[])
        self._render()
        self.apply()

    def build_filter_group(self) -> FilterGroup:
        return _tree_from_state(self._state)

    def apply(self) -> FilterGroup:
        group = self.build_filter_group()
        self.tree = group
        self.on_apply(group)
        return group

    def _render(self) -> None:
        for child in self.body.winfo_children():
            child.destroy()
        self._render_group(self.body, self._state, depth=0)

    def _render_group(self, container: ttk.Frame, group: _GroupState, *, depth: int) -> None:
        box = ttk.LabelFrame(container, text="Nhóm điều kiện" if depth > 0 else "Điều kiện lọc", padding=6)
        box.pack(fill="x", pady=4, padx=(depth * 14, 0))

        top = ttk.Frame(box)
        top.pack(fill="x", pady=(0, 4))
        ttk.Label(top, text="Kết hợp:").pack(side="left", padx=(0, 4))
        op_var = tk.StringVar(value=_BOOL_LABELS.get(group.operator, group.operator))
        op_cb = ttk.Combobox(
            top, textvariable=op_var, values=list(_BOOL_LABELS.values()), width=20, state="readonly"
        )
        op_cb.pack(side="left")
        op_cb.bind(
            "<<ComboboxSelected>>",
            lambda _e, g=group, v=op_var: setattr(g, "operator", _LABEL_TO_BOOL.get(v.get(), v.get())),
        )

        ttk.Button(top, text="+ Thêm điều kiện", command=lambda g=group: self.add_rule(g)).pack(
            side="left", padx=(8, 4)
        )
        ttk.Button(top, text="+ Thêm nhóm", command=lambda g=group: self.add_group(g)).pack(side="left")

        name_counts: dict[str, int] = {}
        for p in self.properties:
            name_counts[p["name"]] = name_counts.get(p["name"], 0) + 1
        prop_names: list[str] = []
        id_by_label: dict[str, str] = {}
        label_by_id: dict[str, str] = {}
        for p in self.properties:
            clean = p["name"] if name_counts[p["name"]] == 1 else f"{p['name']} ({p.get('type', '')})"
            prop_names.append(clean)
            id_by_label[clean] = p["id"]
            id_by_label[f"{p['name']} ({p['id']})"] = p["id"]
            id_by_label[p["id"]] = p["id"]
            label_by_id[p["id"]] = clean

        for idx, item in enumerate(group.children):
            if isinstance(item, _GroupState):
                sub_wrap = ttk.Frame(box)
                sub_wrap.pack(fill="x")
                self._render_group(sub_wrap, item, depth=depth + 1)
                ttk.Button(
                    sub_wrap, text="Xoá nhóm", command=lambda g=group, i=idx: self.remove_child(g, i)
                ).pack(anchor="e")
                continue

            row = ttk.Frame(box)
            row.pack(fill="x", pady=2)

            p_var = tk.StringVar(value=label_by_id.get(item.property_id, prop_names[0] if prop_names else ""))
            p_cb = ttk.Combobox(row, textvariable=p_var, values=prop_names, width=20, state="readonly")
            p_cb.pack(side="left", padx=(0, 4))

            ops = self._ops_for_prop(item.property_id)
            cur_op = item.op if item.op in ops else ops[0]
            op_display_values = [_OP_LABELS.get(o, o) for o in ops]
            o_var = tk.StringVar(value=_OP_LABELS.get(cur_op, cur_op))
            o_cb = ttk.Combobox(row, textvariable=o_var, values=op_display_values, width=18, state="readonly")
            o_cb.pack(side="left", padx=(0, 4))

            presets = self._value_presets(item.property_id, cur_op)
            preset_displays = [_VAL_LABELS.get(p, p) for p in presets]
            raw_init = "" if item.value is None else str(item.value)
            v_var = tk.StringVar(value=_VAL_LABELS.get(raw_init, raw_init))
            if presets:
                v_widget: tk.Widget = ttk.Combobox(row, textvariable=v_var, values=preset_displays, width=16)
            else:
                v_widget = ttk.Entry(row, textvariable=v_var, width=18)
            v_widget.pack(side="left", fill="x", expand=True, padx=(0, 4))

            def _on_prop_change(_e: object, r: _RuleState = item, pv: tk.StringVar = p_var) -> None:
                r.property_id = id_by_label.get(pv.get(), r.property_id)
                new_ops = self._ops_for_prop(r.property_id)
                r.op = new_ops[0]
                self._render()

            def _on_op_change(_e: object, r: _RuleState = item, ov: tk.StringVar = o_var) -> None:
                r.op = _LABEL_TO_OP.get(ov.get(), ov.get())
                self._render()

            def _on_val_change(*_args: object, r: _RuleState = item, vv: tk.StringVar = v_var) -> None:
                raw = _LABEL_TO_VAL.get(vv.get(), vv.get())
                prop = self._prop_by_id.get(r.property_id) or {}
                if prop.get("type") == PropertyType.CHECKBOX.value:
                    r.value = raw.lower() in ("true", "1", "yes")
                else:
                    r.value = raw

            p_cb.bind("<<ComboboxSelected>>", _on_prop_change)
            o_cb.bind("<<ComboboxSelected>>", _on_op_change)
            v_var.trace_add("write", _on_val_change)

            ttk.Button(row, text="×", width=2, command=lambda g=group, i=idx: self.remove_child(g, i)).pack(
                side="right"
            )
