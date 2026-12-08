"""Chủ sở hữu: TV-02 — nhiệm vụ AUTH-03."""

from __future__ import annotations

from tkinter import ttk

from .base import BaseView


class RegisterView(BaseView):
    def __init__(self, parent, ctx, nav) -> None:
        super().__init__(parent, ctx, nav)
        box = ttk.Frame(self, padding=32)
        box.grid(row=0, column=0)
        ttk.Label(box, text="Đăng ký", font=("Segoe UI", 18, "bold")).pack(pady=(0, 8))
        ttk.Label(box, text="TODO(AUTH-03): form đăng ký + hiển thị lỗi theo từng ô nhập").pack()
        ttk.Button(box, text="← Về đăng nhập", command=lambda: nav.show("login")).pack(pady=8)
