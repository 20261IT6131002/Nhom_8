"""Khung tạm cho widget chưa làm. Xoá import này khi thay bằng bản thật."""

from __future__ import annotations

from tkinter import ttk


class PlaceholderFrame(ttk.Frame):
    def __init__(self, parent, ctx, title: str, todo: str) -> None:
        super().__init__(parent, padding=12)
        self.ctx = ctx
        ttk.Label(self, text=title, font=("Segoe UI", 12, "bold")).pack(anchor="w")
        ttk.Label(self, text=f"TODO({todo})", foreground="#6E7781").pack(anchor="w")
