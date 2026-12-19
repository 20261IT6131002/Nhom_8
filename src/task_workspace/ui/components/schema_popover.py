"""Popover quản lý Schema cột"""

from __future__ import annotations

import logging
import tkinter as tk
from collections.abc import Callable
from tkinter import messagebox, ttk
from typing import Any

from ...exceptions import SchemaError, TaskWorkspaceError, ValidationError
from ...models import PropertyType
from ...utils.ids import new_id
from ..context import UIContext
from ..events import Events

logger = logging.getLogger(__name__)

CREATABLE_TYPES: list[str] = [
    PropertyType.STATUS.value,
    PropertyType.SELECT.value,
    PropertyType.MULTI_SELECT.value,
    PropertyType.DATE.value,
    PropertyType.PERSON.value,
    PropertyType.NUMBER.value,
    PropertyType.CHECKBOX.value,
    PropertyType.TEXT.value,
    PropertyType.URL.value,
    PropertyType.ID.value,
    PropertyType.RELATION.value,
    PropertyType.ROLLUP.value,
]

_TYPE_TO_LABEL: dict[str, str] = {
    PropertyType.TITLE.value: "Tiêu đề",
    PropertyType.STATUS.value: "Trạng thái",
    PropertyType.SELECT.value: "Chọn một",
    PropertyType.MULTI_SELECT.value: "Chọn nhiều (Thẻ)",
    PropertyType.DATE.value: "Ngày & Giờ",
    PropertyType.PERSON.value: "Người phụ trách",
    PropertyType.NUMBER.value: "Số",
    PropertyType.CHECKBOX.value: "Hộp kiểm",
    PropertyType.TEXT.value: "Văn bản",
    PropertyType.URL.value: "Liên kết URL",
    PropertyType.ID.value: "Mã tự tăng",
    PropertyType.RELATION.value: "Liên kết sổ",
    PropertyType.ROLLUP.value: "Tổng hợp tiến độ",
    PropertyType.CREATED_TIME.value: "Ngày tạo",
    PropertyType.LAST_EDITED_TIME.value: "Cập nhật gần nhất",
}
_LABEL_TO_TYPE: dict[str, str] = {v: k for k, v in _TYPE_TO_LABEL.items()}
_CREATABLE_LABELS: list[str] = [_TYPE_TO_LABEL[t] for t in CREATABLE_TYPES]


def build_status_config_from_inputs(todo_csv: str, in_progress_csv: str, complete_csv: str) -> dict[str, Any]:
    """Dựng cấu hình Status đủ 3 nhóm từ chuỗi nhãn phân cách bằng dấu phẩy."""

    def _make_opts(raw: str, prefix: str, default_label: str, color: str) -> list[dict[str, str]]:
        labels = [s.strip() for s in raw.split(",") if s.strip()] or [default_label]
        return [{"id": f"{prefix}_{i}", "label": lbl, "color": color} for i, lbl in enumerate(labels, start=1)]

    todo = _make_opts(todo_csv, "st_todo", "Chưa làm", "default")
    in_prog = _make_opts(in_progress_csv, "st_prog", "Đang làm", "blue")
    done = _make_opts(complete_csv, "st_done", "Hoàn thành", "green")
    return {
        "groups": {"todo": todo, "in_progress": in_prog, "complete": done},
        "default_option_id": todo[0]["id"],
    }


class SchemaPopover(ttk.Frame):
    task_code = "CMP-03"

    def __init__(
        self,
        parent: tk.Misc,
        ctx: UIContext,
        database_id: str,
        *,
        properties: list[dict[str, Any]] | None = None,
        on_changed: Callable[[list[dict[str, Any]]], None] | None = None,
    ) -> None:
        super().__init__(parent, padding=12)
        self.ctx = ctx
        self.database_id = database_id
        self._on_changed = on_changed
        self._local_mode = properties is not None
        self._properties: list[dict[str, Any]] = [dict(p) for p in (properties or [])]

        if not self._local_mode:
            self._reload_from_service()

        ttk.Label(self, text="Quản lý thuộc tính", font=("Segoe UI", 11, "bold")).pack(
            anchor="w", pady=(0, 8)
        )
        self.error_label = ttk.Label(self, text="", foreground="#DC2626")
        self.error_label.pack(anchor="w")

        list_wrap = ttk.Frame(self)
        list_wrap.pack(fill="both", expand=True, pady=(4, 8))
        list_wrap.columnconfigure(0, weight=1)
        list_wrap.rowconfigure(0, weight=1)
        bg_color = ttk.Style(self).lookup("TFrame", "background") or "#FFFFFF"
        self._list_canvas = tk.Canvas(list_wrap, highlightthickness=0, background=bg_color, height=210)
        list_vsb = ttk.Scrollbar(list_wrap, orient="vertical", command=self._list_canvas.yview)
        self._list_canvas.configure(yscrollcommand=list_vsb.set)
        self._list_canvas.grid(row=0, column=0, sticky="nsew")
        list_vsb.grid(row=0, column=1, sticky="ns")
        self.list_frame = ttk.Frame(self._list_canvas)
        self._list_win = self._list_canvas.create_window((0, 0), window=self.list_frame, anchor="nw")
        self.list_frame.bind(
            "<Configure>",
            lambda _e: self._list_canvas.configure(scrollregion=self._list_canvas.bbox("all")),
        )
        self._list_canvas.bind(
            "<Configure>",
            lambda e: self._list_canvas.itemconfigure(self._list_win, width=e.width),
        )
        self._list_canvas.bind(
            "<MouseWheel>",
            lambda e: self._list_canvas.yview_scroll(int(-e.delta / 120), "units") if e.delta else None,
        )

        ttk.Separator(self, orient="horizontal").pack(fill="x", pady=6)
        ttk.Label(self, text="Thêm thuộc tính mới", font=("Segoe UI", 10, "bold")).pack(anchor="w")

        form = ttk.Frame(self)
        form.pack(fill="x", pady=(4, 0))
        ttk.Label(form, text="Tên cột:").grid(row=0, column=0, sticky="w", padx=(0, 6), pady=2)
        self.new_name_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.new_name_var).grid(row=0, column=1, sticky="ew", pady=2)

        ttk.Label(form, text="Kiểu dữ liệu:").grid(row=1, column=0, sticky="w", padx=(0, 6), pady=2)
        self.new_type_var = tk.StringVar(value=_TYPE_TO_LABEL[PropertyType.SELECT.value])
        type_box = ttk.Combobox(form, textvariable=self.new_type_var, values=_CREATABLE_LABELS, state="readonly")
        type_box.grid(row=1, column=1, sticky="ew", pady=2)
        type_box.bind("<<ComboboxSelected>>", lambda _e: self._toggle_extra_fields())

        self.extra_frame = ttk.Frame(form)
        self.extra_frame.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(4, 4))
        self.options_var = tk.StringVar(value="Cao, Trung bình, Thấp")
        self.todo_var = tk.StringVar(value="Chưa làm")
        self.in_progress_var = tk.StringVar(value="Đang làm, Chờ duyệt")
        self.complete_var = tk.StringVar(value="Hoàn thành")

        ttk.Button(form, text="+ Thêm thuộc tính", style="Accent.TButton", command=self.add_property).grid(
            row=3, column=0, columnspan=2, sticky="e", pady=(6, 0)
        )
        form.columnconfigure(1, weight=1)

        self._toggle_extra_fields()
        self._render_list()

    def _reload_from_service(self) -> None:
        try:
            defs = self.ctx.services.schema.list_properties(self.database_id)
            self._properties = [
                {
                    "id": d.id,
                    "name": d.name,
                    "type": d.type,
                    "is_system": d.is_system,
                    "config": d.config,
                    "position": d.position,
                }
                for d in defs
            ]
        except Exception as exc:
            logger.debug("Không tải được schema từ service: %s", exc)

    def _resolve_type(self, raw: str) -> str:
        return _LABEL_TO_TYPE.get(raw.strip(), raw.strip())

    def _toggle_extra_fields(self) -> None:
        for child in self.extra_frame.winfo_children():
            child.destroy()
        ptype = self._resolve_type(self.new_type_var.get())
        if ptype == PropertyType.STATUS.value:
            ttk.Label(self.extra_frame, text="Chưa làm:").grid(row=0, column=0, sticky="w")
            ttk.Entry(self.extra_frame, textvariable=self.todo_var).grid(row=0, column=1, sticky="ew")
            ttk.Label(self.extra_frame, text="Đang làm:").grid(row=1, column=0, sticky="w")
            ttk.Entry(self.extra_frame, textvariable=self.in_progress_var).grid(row=1, column=1, sticky="ew")
            ttk.Label(self.extra_frame, text="Hoàn thành:").grid(row=2, column=0, sticky="w")
            ttk.Entry(self.extra_frame, textvariable=self.complete_var).grid(row=2, column=1, sticky="ew")
            self.extra_frame.columnconfigure(1, weight=1)
        elif ptype in (PropertyType.SELECT.value, PropertyType.MULTI_SELECT.value):
            ttk.Label(self.extra_frame, text="Các nhãn (cách bằng dấu phẩy):").grid(row=0, column=0, sticky="w")
            ttk.Entry(self.extra_frame, textvariable=self.options_var).grid(row=0, column=1, sticky="ew")
            self.extra_frame.columnconfigure(1, weight=1)

    def _build_new_config(self, ptype: str) -> dict[str, Any]:
        if ptype == PropertyType.STATUS.value:
            return build_status_config_from_inputs(
                self.todo_var.get(), self.in_progress_var.get(), self.complete_var.get()
            )
        if ptype in (PropertyType.SELECT.value, PropertyType.MULTI_SELECT.value):
            labels = [s.strip() for s in self.options_var.get().split(",") if s.strip()]
            return {
                "options": [
                    {"id": f"opt_{i}", "label": lbl, "color": "blue"} for i, lbl in enumerate(labels, start=1)
                ]
            }
        if ptype == PropertyType.DATE.value:
            return {"include_time": False, "allow_end_date": True}
        return {}

    def add_property(self) -> dict[str, Any] | None:
        self.error_label.configure(text="")
        name = self.new_name_var.get().strip()
        ptype = self._resolve_type(self.new_type_var.get())
        if not name:
            self.error_label.configure(text="Tên thuộc tính không được để trống.")
            return None
        cfg = self._build_new_config(ptype)

        if self._local_mode:
            prop = {
                "id": new_id(),
                "name": name,
                "type": ptype,
                "is_system": False,
                "config": cfg,
                "position": len(self._properties) + 1,
            }
            self._properties.append(prop)
        else:
            try:
                created = self.ctx.services.schema.add_property(self.database_id, name, PropertyType(ptype), cfg)
                prop = {
                    "id": created.id,
                    "name": created.name,
                    "type": created.type,
                    "is_system": created.is_system,
                    "config": created.config,
                    "position": created.position,
                }
                self._reload_from_service()
            except (SchemaError, ValidationError, TaskWorkspaceError) as exc:
                self.error_label.configure(text=str(exc))
                return None

        self.new_name_var.set("")
        self._render_list()
        self._emit_changed()
        return prop

    def change_property_type(self, property_id: str, new_type: str) -> bool:
        self.error_label.configure(text="")
        new_type = self._resolve_type(new_type)
        prop = next((p for p in self._properties if p["id"] == property_id), None)
        if prop is None:
            return False
        if prop.get("type") == PropertyType.TITLE.value or prop.get("is_system"):
            self.error_label.configure(text="Không thể đổi kiểu cột Title gốc.")
            return False

        if self._local_mode:
            prop["type"] = new_type
            if new_type == PropertyType.STATUS.value:
                prop["config"] = build_status_config_from_inputs("Chưa làm", "Đang làm", "Hoàn thành")
        else:
            try:
                self.ctx.services.schema.change_type(property_id, PropertyType(new_type))
                self._reload_from_service()
            except (SchemaError, ValidationError, TaskWorkspaceError) as exc:
                self.error_label.configure(text=str(exc))
                return False

        self._render_list()
        self._emit_changed()
        return True

    def delete_property(self, property_id: str, *, confirm: bool = True) -> bool:
        self.error_label.configure(text="")
        prop = next((p for p in self._properties if p["id"] == property_id), None)
        if prop is None:
            return False
        if prop.get("type") == PropertyType.TITLE.value or prop.get("is_system"):
            self.error_label.configure(text="Không thể xoá cột Title gốc.")
            return False

        if confirm:
            ok = messagebox.askyesno(
                "Xác nhận xoá thuộc tính",
                f"Xoá cột '{prop['name']}' sẽ làm mất dữ liệu vĩnh viễn trên mọi bản ghi. Bạn có chắc chắn?",
                parent=self,
            )
            if not ok:
                return False

        if self._local_mode:
            self._properties = [p for p in self._properties if p["id"] != property_id]
        else:
            try:
                self.ctx.services.schema.delete_property(property_id)
                self._reload_from_service()
            except (SchemaError, ValidationError, TaskWorkspaceError) as exc:
                self.error_label.configure(text=str(exc))
                return False

        self._render_list()
        self._emit_changed()
        return True

    def _emit_changed(self) -> None:
        self.ctx.bus.publish(Events.SCHEMA_CHANGED, database_id=self.database_id)
        if self._on_changed is not None:
            self._on_changed([dict(p) for p in self._properties])

    def _render_list(self) -> None:
        for child in self.list_frame.winfo_children():
            child.destroy()

        for prop in self._properties:
            row = ttk.Frame(self.list_frame)
            row.pack(fill="x", pady=2)
            is_title = prop.get("type") == PropertyType.TITLE.value or bool(prop.get("is_system"))
            raw_type = str(prop.get("type") or "text")
            ttk.Label(row, text=prop.get("name", ""), width=18, anchor="w").pack(side="left")
            ttk.Label(row, text=_TYPE_TO_LABEL.get(raw_type, raw_type), style="Muted.TLabel", width=16).pack(
                side="left"
            )

            if is_title:
                ttk.Label(row, text="Cột gốc (cố định)", style="Muted.TLabel").pack(side="right")
            else:
                type_var = tk.StringVar(value=_TYPE_TO_LABEL.get(raw_type, raw_type))
                cb = ttk.Combobox(row, textvariable=type_var, values=_CREATABLE_LABELS, width=15, state="readonly")
                cb.pack(side="left", padx=4)
                cb.bind(
                    "<<ComboboxSelected>>",
                    lambda _e, pid=prop["id"], v=type_var: self.change_property_type(pid, v.get()),
                )
                ttk.Button(
                    row, text="Xoá", width=5, style="Danger.TButton",
                    command=lambda pid=prop["id"]: self.delete_property(pid),
                ).pack(side="right")
