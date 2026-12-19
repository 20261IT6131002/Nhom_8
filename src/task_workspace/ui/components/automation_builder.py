"""Trình tạo quy tắc Tự động hóa (Khi → Thực hiện)"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk
from typing import Any

from ...models import ActionType, PropertyType, TriggerType

_TRIGGER_TYPE_MAP: list[tuple[str, str]] = [
    (TriggerType.PROPERTY_EDITED.value, "Khi thuộc tính thay đổi"),
    (TriggerType.PAGE_ADDED.value, "Khi thêm ghi chú mới"),
]
_TRIGGER_OP_MAP: list[tuple[str, str]] = [
    ("group_is_set_to", "Nhóm trạng thái chuyển sang"),
    ("is_set_to", "Được đặt thành"),
    ("equals", "Bằng giá trị"),
    ("is_not_empty", "Không để trống"),
    ("is_empty", "Bị xóa trống"),
]
_STATUS_GROUP_MAP: list[tuple[str, str]] = [
    ("complete", "Hoàn thành"),
    ("in_progress", "Đang làm"),
    ("todo", "Chưa làm"),
]
_ACTION_TYPE_MAP: list[tuple[str, str]] = [
    (ActionType.EDIT_PROPERTY.value, "Cập nhật thuộc tính"),
    (ActionType.ADD_PAGE_TO.value, "Tạo ghi chú mới ở sổ khác"),
    (ActionType.EDIT_PAGES_IN.value, "Cập nhật nhiều ghi chú"),
]
_DYNAMIC_VALUE_MAP: list[tuple[str, str]] = [
    ("$NOW", "Thời điểm hiện tại (Ngày & Giờ)"),
    ("$TODAY", "Ngày hôm nay"),
    ("$TRIGGERED_BY", "Người thực hiện thao tác"),
]

_READONLY_TYPES = {
    PropertyType.ID.value,
    PropertyType.ROLLUP.value,
    PropertyType.CREATED_TIME.value,
    PropertyType.LAST_EDITED_TIME.value,
}


def _to_code(display: str, pairs: list[tuple[str, str]]) -> str:
    clean = display.strip()
    for code, label in pairs:
        if clean in (label, code):
            return code
    return clean


class AutomationBuilder(ttk.Frame):
    task_code = "CMP-05"

    def __init__(
        self,
        parent: tk.Misc,
        properties: list[dict[str, Any]],
        on_create: Callable[[dict[str, Any]], None],
        *,
        existing_rules: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(parent, padding=12)
        self.properties = list(properties)
        self.on_create = on_create
        self._existing_rules = list(existing_rules or [])

        name_counts: dict[str, int] = {}
        for p in self.properties:
            name_counts[p["name"]] = name_counts.get(p["name"], 0) + 1

        self._id_by_label: dict[str, str] = {}
        self._prop_labels: list[str] = []
        self._editable_labels: list[str] = []
        for p in self.properties:
            clean = p["name"] if name_counts[p["name"]] == 1 else f"{p['name']} ({p.get('type', '')})"
            self._prop_labels.append(clean)
            if p.get("type") not in _READONLY_TYPES:
                self._editable_labels.append(clean)
            self._id_by_label[clean] = p["id"]
            self._id_by_label[f"{p['name']} ({p['id']})"] = p["id"]
            self._id_by_label[p["id"]] = p["id"]

        if not self._editable_labels:
            self._editable_labels = list(self._prop_labels)

        footer = ttk.Frame(self)
        footer.pack(side="bottom", fill="x", pady=(8, 0))
        ttk.Separator(self, orient="horizontal").pack(side="bottom", fill="x")
        ttk.Button(footer, text="Tạo quy tắc", style="Accent.TButton", command=self.create).pack(side="right")

        ttk.Label(self, text="Tạo quy tắc Tự động hóa", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 4))
        ttk.Label(
            self,
            text="Ví dụ: Khi 'Trạng thái' chuyển sang 'Hoàn thành' → tự động ghi 'Thời điểm hiện tại' vào cột ngày.",
            style="Muted.TLabel",
            wraplength=480,
        ).pack(anchor="w", pady=(0, 6))

        self.error_label = ttk.Label(self, text="", foreground="#DC2626")
        self.error_label.pack(anchor="w")
        self.warning_label = ttk.Label(self, text="", foreground="#D97706", wraplength=480)
        self.warning_label.pack(anchor="w")

        name_row = ttk.Frame(self)
        name_row.pack(fill="x", pady=(0, 8))
        ttk.Label(name_row, text="Tên quy tắc:").pack(side="left", padx=(0, 6))
        self.name_var = tk.StringVar()
        ttk.Entry(name_row, textvariable=self.name_var).pack(side="left", fill="x", expand=True)

        when_box = ttk.LabelFrame(self, text="KHI — Điều kiện kích hoạt", padding=8)
        when_box.pack(fill="x", pady=(0, 8))

        self.trigger_type_var = tk.StringVar(value=_TRIGGER_TYPE_MAP[0][1])
        ttk.Label(when_box, text="Sự kiện:").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=3)
        ttk.Combobox(
            when_box,
            textvariable=self.trigger_type_var,
            values=[lbl for _, lbl in _TRIGGER_TYPE_MAP],
            state="readonly",
            width=28,
        ).grid(row=0, column=1, sticky="ew", pady=3)

        default_trig_prop = next(
            (
                lbl
                for p, lbl in zip(self.properties, self._prop_labels, strict=True)
                if p.get("type") == PropertyType.STATUS.value
            ),
            self._editable_labels[0] if self._editable_labels else "",
        )
        ttk.Label(when_box, text="Thuộc tính:").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=3)
        self.trigger_prop_var = tk.StringVar(value=default_trig_prop)
        trig_prop_cb = ttk.Combobox(
            when_box, textvariable=self.trigger_prop_var, values=self._editable_labels, state="readonly", width=28
        )
        trig_prop_cb.grid(row=1, column=1, sticky="ew", pady=3)
        trig_prop_cb.bind("<<ComboboxSelected>>", lambda _e: self._check_loop_warning())

        ttk.Label(when_box, text="Điều kiện:").grid(row=2, column=0, sticky="w", padx=(0, 8), pady=3)
        self.trigger_op_var = tk.StringVar(value=_TRIGGER_OP_MAP[0][1])
        ttk.Combobox(
            when_box,
            textvariable=self.trigger_op_var,
            values=[lbl for _, lbl in _TRIGGER_OP_MAP],
            state="readonly",
            width=28,
        ).grid(row=2, column=1, sticky="ew", pady=3)

        ttk.Label(when_box, text="Giá trị:").grid(row=3, column=0, sticky="w", padx=(0, 8), pady=3)
        self.trigger_val_var = tk.StringVar(value=_STATUS_GROUP_MAP[0][1])
        ttk.Combobox(
            when_box,
            textvariable=self.trigger_val_var,
            values=[lbl for _, lbl in _STATUS_GROUP_MAP],
            width=28,
        ).grid(row=3, column=1, sticky="ew", pady=3)
        when_box.columnconfigure(1, weight=1)

        do_box = ttk.LabelFrame(self, text="THÌ — Hành động tự động", padding=8)
        do_box.pack(fill="x", pady=(0, 6))

        ttk.Label(do_box, text="Hành động:").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=3)
        self.action_type_var = tk.StringVar(value=_ACTION_TYPE_MAP[0][1])
        ttk.Combobox(
            do_box,
            textvariable=self.action_type_var,
            values=[lbl for _, lbl in _ACTION_TYPE_MAP],
            state="readonly",
            width=28,
        ).grid(row=0, column=1, sticky="ew", pady=3)

        default_action_prop = next(
            (
                lbl
                for p, lbl in zip(self.properties, self._prop_labels, strict=True)
                if p.get("type") == PropertyType.DATE.value and lbl != default_trig_prop
            ),
            next(
                (lbl for lbl in self._editable_labels if lbl != default_trig_prop),
                self._editable_labels[0] if self._editable_labels else "",
            ),
        )
        ttk.Label(do_box, text="Thuộc tính đích:").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=3)
        self.action_prop_var = tk.StringVar(value=default_action_prop)
        act_prop_cb = ttk.Combobox(
            do_box, textvariable=self.action_prop_var, values=self._editable_labels, state="readonly", width=28
        )
        act_prop_cb.grid(row=1, column=1, sticky="ew", pady=3)
        act_prop_cb.bind("<<ComboboxSelected>>", lambda _e: self._check_loop_warning())

        ttk.Label(do_box, text="Giá trị gán:").grid(row=2, column=0, sticky="w", padx=(0, 8), pady=3)
        self.action_val_var = tk.StringVar(value=_DYNAMIC_VALUE_MAP[0][1])
        ttk.Combobox(
            do_box,
            textvariable=self.action_val_var,
            values=[lbl for _, lbl in _DYNAMIC_VALUE_MAP],
            width=28,
        ).grid(row=2, column=1, sticky="ew", pady=3)

        ttk.Label(do_box, text="Số lần lặp tối đa (1–10):").grid(row=3, column=0, sticky="w", padx=(0, 8), pady=3)
        self.max_depth_var = tk.StringVar(value="3")
        ttk.Entry(do_box, textvariable=self.max_depth_var, width=6).grid(row=3, column=1, sticky="w", pady=3)
        do_box.columnconfigure(1, weight=1)

        self._check_loop_warning()

    def _resolve_prop_id(self, display: str) -> str:
        return self._id_by_label.get(display, display)

    def _check_loop_warning(self) -> bool:
        trig_pid = self._resolve_prop_id(self.trigger_prop_var.get())
        act_pid = self._resolve_prop_id(self.action_prop_var.get())
        trig_type = _to_code(self.trigger_type_var.get(), _TRIGGER_TYPE_MAP)
        act_type = _to_code(self.action_type_var.get(), _ACTION_TYPE_MAP)
        is_self_loop = (
            trig_type == TriggerType.PROPERTY_EDITED.value
            and act_type == ActionType.EDIT_PROPERTY.value
            and bool(trig_pid)
            and trig_pid == act_pid
        )
        is_mutual_loop = any(
            (r.get("trigger_config") or {}).get("property_id") == act_pid
            and any(a.get("property_id") == trig_pid for a in (r.get("actions_config") or []))
            for r in self._existing_rules
        )
        if is_self_loop or is_mutual_loop:
            self.warning_label.configure(
                text="Cảnh báo: Quy tắc có thể tạo vòng lặp tự kích hoạt (hệ thống sẽ tự ngắt khi vượt giới hạn)."
            )
            return True
        self.warning_label.configure(text="")
        return False

    def build_rule(self) -> dict[str, Any]:
        name = self.name_var.get().strip()
        if not name:
            raise ValueError("Tên quy tắc không được để trống.")
        depth = int(self.max_depth_var.get())
        if not (1 <= depth <= 10):
            raise ValueError("Số lần lặp tối đa phải nằm trong khoảng 1..10.")

        trigger_type = _to_code(self.trigger_type_var.get(), _TRIGGER_TYPE_MAP)
        trig_pid = self._resolve_prop_id(self.trigger_prop_var.get())
        trig_op = _to_code(self.trigger_op_var.get(), _TRIGGER_OP_MAP)
        trig_val = _to_code(self.trigger_val_var.get(), _STATUS_GROUP_MAP)

        if trigger_type == TriggerType.PAGE_ADDED.value:
            trigger_config: dict[str, Any] = {}
            if trig_pid and trig_val:
                trigger_config["filter"] = {"property_id": trig_pid, "operator": trig_op, "value": trig_val}
        else:
            if not trig_pid:
                raise ValueError("Vui lòng chọn thuộc tính kích hoạt.")
            trigger_config = {"property_id": trig_pid, "operator": trig_op, "value": trig_val}

        action_type = _to_code(self.action_type_var.get(), _ACTION_TYPE_MAP)
        act_pid = self._resolve_prop_id(self.action_prop_var.get())
        act_val: Any = _to_code(self.action_val_var.get(), _DYNAMIC_VALUE_MAP)
        if action_type == ActionType.EDIT_PROPERTY.value:
            if not act_pid:
                raise ValueError("Vui lòng chọn thuộc tính đích cần cập nhật.")
            actions_config = [{"action": action_type, "property_id": act_pid, "value": act_val}]
        elif action_type == ActionType.ADD_PAGE_TO.value:
            actions_config = [{"action": action_type, "target_database_id": act_val, "properties": {}}]
        else:
            actions_config = [{"action": action_type, "property_id": act_pid, "value": act_val, "page_ids": []}]

        return {
            "name": name,
            "is_active": True,
            "trigger_type": trigger_type,
            "trigger_config": trigger_config,
            "actions_config": actions_config,
            "max_recursion_depth": depth,
        }

    def create(self) -> dict[str, Any] | None:
        self.error_label.configure(text="")
        self._check_loop_warning()
        try:
            payload = self.build_rule()
        except ValueError as exc:
            self.error_label.configure(text=str(exc))
            return None
        self.on_create(payload)
        return payload
