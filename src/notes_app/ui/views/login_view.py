"""Chủ sở hữu: TV-02 — nhiệm vụ AUTH-03."""

from __future__ import annotations

from tkinter import ttk

from .base import BaseView


class LoginView(BaseView):
    def __init__(self, parent, ctx, nav) -> None:
        super().__init__(parent, ctx, nav)
        box = ttk.Frame(self, padding=32)
        box.grid(row=0, column=0)
        ttk.Label(box, text="Ghi chú Cá nhân", font=("Segoe UI", 20, "bold")).pack(pady=(0, 8))
        ttk.Label(box, text="TODO(AUTH-03): form đăng nhập (username/email + mật khẩu)").pack()
        ttk.Button(box, text="Đăng ký tài khoản", command=lambda: nav.show("register")).pack(pady=4)
        # TODO(AUTH-03): XOÁ nút tạm dưới đây khi đã có đăng nhập thật.
        ttk.Button(box, text="[DEV] Vào màn hình chính", command=lambda: nav.show("main")).pack(pady=4)
