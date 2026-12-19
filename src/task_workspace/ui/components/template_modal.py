"""Modal tạo/sửa Mẫu ghi chú"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk
from typing import Any

from ...models import PropertyType
from ..context import UIContext
from .block_editor import BlockEditor
from .property_cells import create_cell


class TemplateModal(ttk.Frame):
    task_code = "CMP-05"

    def __init__(
        self,
        parent: tk.Misc,
        ctx: UIContext,
        database_id: str,
        template_id: str | None = None,
        *,
        properties: list[dict[str, Any]] | None = None,
        initial: dict[str, Any] | None = None,
        on_saved: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        super().__init__(parent, padding=10)
        self.ctx = ctx
        self.database_id = database_id
        self.template_id = template_id
        self.on_saved = on_saved
        self._properties = list(properties or [])
        self._default_values: dict[str, dict[str, Any]] = dict((initial or {}).get("default_properties") or {})

        footer = ttk.Frame(self)
        footer.pack(side="bottom", fill="x", pady=(8, 0))
        ttk.Separator(self, orient="horizontal").pack(side="bottom", fill="x")
        self.schedule_summary_label = ttk.Label(
            footer, text="Lịch lặp: chưa gắn (tùy chọn ở tab Lịch lặp)", style="Muted.TLabel"
        )
        self.schedule_summary_label.pack(side="left")
        ttk.Button(footer, text="Lưu mẫu", style="Accent.TButton", command=self.save).pack(side="right")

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

        body = ttk.Frame(self._canvas, padding=(2, 2, 10, 8))
        self._body_win = self._canvas.create_window((0, 0), window=body, anchor="nw")
        body.bind("<Configure>", lambda _e: self._canvas.configure(scrollregion=self._canvas.bbox("all")))
        self._canvas.bind("<Configure>", lambda e: self._canvas.itemconfigure(self._body_win, width=e.width))
        self._canvas.bind("<MouseWheel>", self._on_mousewheel)
        body.bind("<MouseWheel>", self._on_mousewheel)

        ttk.Label(body, text="Mẫu ghi chú (Template)", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 6))
        self.error_label = ttk.Label(body, text="", foreground="#DC2626")
        self.error_label.pack(anchor="w")

        top = ttk.Frame(body)
        top.pack(fill="x", pady=(0, 8))
        ttk.Label(top, text="Tên mẫu:").pack(side="left", padx=(0, 6))
        self.name_var = tk.StringVar(value=str((initial or {}).get("name") or ""))
        ttk.Entry(top, textvariable=self.name_var).pack(side="left", fill="x", expand=True)

        self.is_default_var = tk.BooleanVar(value=bool((initial or {}).get("is_default", False)))
        ttk.Checkbutton(
            body,
            text="Đặt làm mẫu mặc định khi bấm + Ghi chú mới",
            variable=self.is_default_var,
        ).pack(anchor="w", pady=(0, 8))

        props_box = ttk.LabelFrame(body, text="Giá trị thuộc tính điền sẵn", padding=6)
        props_box.pack(fill="x", pady=(0, 8))
        row_idx = 0
        for prop in self._properties:
            if prop.get("type") in (
                PropertyType.TITLE.value,
                PropertyType.ID.value,
                PropertyType.ROLLUP.value,
                PropertyType.CREATED_TIME.value,
                PropertyType.LAST_EDITED_TIME.value,
            ):
                continue
            ttk.Label(props_box, text=prop.get("name", ""), width=16, anchor="w").grid(
                row=row_idx, column=0, sticky="w", padx=(0, 6), pady=2
            )
            pid = prop["id"]
            cell = create_cell(
                props_box,
                prop,
                self._default_values.get(pid),
                on_change=lambda val, prop_id=pid: self._set_default_value(prop_id, val),
            )
            cell.grid(row=row_idx, column=1, sticky="ew", pady=2)
            row_idx += 1
        props_box.columnconfigure(1, weight=1)

        ttk.Label(body, text="Nội dung mẫu:", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 4))
        self.block_editor = BlockEditor(
            body,
            ctx,
            page_id="",
            initial_blocks=list((initial or {}).get("template_blocks") or []),
            persist=False,
        )
        self.block_editor.pack(fill="both", expand=True, pady=(0, 6))

    def _on_mousewheel(self, event: tk.Event) -> None:
        if event.delta:
            self._canvas.yview_scroll(int(-event.delta / 120), "units")

    def set_schedule_summary(self, text: str) -> None:
        self.schedule_summary_label.configure(text=text)

    def _set_default_value(self, property_id: str, value: dict[str, Any]) -> None:
        if value:
            self._default_values[property_id] = dict(value)
        else:
            self._default_values.pop(property_id, None)

    def build_payload(self) -> dict[str, Any]:
        return {
            "id": self.template_id,
            "database_id": self.database_id,
            "name": self.name_var.get().strip(),
            "is_default": bool(self.is_default_var.get()),
            "default_properties": {k: dict(v) for k, v in self._default_values.items()},
            "template_blocks": self.block_editor.export_blocks(),
        }

    def save(self) -> dict[str, Any] | None:
        self.error_label.configure(text="")
        payload = self.build_payload()
        if not payload["name"]:
            self.error_label.configure(text="Tên mẫu không được để trống.")
            return None
        if self.on_saved is not None:
            self.on_saved(payload)
        return payload
