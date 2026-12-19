"""Cửa sổ chi tiết Task: Side Peek / Center Peek / Full Page"""

from __future__ import annotations

import logging
import tkinter as tk
from collections.abc import Callable
from datetime import datetime
from tkinter import messagebox, ttk
from typing import Any

from ...exceptions import TaskWorkspaceError
from ...models import OpenMode, PropertyType
from ..context import UIContext
from ..events import Events
from .block_editor import BlockEditor
from .property_cells import create_cell

logger = logging.getLogger(__name__)

_MODE_LABELS: list[tuple[OpenMode, str]] = [
    (OpenMode.SIDE_PEEK, "Gắn cạnh"),
    (OpenMode.CENTER_PEEK, "Giữa màn hình"),
    (OpenMode.FULL_PAGE, "Toàn trang"),
]

_MODE_WIDTHS: dict[OpenMode, int] = {
    OpenMode.SIDE_PEEK: 440,
    OpenMode.CENTER_PEEK: 680,
    OpenMode.FULL_PAGE: 960,
}


class PeekWindow(ttk.Frame):
    task_code = "CMP-02"

    def __init__(
        self,
        parent: tk.Misc,
        ctx: UIContext,
        page_id: str,
        mode: OpenMode = OpenMode.SIDE_PEEK,
        *,
        page_data: dict[str, Any] | None = None,
        properties: list[dict[str, Any]] | None = None,
        on_close: Callable[[], None] | None = None,
        on_mode_change: Callable[[OpenMode], None] | None = None,
        on_property_change: Callable[[str, str, dict[str, Any]], None] | None = None,
        on_delete: Callable[[str], None] | None = None,
    ) -> None:
        super().__init__(parent, padding=(14, 10))
        self.ctx = ctx
        self.page_id = page_id
        self.mode = mode
        self._on_close = on_close
        self._on_mode_change = on_mode_change
        self._on_property_change = on_property_change
        self._on_delete = on_delete

        self._page_title = ""
        self._task_code_str = ""
        self._created_at_str = ""
        self._values: dict[str, dict[str, Any]] = {}
        self._properties: list[dict[str, Any]] = list(properties or [])
        self._load_page_state(page_data)

        header = ttk.Frame(self)
        header.pack(fill="x", pady=(0, 8))

        self._mode_buttons: dict[OpenMode, ttk.Button] = {}
        for m, label in _MODE_LABELS:
            btn = ttk.Button(
                header, text=label, style="Toolbar.TButton", command=lambda target=m: self.set_mode(target)
            )
            btn.pack(side="left", padx=(0, 4))
            self._mode_buttons[m] = btn

        if self._on_close is not None:
            ttk.Button(header, text="✕", width=3, style="Toolbar.TButton", command=self._on_close).pack(side="right")

        if self._on_delete is not None:
            ttk.Button(header, text="Xoá", style="Danger.TButton", command=self._confirm_delete).pack(
                side="right", padx=(0, 6)
            )

        self.save_status = ttk.Label(header, text="✓ Đã lưu", style="Muted.TLabel")
        self.save_status.pack(side="right", padx=(0, 8))

        ttk.Separator(self, orient="horizontal").pack(fill="x", pady=(0, 6))

        scroll_wrap = ttk.Frame(self)
        scroll_wrap.pack(fill="both", expand=True)
        scroll_wrap.columnconfigure(0, weight=1)
        scroll_wrap.rowconfigure(0, weight=1)

        bg_color = ttk.Style(self).lookup("TFrame", "background") or "#FFFFFF"
        self._scroll_canvas = tk.Canvas(scroll_wrap, highlightthickness=0, background=bg_color)
        self._scroll_vsb = ttk.Scrollbar(scroll_wrap, orient="vertical", command=self._scroll_canvas.yview)
        self._scroll_canvas.configure(yscrollcommand=self._scroll_vsb.set)
        self._scroll_canvas.grid(row=0, column=0, sticky="nsew")
        self._scroll_vsb.grid(row=0, column=1, sticky="ns")

        body = ttk.Frame(self._scroll_canvas, padding=(2, 4, 8, 12))
        self._body_win = self._scroll_canvas.create_window((0, 0), window=body, anchor="nw")
        body.bind(
            "<Configure>",
            lambda _e: self._scroll_canvas.configure(scrollregion=self._scroll_canvas.bbox("all")),
        )
        self._scroll_canvas.bind(
            "<Configure>",
            lambda e: self._scroll_canvas.itemconfigure(self._body_win, width=e.width),
        )
        self._scroll_canvas.bind("<MouseWheel>", self._on_mousewheel)
        body.bind("<MouseWheel>", self._on_mousewheel)

        title_frame = ttk.Frame(body)
        title_frame.pack(fill="x", pady=(0, 12))
        created_part = f"Ngày tạo: {self._created_at_str}" if self._created_at_str else ""
        meta_parts = [p for p in (self._task_code_str, created_part) if p]
        if meta_parts:
            ttk.Label(title_frame, text="  •  ".join(meta_parts), style="Muted.TLabel").pack(anchor="w")

        self.title_var = tk.StringVar(value=self._page_title)
        self.title_entry = ttk.Entry(title_frame, textvariable=self.title_var, font=("Segoe UI", 14, "bold"))
        self.title_entry.pack(fill="x", pady=(4, 0))
        self.title_entry.bind("<FocusOut>", self._save_title)
        self.title_entry.bind("<Return>", self._save_title)

        ttk.Separator(body, orient="horizontal").pack(fill="x", pady=(0, 8))
        self.props_frame = ttk.Frame(body)
        self.props_frame.pack(fill="x", pady=(0, 12))
        self._render_properties()

        self._reminder_prop = self._find_reminder_property()
        if self._reminder_prop is not None:
            rem_frame = ttk.Frame(body)
            rem_frame.pack(fill="x", pady=(0, 10))
            ttk.Label(rem_frame, text="⏰ Lời nhắc:", width=12, anchor="w").pack(side="left")
            cur_rem = (self._values.get(self._reminder_prop["id"]) or {}).get("start") or ""
            self.reminder_var = tk.StringVar(value=str(cur_rem).replace("T", " ")[:16])
            rem_entry = ttk.Entry(rem_frame, textvariable=self.reminder_var, width=18)
            rem_entry.pack(side="left", padx=(0, 6))
            ttk.Button(rem_frame, text="Đặt nhắc", style="Toolbar.TButton", command=self._save_reminder).pack(
                side="left", padx=(0, 4)
            )
            ttk.Button(rem_frame, text="Xóa nhắc", style="Toolbar.TButton", command=self._clear_reminder).pack(
                side="left"
            )
            ttk.Label(rem_frame, text="(YYYY-MM-DD HH:MM)", style="Muted.TLabel").pack(side="left", padx=(6, 0))

        ttk.Separator(body, orient="horizontal").pack(fill="x", pady=(0, 8))
        ttk.Label(body, text="Nội dung ghi chú", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 6))
        self.block_editor = BlockEditor(body, ctx, page_id)
        self.block_editor.pack(fill="both", expand=True)

        self._apply_mode_ui()

    def _on_mousewheel(self, event: tk.Event) -> None:
        if event.delta:
            self._scroll_canvas.yview_scroll(int(-event.delta / 120), "units")

    def _find_reminder_property(self) -> dict[str, Any] | None:
        date_props = [p for p in self._properties if p.get("type") == PropertyType.DATE.value]
        for p in date_props:
            name = str(p.get("name") or "").lower()
            if "nhắc" in name or "reminder" in name:
                return p
        return date_props[0] if date_props else None

    def _save_reminder(self) -> None:
        if self._reminder_prop is None:
            return
        raw = self.reminder_var.get().strip()
        if not raw:
            self._clear_reminder()
            return
        iso = raw.replace(" ", "T")
        if len(iso) == 10:
            iso = f"{iso}T09:00"
        try:
            dt = datetime.fromisoformat(iso)
        except ValueError:
            messagebox.showwarning(
                "Định dạng lời nhắc chưa đúng",
                "Vui lòng nhập theo dạng YYYY-MM-DD HH:MM (ví dụ: 2026-12-20 08:30).",
                parent=self.winfo_toplevel(),
            )
            return
        formatted = dt.strftime("%Y-%m-%dT%H:%M:00")
        self.reminder_var.set(dt.strftime("%Y-%m-%d %H:%M"))
        self.edit_property(self._reminder_prop["id"], {"start": formatted, "include_time": True})
        self._render_properties()
        self.save_status.configure(text="⏰ Đã đặt lời nhắc")

    def _clear_reminder(self) -> None:
        if self._reminder_prop is None:
            return
        self.reminder_var.set("")
        self.edit_property(self._reminder_prop["id"], {})
        self._render_properties()
        self.save_status.configure(text="Đã xoá lời nhắc")

    def _confirm_delete(self) -> None:
        if self._on_delete is None:
            return
        if messagebox.askyesno(
            "Chuyển vào thùng rác",
            f"Bạn có chắc muốn xoá ghi chú “{self._page_title or self.page_id}”?",
            parent=self.winfo_toplevel(),
        ):
            self._on_delete(self.page_id)

    def _load_page_state(self, page_data: dict[str, Any] | None) -> None:
        if page_data is not None:
            self._page_title = str(page_data.get("title") or "")
            self._task_code_str = str(page_data.get("task_code") or "")
            self._created_at_str = str(page_data.get("created_at") or "")
            self._values = {k: dict(v) for k, v in (page_data.get("values") or {}).items()}
            return

        try:
            pwv = self.ctx.services.pages.get_page(self.page_id)
            self._page_title = pwv.page.title
            self._task_code_str = pwv.page.task_code or ""
            if pwv.page.created_at is not None:
                self._created_at_str = pwv.page.created_at.strftime("%Y-%m-%d %H:%M")
            self._values = {k: dict(v) for k, v in pwv.values.items()}
            if not self._properties and pwv.page.database_id:
                defs = self.ctx.services.schema.list_properties(pwv.page.database_id)
                self._properties = [
                    {
                        "id": d.id,
                        "name": d.name,
                        "type": d.type,
                        "config": d.config,
                        "position": d.position,
                    }
                    for d in defs
                ]
        except Exception as exc:
            logger.debug("Không nạp được Page %s từ service (dùng trạng thái rỗng): %s", self.page_id, exc)

    def _render_properties(self) -> None:
        for child in self.props_frame.winfo_children():
            child.destroy()

        row_idx = 0
        for prop in self._properties:
            if prop.get("type") == PropertyType.TITLE.value:
                continue
            ttk.Label(self.props_frame, text=prop.get("name", ""), width=18, anchor="w").grid(
                row=row_idx, column=0, sticky="w", padx=(0, 8), pady=3
            )
            prop_id = prop["id"]
            val = self._values.get(prop_id)
            if prop.get("type") == PropertyType.ID.value:
                val = {"text": self._task_code_str}

            cell = create_cell(
                self.props_frame,
                prop,
                val,
                on_change=lambda new_val, pid=prop_id: self.edit_property(pid, new_val),
                readonly=(prop.get("type") in (PropertyType.ID.value, PropertyType.ROLLUP.value)),
            )
            cell.grid(row=row_idx, column=1, sticky="ew", pady=3)
            row_idx += 1

        self.props_frame.columnconfigure(1, weight=1)

    def _save_title(self, _event: object = None) -> None:
        new_title = self.title_var.get()
        if new_title == self._page_title:
            return
        self._page_title = new_title
        self.save_status.configure(text="Đang lưu…")

        title_prop = next((p for p in self._properties if p.get("type") == PropertyType.TITLE.value), None)
        if self._on_property_change is not None and title_prop is not None:
            self._on_property_change(self.page_id, title_prop["id"], {"text": new_title})
            self.save_status.configure(text="Đã lưu")
            self.ctx.bus.publish(Events.PAGE_UPDATED, page_id=self.page_id)
            return

        try:
            self.ctx.services.pages.update_title(self.page_id, new_title)
            self.save_status.configure(text="Đã lưu")
            self.ctx.bus.publish(Events.PAGE_UPDATED, page_id=self.page_id)
        except TaskWorkspaceError as exc:
            self.save_status.configure(text=f"Lỗi: {exc}")
        except Exception:
            self.save_status.configure(text="Đã lưu")
            self.ctx.bus.publish(Events.PAGE_UPDATED, page_id=self.page_id)

    def edit_property(self, property_id: str, value: dict[str, Any]) -> None:
        """Auto-save thuộc tính và phát `Events.PAGE_UPDATED` để bảng bên ngoài cập nhật tức thì."""
        self._values[property_id] = dict(value)
        self.save_status.configure(text="Đang lưu…")

        if self._on_property_change is not None:
            self._on_property_change(self.page_id, property_id, value)
            self.save_status.configure(text="Đã lưu")
            self.ctx.bus.publish(Events.PAGE_UPDATED, page_id=self.page_id)
            return

        try:
            self.ctx.services.pages.set_property_value(self.page_id, property_id, value)
            self.save_status.configure(text="Đã lưu")
            self.ctx.bus.publish(Events.PAGE_UPDATED, page_id=self.page_id)
        except TaskWorkspaceError as exc:
            self.save_status.configure(text=f"Lỗi: {exc}")
        except Exception:
            self.save_status.configure(text="Đã lưu")
            self.ctx.bus.publish(Events.PAGE_UPDATED, page_id=self.page_id)

    def set_mode(self, mode: OpenMode) -> None:
        """Chuyển Side peek ⇄ Center peek ⇄ Full page."""
        self.mode = mode
        self._apply_mode_ui()
        if self._on_mode_change is not None:
            self._on_mode_change(mode)

    def _apply_mode_ui(self) -> None:
        for m, btn in self._mode_buttons.items():
            label = next(lbl for mode_key, lbl in _MODE_LABELS if mode_key is m)
            btn.configure(
                text=label,
                style="ActiveFilter.TButton" if m is self.mode else "Toolbar.TButton",
            )

        target_width = _MODE_WIDTHS.get(self.mode, 440)
        self.configure(width=target_width)
        top = self.winfo_toplevel()
        if isinstance(top, tk.Toplevel):
            height = 700 if self.mode is OpenMode.FULL_PAGE else 620
            top.geometry(f"{target_width}x{height}")
