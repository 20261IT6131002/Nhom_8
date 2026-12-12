"""Dải liệt kê bản ghi chưa có ngày (Timeline/Calendar), không làm vỡ bố cục — chủ sở hữu: TV-02 (VIEW-04)."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from ..callbacks import ViewCallbacks


class UndatedPanel(ttk.Frame):
    def __init__(self, parent, callbacks: ViewCallbacks) -> None:
        super().__init__(parent, padding=(8, 4))
        self.callbacks = callbacks
        self.heading = ttk.Label(self, style="Muted.TLabel")
        self.heading.pack(anchor="w")
        self.body = ttk.Frame(self)
        self.body.pack(fill="x")

    def show(self, pages: list[dict[str, Any]]) -> None:
        for child in self.body.winfo_children():
            child.destroy()
        if not pages:
            self.grid_remove()
            return
        self.heading.configure(text=f"Chưa có ngày ({len(pages)})")
        for page in pages:
            link = tk.Label(self.body, text=page.get("title", ""), cursor="hand2", foreground="#0969DA", padx=6)
            link.pack(side="left")
            link.bind("<Button-1>", lambda _e, p=page["id"]: self.callbacks.on_row_open(p))
        self.grid()
