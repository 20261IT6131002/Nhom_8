"""Thanh công cụ của Database: Filter / Sort / Group / Properties / Tìm kiếm nhanh / + New —."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from ..callbacks import ViewCallbacks


def _count_filter_rules(node: dict[str, Any] | None) -> int:
    if not isinstance(node, dict):
        return 0
    total = 0
    for child in node.get("conditions") or []:
        if isinstance(child, dict) and "conditions" in child:
            total += _count_filter_rules(child)
        elif isinstance(child, dict) and child.get("property_id"):
            total += 1
    return total


class DatabaseToolbar(ttk.Frame):
    def __init__(self, parent: tk.Misc, callbacks: ViewCallbacks | None = None) -> None:
        super().__init__(parent, padding=(14, 10, 14, 6))
        self.callbacks = callbacks or ViewCallbacks()
        self._search_after_id: str | None = None

        self.title = ttk.Label(self, text="", style="Title.TLabel")
        self.title.pack(side="left", padx=(0, 18))

        self.buttons: dict[str, ttk.Button] = {}
        for key, text, command in (
            ("filter", "Lọc", lambda: self.callbacks.on_open_filter()),
            ("sort", "Sắp xếp", lambda: self.callbacks.on_open_sort()),
            ("group", "Nhóm", lambda: self.callbacks.on_open_group()),
            ("properties", "Thuộc tính", lambda: self.callbacks.on_open_properties()),
        ):
            button = ttk.Button(self, text=text, command=command, style="Toolbar.TButton")
            button.pack(side="left", padx=(0, 4))
            self.buttons[key] = button

        self.new_button = ttk.Button(
            self, text="+ Ghi chú mới", command=lambda: self.callbacks.on_page_create({}), style="Accent.TButton"
        )
        self.new_button.pack(side="right", padx=(8, 0))
        self.buttons["new"] = self.new_button

        search_box = ttk.Frame(self)
        search_box.pack(side="right", padx=(8, 0))
        ttk.Label(search_box, text="🔍", style="Muted.TLabel").pack(side="left", padx=(0, 4))
        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(search_box, textvariable=self.search_var, width=24)
        self.search_entry.pack(side="left")
        self._clear_btn = ttk.Button(
            search_box, text="×", width=2, style="Toolbar.TButton", command=self.clear_search
        )
        self.search_var.trace_add("write", self._on_search_changed)

    def set_database(self, name: str) -> None:
        self.title.configure(text=name)

    def update_active_states(self, view: dict[str, Any] | None) -> None:
        """Hiển thị badge đếm Filter / Sort / Group đang hoạt động trên thanh công cụ."""
        view = view or {}
        f_count = _count_filter_rules(view.get("filter_config"))
        s_count = len(view.get("sort_config") or [])
        has_group = bool((view.get("group_config") or {}).get("property_id"))

        self.buttons["filter"].configure(
            text=f"Lọc ({f_count})" if f_count else "Lọc",
            style="ActiveFilter.TButton" if f_count else "Toolbar.TButton",
        )
        self.buttons["sort"].configure(
            text=f"Sắp xếp ({s_count})" if s_count else "Sắp xếp",
            style="ActiveFilter.TButton" if s_count else "Toolbar.TButton",
        )
        self.buttons["group"].configure(
            text="Nhóm •" if has_group else "Nhóm",
            style="ActiveFilter.TButton" if has_group else "Toolbar.TButton",
        )

    def _on_search_changed(self, *_args: object) -> None:
        query = self.search_var.get()
        if query:
            self._clear_btn.pack(side="left", padx=(2, 0))
        else:
            self._clear_btn.pack_forget()
        if self._search_after_id is not None:
            self.after_cancel(self._search_after_id)
        self._search_after_id = self.after(120, lambda q=query: self._emit_search(q))

    def _emit_search(self, query: str) -> None:
        self._search_after_id = None
        self.callbacks.on_search(query)

    def clear_search(self) -> None:
        self.search_var.set("")
        self.callbacks.on_search("")
