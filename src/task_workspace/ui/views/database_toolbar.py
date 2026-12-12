"""Thanh công cụ của Database: Filter / Sort / Group / Properties / + New — chủ sở hữu: TV-02 (VIEW-01).

Mỗi nút chỉ gọi callback; popover tương ứng do TV-03 hiện thực (CMP-03, CMP-04).
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ..callbacks import ViewCallbacks


class DatabaseToolbar(ttk.Frame):
    def __init__(self, parent: tk.Misc, callbacks: ViewCallbacks | None = None) -> None:
        super().__init__(parent, padding=(8, 4))
        self.callbacks = callbacks or ViewCallbacks()
        self.title = ttk.Label(self, text="", font=("Segoe UI", 12, "bold"))
        self.title.pack(side="left", padx=(0, 16))

        self.buttons: dict[str, ttk.Button] = {}
        for key, text, command in (
            ("filter", "Filter", lambda: self.callbacks.on_open_filter()),
            ("sort", "Sort", lambda: self.callbacks.on_open_sort()),
            ("group", "Group", lambda: self.callbacks.on_open_group()),
            ("properties", "Properties", lambda: self.callbacks.on_open_properties()),
        ):
            button = ttk.Button(self, text=text, command=command)
            button.pack(side="left", padx=(0, 4))
            self.buttons[key] = button

        self.new_button = ttk.Button(self, text="+ New", command=lambda: self.callbacks.on_page_create({}))
        self.new_button.pack(side="right")
        self.buttons["new"] = self.new_button

    def set_database(self, name: str) -> None:
        self.title.configure(text=name)
