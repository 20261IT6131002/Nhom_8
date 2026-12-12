"""Popover quản lý Schema cột — chủ sở hữu: TV-03 (CMP-03, US-01.1, UC-01.1).

Thêm/sửa/xoá/đổi kiểu thuộc tính; cấu hình nhãn Status theo 3 nhóm. Xoá cột phải hỏi xác nhận mất dữ liệu (E1);
cột Title gốc không có nút xoá. Gọi `ctx.services.schema` rồi phát `Events.SCHEMA_CHANGED`.

Cấu trúc:
- Hàm thuần (`default_config`, `validate_draft`, ...) — không đụng widget, dễ test.
- Các trình chỉnh cấu hình theo kiểu (`_StatusEditor`, `_SelectEditor`, ...) — mỗi lớp có `get_config()`.
- `SchemaPopover` — danh sách cột bên trái, form chỉnh sửa bên phải; mọi lời gọi service chạy ở luồng nền
  (không chặn UI), kết quả được đẩy về luồng Tk qua hàng đợi (xem docs/architecture.md §3).
"""

from __future__ import annotations

import contextlib
import copy
import logging
import queue
import re
import threading
import tkinter as tk
from collections.abc import Callable, Sequence
from dataclasses import asdict
from tkinter import messagebox, ttk
from typing import Any

from ...exceptions import DuplicateError, TaskWorkspaceError, ValidationError
from ...models import PropertyType
from ...utils.ids import new_id
from ..context import UIContext
from ..events import Events
from ..theme import OPTION_COLORS
from .property_cells import STATUS_GROUP_LABELS, STATUS_GROUP_ORDER, resolve_option_color

logger = logging.getLogger(__name__)

ERROR_FG = "#CF222E"
WARNING_FG = "#9A6700"

# Kiểu hiển thị cho người dùng (giữ tên tiếng Anh như tài liệu: Status, Select, Rollup...)
TYPE_LABELS: dict[str, str] = {
    "title": "Title",
    "status": "Status",
    "select": "Select",
    "multi_select": "Multi-select",
    "date": "Date",
    "person": "Person",
    "number": "Number",
    "checkbox": "Checkbox",
    "text": "Text",
    "url": "URL",
    "id": "ID",
    "relation": "Relation",
    "rollup": "Rollup",
    "created_time": "Created time",
    "last_edited_time": "Last edited time",
}
# Kiểu được phép chọn khi thêm/đổi kiểu (Title chỉ có đúng một cột gốc nên không nằm trong danh sách)
CREATABLE_TYPES: tuple[str, ...] = tuple(t for t in TYPE_LABELS if t != "title")

DEFAULT_STATUS_LABELS: dict[str, str] = {"todo": "Chưa làm", "in_progress": "Đang làm", "complete": "Hoàn thành"}
DEFAULT_STATUS_COLORS: dict[str, str] = {"todo": "default", "in_progress": "blue", "complete": "green"}
ROLLUP_FUNCTIONS: tuple[str, ...] = ("count", "percent_checked", "percent_per_group", "sum", "earliest", "latest")
ROLLUP_DISPLAYS: tuple[str, ...] = ("number", "bar", "ring")
RELATION_CARDINALITIES: tuple[str, ...] = ("many_to_many", "one_to_many")

_PREFIX_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,15}$")
_NAME_FIELDS = {"name", "slug", "title"}
_TYPE_FIELDS = {"type", "new_type", "type_"}

# ---------------------------------------------------------------------------------------------------------------------
# Hàm thuần
# ---------------------------------------------------------------------------------------------------------------------


def new_option(label: str, color: str = "default", prefix: str = "opt_") -> dict[str, str]:
    return {"id": f"{prefix}{new_id()[:8]}", "label": label, "color": color}


def default_config(type_name: str) -> dict[str, Any]:
    """Cấu hình mặc định khi vừa chọn một kiểu (khớp `docs/data-contract.md` §2)."""
    if type_name == "status":
        return {
            "groups": {
                g: [new_option(DEFAULT_STATUS_LABELS[g], DEFAULT_STATUS_COLORS[g], "st_")] for g in STATUS_GROUP_ORDER
            }
        }
    if type_name in ("select", "multi_select"):
        return {"options": []}
    if type_name == "date":
        return {"include_time": False, "allow_end_date": True}
    if type_name == "id":
        return {"prefix": "TASK"}
    if type_name == "relation":
        return {"target_database_id": "", "two_way": False, "cardinality": "many_to_many"}
    if type_name == "rollup":
        return {
            "relation_property_id": "", "target_property_id": "", "function": "count", "group": "complete",
            "display": "number",
        }
    return {}


def normalize_config(type_name: str, config: dict[str, Any] | None) -> dict[str, Any]:
    """Bổ sung phần còn thiếu của config đã lưu (vd. Status luôn đủ 3 nhóm) mà không làm mất khoá lạ."""
    cfg = copy.deepcopy(config or {})
    if type_name == "status":
        groups = cfg.get("groups") or {}
        cfg["groups"] = {g: list(groups.get(g) or []) for g in STATUS_GROUP_ORDER}
    elif type_name in ("select", "multi_select"):
        cfg["options"] = list(cfg.get("options") or [])
    return cfg


def validate_config(type_name: str, config: dict[str, Any]) -> str | None:
    """Trả về thông báo lỗi đầu tiên của phần cấu hình, hoặc None nếu hợp lệ."""
    if type_name == "status":
        labels = [
            str(o.get("label", "")).strip()
            for g in STATUS_GROUP_ORDER
            for o in (config.get("groups") or {}).get(g, [])
        ]
        if not labels:
            return "Status cần ít nhất một nhãn."
        return _duplicate_label_message(labels)
    if type_name in ("select", "multi_select"):
        return _duplicate_label_message([str(o.get("label", "")).strip() for o in config.get("options", [])])
    if type_name == "id" and not _PREFIX_RE.match(str(config.get("prefix", "")).strip()):
        return "Tiền tố ID phải bắt đầu bằng chữ cái, chỉ gồm chữ, số, gạch dưới (tối đa 16 ký tự)."
    if type_name == "relation" and not str(config.get("target_database_id", "")).strip():
        return "Hãy chọn database đích cho Relation."
    if type_name == "rollup":
        if not config.get("relation_property_id"):
            return "Hãy chọn thuộc tính Relation cho Rollup."
        if not config.get("target_property_id"):
            return "Hãy chọn thuộc tính cần tổng hợp."
        if config.get("function") not in ROLLUP_FUNCTIONS:
            return "Hàm tổng hợp không hợp lệ."
        if config.get("function") == "percent_per_group" and config.get("group") not in STATUS_GROUP_ORDER:
            return "Hãy chọn nhóm Status cần tính phần trăm."
    return None


def _duplicate_label_message(labels: Sequence[str]) -> str | None:
    seen: set[str] = set()
    for label in labels:
        key = label.casefold()
        if key in seen:
            return f"Nhãn “{label}” bị trùng."
        seen.add(key)
    return None


def validate_draft(name: str, type_name: str, config: dict[str, Any], other_names: Sequence[str]) -> dict[str, str]:
    """Kiểm tra phía UI trước khi gọi service. Trả `{ô: thông báo}` với ô ∈ name | type | config."""
    errors: dict[str, str] = {}
    clean = name.strip()
    if not clean:
        errors["name"] = "Vui lòng nhập tên thuộc tính."
    elif len(clean) > 100:
        errors["name"] = "Tên thuộc tính tối đa 100 ký tự."
    elif clean.casefold() in {n.strip().casefold() for n in other_names}:
        errors["name"] = "Tên thuộc tính đã tồn tại trong database này."
    if type_name not in TYPE_LABELS:
        errors["type"] = "Kiểu thuộc tính không được hỗ trợ."
    else:
        message = validate_config(type_name, config)
        if message:
            errors["config"] = message
    return errors


def slot_for_field(field: str | None) -> str:
    """Ánh xạ `ValidationError.field` sang ô hiển thị lỗi: name | type | config | general."""
    if not field:
        return "general"
    key = field.lower()
    if key in _NAME_FIELDS:
        return "name"
    if key in _TYPE_FIELDS:
        return "type"
    return "config"


def is_protected(prop: dict[str, Any]) -> bool:
    """Cột Title gốc: không được xoá/đổi kiểu (US-01.1 AC1)."""
    return bool(prop.get("is_system")) or prop.get("type") == "title"


def _prop_to_dict(prop: Any) -> dict[str, Any]:
    data = dict(prop) if isinstance(prop, dict) else asdict(prop)
    data["config"] = copy.deepcopy(data.get("config") or {})
    return data


# ---------------------------------------------------------------------------------------------------------------------
# Widget con
# ---------------------------------------------------------------------------------------------------------------------


class _IdCombo(ttk.Combobox):
    """Combobox hiển thị nhãn nhưng giá trị là id. Không có danh sách → cho gõ id trực tiếp."""

    def __init__(self, parent: tk.Misc, items: Sequence[tuple[str, str]], value: str | None = None, width: int = 26):
        self._pairs: list[tuple[str, str]] = list(items)
        self._text = tk.StringVar(master=parent)
        super().__init__(
            parent, textvariable=self._text, values=[label for _, label in self._pairs], width=width,
            state="readonly" if self._pairs else "normal",
        )
        self.set_value(value)

    def set_pairs(self, items: Sequence[tuple[str, str]], value: str | None = None) -> None:
        keep = value if value is not None else self.get_value()
        self._pairs = list(items)
        self.configure(values=[label for _, label in self._pairs], state="readonly" if self._pairs else "normal")
        self.set_value(keep)

    def get_value(self) -> str:
        text = self._text.get()
        for item_id, label in self._pairs:
            if label == text:
                return item_id
        return "" if self._pairs else text.strip()

    def set_value(self, value: str | None) -> None:
        for item_id, label in self._pairs:
            if item_id == value:
                self._text.set(label)
                return
        self._text.set("" if self._pairs else (value or ""))


class _OptionRows(ttk.Frame):
    """Danh sách nhãn: ô nhập tên + màu + nút xoá. Dòng trống bị bỏ khi lấy dữ liệu."""

    def __init__(self, parent: tk.Misc, options: Sequence[dict[str, Any]] | None = None, id_prefix: str = "opt_"):
        super().__init__(parent)
        self._id_prefix = id_prefix
        self._rows: list[dict[str, Any]] = []
        self._list = ttk.Frame(self)
        self._list.pack(fill="x")
        ttk.Button(self, text="+ Thêm nhãn", command=self.add).pack(anchor="w", pady=(2, 0))
        for opt in options or []:
            self.add(str(opt.get("label", "")), str(opt.get("color", "default")), opt.get("id"))

    def add(self, label: str = "", color: str = "default", option_id: str | None = None) -> None:
        color = color if color in OPTION_COLORS else "default"
        frame = ttk.Frame(self._list)
        frame.pack(fill="x", pady=1)
        label_var, color_var = tk.StringVar(master=frame, value=label), tk.StringVar(master=frame, value=color)
        swatch = tk.Label(frame, width=2, background=resolve_option_color(color))
        swatch.pack(side="left", padx=(0, 4))
        ttk.Entry(frame, textvariable=label_var, width=20).pack(side="left", padx=(0, 4))
        combo = ttk.Combobox(frame, textvariable=color_var, values=list(OPTION_COLORS), state="readonly", width=8)
        combo.pack(side="left", padx=(0, 4))
        combo.bind(
            "<<ComboboxSelected>>", lambda _e: swatch.configure(background=resolve_option_color(color_var.get()))
        )
        row = {
            "id": option_id or f"{self._id_prefix}{new_id()[:8]}", "frame": frame, "label": label_var,
            "color": color_var,
        }
        ttk.Button(frame, text="✕", width=2, command=lambda r=row: self.remove(r)).pack(side="left")
        self._rows.append(row)

    def remove(self, row: dict[str, Any]) -> None:
        if row in self._rows:
            self._rows.remove(row)
            row["frame"].destroy()

    def clear(self) -> None:
        for row in list(self._rows):
            self.remove(row)

    def get_options(self) -> list[dict[str, str]]:
        return [
            {"id": r["id"], "label": r["label"].get().strip(), "color": r["color"].get()}
            for r in self._rows
            if r["label"].get().strip()
        ]

    def labels(self) -> list[str]:
        return [o["label"] for o in self.get_options()]


class _ConfigEditor(ttk.Frame):
    """Lớp cha của các trình chỉnh cấu hình. `managed_keys` là khoá do editor quản lý; khoá lạ được giữ nguyên."""

    managed_keys: tuple[str, ...] = ()

    def __init__(self, parent: tk.Misc, config: dict[str, Any]) -> None:
        super().__init__(parent)
        self._extra = {k: copy.deepcopy(v) for k, v in config.items() if k not in self.managed_keys}

    def _merge(self, managed: dict[str, Any]) -> dict[str, Any]:
        return {**self._extra, **managed}

    def get_config(self) -> dict[str, Any]:
        return dict(self._extra)


class _NoConfigEditor(_ConfigEditor):
    def __init__(self, parent: tk.Misc, config: dict[str, Any]) -> None:
        super().__init__(parent, config)
        ttk.Label(self, text="Kiểu này không có cấu hình thêm.", style="Muted.TLabel").pack(anchor="w")


class _StatusEditor(_ConfigEditor):
    """Nhãn Status theo 3 nhóm To-do / In Progress / Complete (US-01.1 AC2)."""

    managed_keys = ("groups",)

    def __init__(self, parent: tk.Misc, config: dict[str, Any]) -> None:
        super().__init__(parent, config)
        groups = normalize_config("status", config)["groups"]
        self.groups: dict[str, _OptionRows] = {}
        for g in STATUS_GROUP_ORDER:
            box = ttk.LabelFrame(self, text=STATUS_GROUP_LABELS[g], padding=6)
            box.pack(fill="x", pady=(0, 6))
            rows = _OptionRows(box, groups[g], id_prefix="st_")
            rows.pack(fill="x")
            self.groups[g] = rows

    def add_label(self, group: str, label: str, color: str = "default") -> None:
        self.groups[group].add(label, color)

    def clear_group(self, group: str) -> None:
        self.groups[group].clear()

    def labels(self, group: str) -> list[str]:
        return self.groups[group].labels()

    def get_config(self) -> dict[str, Any]:
        return self._merge({"groups": {g: self.groups[g].get_options() for g in STATUS_GROUP_ORDER}})


class _SelectEditor(_ConfigEditor):
    managed_keys = ("options",)

    def __init__(self, parent: tk.Misc, config: dict[str, Any]) -> None:
        super().__init__(parent, config)
        self.rows = _OptionRows(self, normalize_config("select", config)["options"])
        self.rows.pack(fill="x")

    def add_label(self, label: str, color: str = "default") -> None:
        self.rows.add(label, color)

    def get_config(self) -> dict[str, Any]:
        return self._merge({"options": self.rows.get_options()})


class _IdEditor(_ConfigEditor):
    managed_keys = ("prefix",)

    def __init__(self, parent: tk.Misc, config: dict[str, Any]) -> None:
        super().__init__(parent, config)
        self.prefix_var = tk.StringVar(master=self, value=str(config.get("prefix", "TASK")))
        ttk.Label(self, text="Tiền tố mã (vd. TASK → TASK-7)").pack(anchor="w")
        ttk.Entry(self, textvariable=self.prefix_var, width=12).pack(anchor="w", pady=(2, 0))

    def get_config(self) -> dict[str, Any]:
        return self._merge({"prefix": self.prefix_var.get().strip().upper()})


class _DateEditor(_ConfigEditor):
    managed_keys = ("allow_end_date", "include_time")

    def __init__(self, parent: tk.Misc, config: dict[str, Any]) -> None:
        super().__init__(parent, config)
        self.end_var = tk.BooleanVar(master=self, value=bool(config.get("allow_end_date", True)))
        self.time_var = tk.BooleanVar(master=self, value=bool(config.get("include_time", False)))
        ttk.Checkbutton(self, text="Cho phép ngày kết thúc (End date)", variable=self.end_var).pack(anchor="w")
        ttk.Checkbutton(self, text="Hiển thị giờ cụ thể", variable=self.time_var).pack(anchor="w")

    def get_config(self) -> dict[str, Any]:
        return self._merge({"include_time": self.time_var.get(), "allow_end_date": self.end_var.get()})


class _NumberEditor(_ConfigEditor):
    managed_keys = ("unit",)

    def __init__(self, parent: tk.Misc, config: dict[str, Any]) -> None:
        super().__init__(parent, config)
        self.unit_var = tk.StringVar(master=self, value=str(config.get("unit") or ""))
        ttk.Label(self, text="Đơn vị hiển thị (tuỳ chọn, vd. h, %, đ)").pack(anchor="w")
        ttk.Entry(self, textvariable=self.unit_var, width=12).pack(anchor="w", pady=(2, 0))

    def get_config(self) -> dict[str, Any]:
        unit = self.unit_var.get().strip()
        return self._merge({"unit": unit} if unit else {})


class _RelationEditor(_ConfigEditor):
    managed_keys = ("target_database_id", "two_way", "cardinality")

    def __init__(self, parent: tk.Misc, config: dict[str, Any], databases: Sequence[tuple[str, str]]) -> None:
        super().__init__(parent, config)
        ttk.Label(self, text="Database đích" + ("" if databases else " (nhập id)")).pack(anchor="w")
        self.target = _IdCombo(self, databases, str(config.get("target_database_id") or ""))
        self.target.pack(anchor="w", pady=(2, 6))
        self.two_way_var = tk.BooleanVar(master=self, value=bool(config.get("two_way", False)))
        ttk.Checkbutton(self, text="Hai chiều (tạo cột đối ứng ở database đích)", variable=self.two_way_var).pack(
            anchor="w"
        )
        ttk.Label(self, text="Số lượng liên kết").pack(anchor="w", pady=(6, 0))
        self.cardinality_var = tk.StringVar(master=self, value=str(config.get("cardinality") or "many_to_many"))
        ttk.Combobox(
            self, textvariable=self.cardinality_var, values=list(RELATION_CARDINALITIES), state="readonly", width=16
        ).pack(anchor="w", pady=(2, 0))

    def get_config(self) -> dict[str, Any]:
        return self._merge(
            {
                "target_database_id": self.target.get_value(),
                "two_way": self.two_way_var.get(),
                "cardinality": self.cardinality_var.get(),
            }
        )


class _RollupEditor(_ConfigEditor):
    managed_keys = ("relation_property_id", "target_property_id", "function", "group", "display")

    def __init__(
        self,
        parent: tk.Misc,
        config: dict[str, Any],
        relation_props: Sequence[dict[str, Any]],
        fetch_properties: Callable[[str, Callable[[list[dict[str, Any]]], None]], None],
    ) -> None:
        super().__init__(parent, config)
        self._relation_props = list(relation_props)
        self._fetch = fetch_properties
        pairs = [(p["id"], p["name"]) for p in self._relation_props]
        if not pairs:
            ttk.Label(
                self, text="Database chưa có thuộc tính Relation — hãy tạo Relation trước.", foreground=WARNING_FG
            ).pack(anchor="w", pady=(0, 4))
        ttk.Label(self, text="Relation").pack(anchor="w")
        self.relation = _IdCombo(self, pairs, str(config.get("relation_property_id") or ""))
        self.relation.pack(anchor="w", pady=(2, 6))
        self.relation.bind("<<ComboboxSelected>>", lambda _e: self._load_targets())
        ttk.Label(self, text="Thuộc tính cần tổng hợp").pack(anchor="w")
        self.target = _IdCombo(self, [], str(config.get("target_property_id") or ""))
        self.target.pack(anchor="w", pady=(2, 6))
        ttk.Label(self, text="Hàm tổng hợp").pack(anchor="w")
        self.function_var = tk.StringVar(master=self, value=str(config.get("function") or "count"))
        func = ttk.Combobox(
            self, textvariable=self.function_var, values=list(ROLLUP_FUNCTIONS), state="readonly", width=20
        )
        func.pack(anchor="w", pady=(2, 6))
        func.bind("<<ComboboxSelected>>", lambda _e: self._sync_group_state())
        ttk.Label(self, text="Nhóm Status (cho percent_per_group)").pack(anchor="w")
        self.group_var = tk.StringVar(master=self, value=str(config.get("group") or "complete"))
        self._group_combo = ttk.Combobox(
            self, textvariable=self.group_var, values=list(STATUS_GROUP_ORDER), state="readonly", width=16
        )
        self._group_combo.pack(anchor="w", pady=(2, 6))
        ttk.Label(self, text="Kiểu hiển thị").pack(anchor="w")
        self.display_var = tk.StringVar(master=self, value=str(config.get("display") or "number"))
        ttk.Combobox(
            self, textvariable=self.display_var, values=list(ROLLUP_DISPLAYS), state="readonly", width=10
        ).pack(anchor="w", pady=(2, 0))
        self._sync_group_state()
        if self.relation.get_value():
            self._load_targets(keep=str(config.get("target_property_id") or ""))

    def _sync_group_state(self) -> None:
        self._group_combo.configure(state="readonly" if self.function_var.get() == "percent_per_group" else "disabled")

    def _load_targets(self, keep: str | None = None) -> None:
        rel = next((p for p in self._relation_props if p["id"] == self.relation.get_value()), None)
        target_db = str(((rel or {}).get("config") or {}).get("target_database_id") or "")
        if not target_db:
            self.target.set_pairs([], "")
            return

        def fill(props: list[dict[str, Any]]) -> None:
            with contextlib.suppress(tk.TclError):
                self.target.set_pairs([(p["id"], p["name"]) for p in props], keep if keep is not None else "")

        self._fetch(target_db, fill)

    def get_config(self) -> dict[str, Any]:
        return self._merge(
            {
                "relation_property_id": self.relation.get_value(),
                "target_property_id": self.target.get_value(),
                "function": self.function_var.get(),
                "group": self.group_var.get(),
                "display": self.display_var.get(),
            }
        )


# ---------------------------------------------------------------------------------------------------------------------
# Popover
# ---------------------------------------------------------------------------------------------------------------------


class SchemaPopover(ttk.Frame):
    """Quản lý schema cột của một Database.

    Tham số tuỳ chọn:
    - `properties`: danh sách cột có sẵn để hiện ngay (dict hoặc `PropertyDefinition`); luôn được làm mới từ service.
    - `databases`: `[{"id", "name"}]` để chọn database đích cho Relation.
    - `hidden_property_ids`, `on_visibility_change(property_id, visible)`, `on_reorder(ordered_ids)`: ẩn–hiện/sắp xếp
      cột là cấu hình của View nên popover chỉ báo qua callback (chưa truyền callback thì các nút này không hiện).
    - `confirm(title, message) -> bool`: thay hộp thoại xác nhận mặc định (dùng khi test).
    """

    task_code = "CMP-03"

    def __init__(
        self,
        parent: tk.Misc,
        ctx: UIContext,
        database_id: str,
        properties: Sequence[Any] | None = None,
        databases: Sequence[dict[str, Any]] | None = None,
        hidden_property_ids: Sequence[str] | None = None,
        on_visibility_change: Callable[[str, bool], None] | None = None,
        on_reorder: Callable[[list[str]], None] | None = None,
        on_close: Callable[[], None] | None = None,
        confirm: Callable[[str, str], bool] | None = None,
    ) -> None:
        super().__init__(parent, padding=10)
        self.ctx, self.database_id = ctx, database_id
        self.databases: list[tuple[str, str]] = [(str(d["id"]), str(d["name"])) for d in databases or []]
        self.hidden: set[str] = set(hidden_property_ids or ())
        self.on_visibility_change, self.on_reorder, self.on_close = on_visibility_change, on_reorder, on_close
        self._confirm_fn = confirm

        self._props: list[dict[str, Any]] = sorted(
            (_prop_to_dict(p) for p in properties or []), key=lambda p: p.get("position", 0)
        )
        self._selected_id: str | None = None
        self._creating = False
        self._suppress_select = False
        self._pending = 0
        self._destroyed = False
        self._target_cache: dict[str, list[dict[str, Any]]] = {}
        self._threads: list[threading.Thread] = []
        self._lock = threading.Lock()
        self._ui_queue: queue.SimpleQueue[Callable[[], None]] = queue.SimpleQueue()
        self._poll_timer: str | None = None

        self.status_var = tk.StringVar(master=self, value="")
        self.name_var = tk.StringVar(master=self)
        self.type_var = tk.StringVar(master=self)
        self.config_editor: _ConfigEditor | None = None
        self.config_frame: ttk.LabelFrame | None = None
        self._error_vars: dict[str, tk.StringVar] = {}
        self._btn_save: ttk.Button | None = None
        self._btn_delete: ttk.Button | None = None
        self._type_combo: ttk.Combobox | None = None
        self._type_warning_var = tk.StringVar(master=self)
        self._original: dict[str, Any] | None = None

        self._build()
        self.bind("<Destroy>", self._on_destroy)
        self._schedule_queue_poll()
        self._render_list()
        self._show_placeholder()
        self.reload()

    # ------------------------------------------------------------------ luồng nền
    def _on_destroy(self, event: tk.Event) -> None:
        if event.widget is self:
            self._destroyed = True
            if self._poll_timer:
                with contextlib.suppress(tk.TclError):
                    self.after_cancel(self._poll_timer)
                self._poll_timer = None

    def _schedule_queue_poll(self) -> None:
        if self._destroyed:
            return
        self._drain_ui_queue()
        with contextlib.suppress(tk.TclError):
            self._poll_timer = self.after(30, self._schedule_queue_poll)

    def _drain_ui_queue(self) -> None:
        while True:
            try:
                fn = self._ui_queue.get_nowait()
            except queue.Empty:
                break
            if not self._destroyed:
                fn()

    def _run(
        self,
        work: Callable[[], Any],
        on_success: Callable[[Any], None] | None = None,
        on_error: Callable[[Exception], None] | None = None,
    ) -> None:
        """Chạy `work` ngoài luồng UI; `on_success`/`on_error` luôn chạy lại trên luồng UI."""
        self._pending += 1
        self._refresh_buttons()

        def worker() -> None:
            try:
                result = work()
            except Exception as exc:
                self._ui_queue.put(lambda e=exc: self._finish(None, e, on_success, on_error))
                return
            self._ui_queue.put(lambda r=result: self._finish(r, None, on_success, on_error))

        thread = threading.Thread(target=worker, daemon=True)
        with self._lock:
            self._threads = [t for t in self._threads if t.is_alive()]
            self._threads.append(thread)
        thread.start()

    def _finish(
        self,
        result: Any,
        exc: Exception | None,
        on_success: Callable[[Any], None] | None,
        on_error: Callable[[Exception], None] | None,
    ) -> None:
        self._pending = max(0, self._pending - 1)
        self._refresh_buttons()
        if exc is not None:
            (on_error or self._show_exception)(exc)
        elif on_success is not None:
            on_success(result)

    def wait_idle(self, timeout: float = 2.0) -> None:
        """Đợi các thao tác nền xong rồi xử lý kết quả của chúng (dùng trong test / khi đóng cửa sổ)."""
        for _ in range(6):
            with self._lock:
                threads = list(self._threads)
            for t in threads:
                t.join(timeout=timeout)
            self._drain_ui_queue()
            if self._pending == 0 and self._ui_queue.empty():
                break

    # ------------------------------------------------------------------ dựng giao diện
    def _build(self) -> None:
        header = ttk.Frame(self)
        header.pack(fill="x", pady=(0, 8))
        ttk.Label(header, text="Thuộc tính", font=("TkDefaultFont", 11, "bold")).pack(side="left")
        if self.on_close is not None:
            ttk.Button(header, text="✕", width=3, command=self.on_close).pack(side="right")
        ttk.Label(header, textvariable=self.status_var, style="Muted.TLabel").pack(side="right", padx=8)

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True)
        left = ttk.Frame(body)
        left.pack(side="left", fill="y", padx=(0, 12))
        self.right = ttk.Frame(body)
        self.right.pack(side="left", fill="both", expand=True)

        self.tree = ttk.Treeview(left, columns=("vis", "name", "type"), show="headings", height=12, selectmode="browse")
        self.tree.heading("vis", text="")
        self.tree.heading("name", text="Tên")
        self.tree.heading("type", text="Kiểu")
        self.tree.column("vis", width=28, anchor="center", stretch=False)
        self.tree.column("name", width=140)
        self.tree.column("type", width=90)
        self.tree.pack(fill="y", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)

        tools = ttk.Frame(left)
        tools.pack(fill="x", pady=(6, 0))
        ttk.Button(tools, text="+ Thuộc tính mới", command=self.start_new).pack(side="left")
        if self.on_reorder is not None:
            ttk.Button(tools, text="▼", width=3, command=lambda: self.move_selected(1)).pack(side="right")
            ttk.Button(tools, text="▲", width=3, command=lambda: self.move_selected(-1)).pack(side="right")
        if self.on_visibility_change is not None:
            ttk.Button(left, text="Ẩn / hiện cột", command=self.toggle_visibility).pack(fill="x", pady=(4, 0))

    def _render_list(self) -> None:
        self._suppress_select = True
        try:
            self.tree.delete(*self.tree.get_children())
            for prop in self._props:
                visible = "" if prop["id"] in self.hidden else "✓"
                name = ("🔒 " if is_protected(prop) else "") + prop["name"]
                self.tree.insert(
                    "", "end", iid=prop["id"], values=(visible, name, TYPE_LABELS.get(prop["type"], prop["type"]))
                )
            if self._selected_id and self.tree.exists(self._selected_id):
                self.tree.selection_set(self._selected_id)
        finally:
            self._suppress_select = False

    def _clear_right(self) -> None:
        for child in self.right.winfo_children():
            child.destroy()
        self.config_editor = None
        self.config_frame = None
        self._error_vars = {}
        self._btn_save = self._btn_delete = self._type_combo = None

    def _show_placeholder(self) -> None:
        self._clear_right()
        self._original = None
        self._creating = False
        ttk.Label(
            self.right, text="Chọn một thuộc tính để chỉnh sửa hoặc bấm “+ Thuộc tính mới”.", style="Muted.TLabel"
        ).pack(anchor="nw", pady=8)

    def _error_label(self, parent: tk.Misc, slot: str) -> ttk.Label:
        var = tk.StringVar(master=parent)
        self._error_vars[slot] = var
        return ttk.Label(parent, textvariable=var, foreground=ERROR_FG, wraplength=380, justify="left")

    def _open_editor(self, prop: dict[str, Any] | None) -> None:
        """Dựng form cho cột `prop` (None = cột mới)."""
        self._clear_right()
        self._original = copy.deepcopy(prop) if prop else None
        self._creating = prop is None
        protected = prop is not None and is_protected(prop)
        type_name = prop["type"] if prop else "text"

        # Nhóm nút ghim ở đáy để luôn thấy được dù form Status khá cao
        actions = ttk.Frame(self.right)
        actions.pack(side="bottom", fill="x", pady=(10, 0))

        ttk.Label(self.right, text="Tên thuộc tính").pack(anchor="w")
        self.name_var.set(prop["name"] if prop else "")
        ttk.Entry(self.right, textvariable=self.name_var, width=34).pack(anchor="w", pady=(2, 0))
        self._error_label(self.right, "name").pack(anchor="w")

        ttk.Label(self.right, text="Kiểu").pack(anchor="w", pady=(8, 0))
        values = [TYPE_LABELS["title"]] if type_name == "title" else [TYPE_LABELS[t] for t in CREATABLE_TYPES]
        self.type_var.set(TYPE_LABELS.get(type_name, type_name))
        self._type_combo = ttk.Combobox(
            self.right, textvariable=self.type_var, values=values, width=22,
            state="disabled" if protected else "readonly",
        )
        self._type_combo.pack(anchor="w", pady=(2, 0))
        self._type_combo.bind("<<ComboboxSelected>>", lambda _e: self._on_type_selected())
        self._type_warning_var.set("")
        ttk.Label(
            self.right, textvariable=self._type_warning_var, foreground=WARNING_FG, wraplength=380, justify="left"
        ).pack(anchor="w")
        self._error_label(self.right, "type").pack(anchor="w")
        if protected:
            ttk.Label(
                self.right, text="Cột Title gốc không thể xoá hoặc đổi kiểu.", style="Muted.TLabel"
            ).pack(anchor="w", pady=(2, 0))

        self.config_frame = ttk.LabelFrame(self.right, text="Cấu hình", padding=8)
        self.config_frame.pack(fill="x", pady=(8, 0))
        self._build_config_editor(type_name, normalize_config(type_name, prop["config"]) if prop else None)
        self._error_label(self.right, "config").pack(anchor="w")
        self._error_label(self.right, "general").pack(anchor="w", pady=(4, 0))

        self._btn_save = ttk.Button(
            actions, text="Thêm thuộc tính" if self._creating else "Lưu thay đổi", command=self.save
        )
        self._btn_save.pack(side="left")
        if not self._creating:
            self._btn_delete = ttk.Button(actions, text="Xoá thuộc tính", command=self.delete_selected)
            self._btn_delete.pack(side="right")
        self._refresh_buttons()

    def _build_config_editor(self, type_name: str, config: dict[str, Any] | None) -> None:
        assert self.config_frame is not None
        for child in self.config_frame.winfo_children():
            child.destroy()
        cfg = config if config is not None else default_config(type_name)
        parent = self.config_frame
        if type_name == "status":
            editor: _ConfigEditor = _StatusEditor(parent, cfg)
        elif type_name in ("select", "multi_select"):
            editor = _SelectEditor(parent, cfg)
        elif type_name == "id":
            editor = _IdEditor(parent, cfg)
        elif type_name == "date":
            editor = _DateEditor(parent, cfg)
        elif type_name == "number":
            editor = _NumberEditor(parent, cfg)
        elif type_name == "relation":
            editor = _RelationEditor(parent, cfg, self.databases)
        elif type_name == "rollup":
            relations = [p for p in self._props if p["type"] == "relation" and p["id"] != self._selected_id]
            editor = _RollupEditor(parent, cfg, relations, self._fetch_properties)
        else:
            editor = _NoConfigEditor(parent, cfg)
        editor.pack(fill="x")
        self.config_editor = editor

    def _fetch_properties(self, database_id: str, callback: Callable[[list[dict[str, Any]]], None]) -> None:
        """Lấy cột của database đích (cho Rollup), có cache; chạy nền nếu không phải database hiện tại."""
        if database_id == self.database_id:
            callback(list(self._props))
            return
        if database_id in self._target_cache:
            callback(self._target_cache[database_id])
            return

        def ok(props: list[Any]) -> None:
            data = [_prop_to_dict(p) for p in props]
            self._target_cache[database_id] = data
            callback(data)

        self._run(
            lambda: self.ctx.services.schema.list_properties(database_id),
            ok,
            lambda _exc: self.status_var.set("Không tải được thuộc tính của database đích."),
        )

    # ------------------------------------------------------------------ chọn / đổi kiểu
    def _find(self, property_id: str | None) -> dict[str, Any] | None:
        return next((p for p in self._props if p["id"] == property_id), None)

    def selected(self) -> dict[str, Any] | None:
        return self._find(self._selected_id)

    def _on_tree_select(self, _event: object = None) -> None:
        if self._suppress_select:
            return
        sel = self.tree.selection()
        if not sel:
            return
        # `<<TreeviewSelect>>` là sự kiện ảo được gửi trễ: bỏ qua nếu form của đúng cột này đang mở,
        # nếu không form sẽ bị dựng lại liên tục và mất chữ người dùng đang gõ.
        if self._original is not None and self._original.get("id") == sel[0] and self._selected_id == sel[0]:
            return
        self.select(sel[0])

    def select(self, property_id: str) -> None:
        prop = self._find(property_id)
        if prop is None:
            return
        self._selected_id = property_id
        self._suppress_select = True
        try:
            if self.tree.exists(property_id):
                self.tree.selection_set(property_id)
        finally:
            self._suppress_select = False
        self._open_editor(prop)

    def start_new(self) -> None:
        self._selected_id = None
        self._suppress_select = True
        try:
            self.tree.selection_remove(*self.tree.selection())
        finally:
            self._suppress_select = False
        self._open_editor(None)

    def set_name(self, name: str) -> None:
        self.name_var.set(name)

    def set_type(self, type_name: str) -> None:
        """Chọn kiểu (như khi người dùng chọn trong combobox)."""
        self.type_var.set(TYPE_LABELS[type_name])
        self._on_type_selected()

    def current_type(self) -> str:
        label = self.type_var.get()
        for type_name, text in TYPE_LABELS.items():
            if text == label:
                return type_name
        return label

    def _on_type_selected(self) -> None:
        type_name = self.current_type()
        original = self._original
        if original is not None and type_name == original["type"]:
            self._type_warning_var.set("")
            self._build_config_editor(type_name, normalize_config(type_name, original["config"]))
            return
        if original is not None:
            self._type_warning_var.set(
                "Đổi kiểu sẽ ánh xạ lại giá trị hiện có; giá trị không tương thích có thể bị mất."
            )
        self._build_config_editor(type_name, None)
        self._clear_error("config")

    # ------------------------------------------------------------------ lỗi
    def errors(self) -> dict[str, str]:
        """Các lỗi đang hiển thị, theo ô: name | type | config | general."""
        return {slot: var.get() for slot, var in self._error_vars.items() if var.get()}

    def _set_error(self, slot: str, message: str) -> None:
        var = self._error_vars.get(slot)
        if var is None:
            self.status_var.set(message)
        else:
            var.set(message)

    def _clear_error(self, slot: str | None = None) -> None:
        for key, var in self._error_vars.items():
            if slot is None or key == slot:
                var.set("")

    def _show_exception(self, exc: Exception) -> None:
        if isinstance(exc, NotImplementedError):
            slot, message = "general", "Dịch vụ Schema chưa sẵn sàng (API-02)."
        elif isinstance(exc, ValidationError):
            slot, message = slot_for_field(exc.field), str(exc)
        elif isinstance(exc, DuplicateError):
            slot, message = "name", str(exc)
        elif isinstance(exc, TaskWorkspaceError):
            slot, message = "general", str(exc)
        else:
            logger.error("Lỗi không mong đợi khi thao tác schema", exc_info=exc)
            slot, message = "general", "Không thể hoàn tất thao tác. Vui lòng thử lại."
        self.status_var.set("")
        self._set_error(slot, message)

    # ------------------------------------------------------------------ nút bấm
    def _refresh_buttons(self) -> None:
        busy = self._pending > 0
        with contextlib.suppress(tk.TclError):
            if self._btn_save is not None:
                self._btn_save.configure(state="disabled" if busy else "normal")
            if self._btn_delete is not None:
                prop = self.selected()
                locked = busy or (prop is not None and is_protected(prop))
                self._btn_delete.configure(state="disabled" if locked else "normal")

    def _confirm(self, title: str, message: str) -> bool:
        if self._confirm_fn is not None:
            return bool(self._confirm_fn(title, message))
        return bool(messagebox.askokcancel(title, message, icon="warning", parent=self))

    def _publish_changed(self) -> None:
        self.ctx.bus.publish(Events.SCHEMA_CHANGED, database_id=self.database_id)

    # ------------------------------------------------------------------ thao tác dữ liệu
    def reload(self, select_id: str | None = None, then: Callable[[], None] | None = None) -> None:
        """Nạp lại danh sách cột từ `ctx.services.schema` (chạy nền); `then` chạy sau khi danh sách đã vẽ lại."""

        def ok(props: list[Any]) -> None:
            self._props = sorted((_prop_to_dict(p) for p in props), key=lambda p: p.get("position", 0))
            if select_id is not None:
                self._selected_id = select_id
            if self._selected_id and self._find(self._selected_id) is None:
                self._selected_id = None
            self._render_list()
            if then is not None:
                then()

        def failed(exc: Exception) -> None:
            if isinstance(exc, NotImplementedError):
                self.status_var.set("Dịch vụ Schema chưa sẵn sàng (API-02) — dùng dữ liệu cung cấp sẵn.")
            else:
                self.status_var.set("Không tải được danh sách thuộc tính.")

        self._run(lambda: self.ctx.services.schema.list_properties(self.database_id), ok, failed)

    def save(self) -> None:
        """Thêm cột mới hoặc lưu thay đổi tên/kiểu/cấu hình của cột đang chọn."""
        if self._pending or self.config_editor is None:
            return
        self._clear_error()
        name = self.name_var.get().strip()
        type_name = self.current_type()
        config = self.config_editor.get_config()
        own_id = None if self._creating else self._selected_id
        others = [p["name"] for p in self._props if p["id"] != own_id]
        errors = validate_draft(name, type_name, config, others)
        if errors:
            for slot, message in errors.items():
                self._set_error(slot, message)
            return

        schema = self.ctx.services.schema
        if self._creating:
            self.status_var.set("Đang lưu…")
            self._run(
                lambda: schema.add_property(self.database_id, name, PropertyType(type_name), config), self._after_save
            )
            return

        original = self._original or {}
        pid = str(original["id"])
        old_type = str(original.get("type"))
        type_changed = type_name != old_type
        unchanged = name == original.get("name") and config == normalize_config(type_name, original.get("config"))
        if not type_changed and unchanged:
            self.status_var.set("Không có thay đổi để lưu.")
            return
        if type_changed:
            message = (
                f"Đổi kiểu “{original.get('name')}” từ {TYPE_LABELS.get(old_type, old_type)} "
                f"sang {TYPE_LABELS[type_name]}?\n\nGiá trị hiện có sẽ được ánh xạ sang kiểu mới; "
                "giá trị không tương thích có thể bị mất."
            )
            if not self._confirm("Đổi kiểu thuộc tính", message):
                return

        def work() -> Any:
            if type_changed:
                schema.change_type(pid, PropertyType(type_name))
            return schema.update_property(pid, name=name, config=config)

        self.status_var.set("Đang lưu…")
        self._run(work, self._after_save)

    def _after_save(self, result: Any) -> None:
        saved_id = None
        if result is not None:
            with contextlib.suppress(Exception):
                saved_id = _prop_to_dict(result)["id"]
        saved_id = saved_id or self._selected_id
        self.status_var.set("Đã lưu")
        self._publish_changed()
        self._creating = False

        def reopen() -> None:
            if saved_id and self._find(saved_id) is not None:
                self.select(saved_id)
            else:
                self._show_placeholder()

        self.reload(select_id=saved_id, then=reopen)

    def delete_selected(self) -> None:
        """Xoá cột đang chọn sau khi người dùng xác nhận mất dữ liệu vĩnh viễn (UC-01.1 E1)."""
        prop = self.selected()
        if prop is None or self._pending:
            return
        self._clear_error()
        if is_protected(prop):
            self._set_error("general", "Cột Title gốc không thể xoá hoặc đổi kiểu.")
            return
        message = (
            f"Xoá thuộc tính “{prop['name']}”?\n\nToàn bộ giá trị của cột này trong mọi bản ghi sẽ bị mất "
            "vĩnh viễn và không thể khôi phục."
        )
        if not self._confirm("Xoá thuộc tính", message):
            return
        pid = prop["id"]

        def done(_result: Any) -> None:
            self.status_var.set("Đã xoá thuộc tính")
            self._selected_id = None
            self._props = [p for p in self._props if p["id"] != pid]
            self._render_list()
            self._show_placeholder()
            self._publish_changed()
            self.reload()

        self.status_var.set("Đang xoá…")
        self._run(lambda: self.ctx.services.schema.delete_property(pid), done)

    # ------------------------------------------------------------------ sắp xếp / ẩn–hiện
    def move_selected(self, delta: int) -> None:
        pid = self._selected_id
        idx = next((i for i, p in enumerate(self._props) if p["id"] == pid), None)
        if idx is None:
            return
        new_idx = idx + delta
        if not 0 <= new_idx < len(self._props):
            return
        self._props[idx], self._props[new_idx] = self._props[new_idx], self._props[idx]
        for i, prop in enumerate(self._props):
            prop["position"] = i
        self._render_list()
        if self.on_reorder is not None:
            self.on_reorder([p["id"] for p in self._props])

    def toggle_visibility(self) -> None:
        prop = self.selected()
        if prop is None:
            self.status_var.set("Hãy chọn một cột trước.")
            return
        if is_protected(prop):
            self.status_var.set("Cột Title luôn hiển thị.")
            return
        visible = prop["id"] in self.hidden
        if visible:
            self.hidden.discard(prop["id"])
        else:
            self.hidden.add(prop["id"])
        self._render_list()
        if self.on_visibility_change is not None:
            self.on_visibility_change(prop["id"], visible)


def show_popover(anchor: tk.Widget, ctx: UIContext, database_id: str, **kwargs: Any) -> tk.Toplevel:
    """Mở `SchemaPopover` trong cửa sổ nhỏ ngay dưới `anchor` (vd. nút “+” ở cột cuối hoặc menu Properties)."""
    win = tk.Toplevel(anchor)
    win.title("Thuộc tính")
    win.transient(anchor.winfo_toplevel())
    win.geometry(f"+{anchor.winfo_rootx()}+{anchor.winfo_rooty() + anchor.winfo_height()}")
    popover = SchemaPopover(win, ctx, database_id, on_close=win.destroy, **kwargs)
    popover.pack(fill="both", expand=True)
    win.bind("<Escape>", lambda _e: win.destroy())
    return win


def _run_demo() -> None:  # pragma: no cover - chạy tay: python -m task_workspace.ui.components.schema_popover
    from types import SimpleNamespace

    from ...exceptions import SchemaError
    from ...models import PropertyDefinition
    from ..events import EventBus
    from ..theme import apply_theme

    class DemoSchema:
        """Service giả trong bộ nhớ để chạy thử khi API-02 chưa xong."""

        def __init__(self) -> None:
            def prop(pid: str, name: str, type_: str, pos: int, system: bool = False) -> PropertyDefinition:
                return PropertyDefinition(
                    pid, "db-demo", name, pid, type_, is_system=system, position=pos, config=default_config(type_)
                )

            self.props = [
                prop("p-title", "Tên", "title", 0, True),
                prop("p-status", "Trạng thái", "status", 1),
                prop("p-due", "Hạn", "date", 2),
            ]

        def list_properties(self, database_id: str) -> list[PropertyDefinition]:
            return list(self.props)

        def add_property(self, database_id, name, type_, config=None):
            prop = PropertyDefinition(
                new_id(), database_id, name, name.lower().replace(" ", "_"), type_.value,
                position=len(self.props), config=config or {},
            )
            self.props.append(prop)
            return prop

        def update_property(self, property_id, name=None, config=None):
            prop = next(p for p in self.props if p.id == property_id)
            prop.name = name or prop.name
            prop.config = config if config is not None else prop.config
            return prop

        def change_type(self, property_id, new_type):
            prop = next(p for p in self.props if p.id == property_id)
            if prop.is_system:
                raise SchemaError("Cột Title gốc không thể đổi kiểu.")
            prop.type, prop.config = new_type.value, default_config(new_type.value)
            return prop

        def delete_property(self, property_id):
            prop = next(p for p in self.props if p.id == property_id)
            if prop.is_system:
                raise SchemaError("Cột Title gốc không thể xoá.")
            self.props.remove(prop)

    root = tk.Tk()
    root.title("Demo — Schema popover (CMP-03)")
    apply_theme(root)
    bus = EventBus()
    bus.subscribe(Events.SCHEMA_CHANGED, lambda database_id: print("SCHEMA_CHANGED", database_id))
    ctx = UIContext(services=SimpleNamespace(schema=DemoSchema()), bus=bus)  # type: ignore[arg-type]
    SchemaPopover(
        root, ctx, "db-demo",
        on_reorder=lambda ids: print("reorder", ids),
        on_visibility_change=lambda pid, visible: print("visible", pid, visible),
    ).pack(fill="both", expand=True)
    root.mainloop()


if __name__ == "__main__":
    _run_demo()
