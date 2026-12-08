"""Cửa sổ gốc của ứng dụng — chủ sở hữu: TV-05 (nhiệm vụ APP-01)."""

from __future__ import annotations

import logging
import tkinter as tk
from tkinter import messagebox, ttk

from .. import __version__
from ..bootstrap import Container
from ..exceptions import NotesAppError
from .context import UIContext
from .events import EventBus
from .theme import apply_theme
from .view_manager import ViewManager
from .views.login_view import LoginView
from .views.main_view import MainView
from .views.register_view import RegisterView

logger = logging.getLogger(__name__)


class NotesApp(tk.Tk):
    def __init__(self, services: Container) -> None:
        super().__init__()
        self.title(f"Ghi chú Cá nhân {__version__}")
        self.geometry("1100x700")
        self.minsize(800, 500)
        apply_theme(self, "light")

        self.ctx = UIContext(services=services, bus=EventBus())

        container = ttk.Frame(self)
        container.pack(fill="both", expand=True)
        container.columnconfigure(0, weight=1)
        container.rowconfigure(0, weight=1)

        self.views = ViewManager(container, self.ctx)
        self.views.register("login", lambda p, c, n: LoginView(p, c, n))
        self.views.register("register", lambda p, c, n: RegisterView(p, c, n))
        self.views.register("main", lambda p, c, n: MainView(p, c, n))

        # TODO(APP-01): menu bar (Tệp/Chỉnh sửa/Xem/Trợ giúp) + phím tắt (Ctrl+N, Ctrl+F, Ctrl+S...)
        # TODO(APP-04): self.report_callback_exception = self._on_unhandled_error

    def start(self) -> None:
        self.views.show("login")
        self.mainloop()

    def _on_unhandled_error(self, exc_type, exc, tb) -> None:
        """Bắt lỗi chưa xử lý trong callback Tkinter (APP-04): log đầy đủ, hiện thông báo thân thiện."""
        logger.error("Lỗi chưa xử lý", exc_info=(exc_type, exc, tb))
        message = str(exc) if isinstance(exc, NotesAppError) else "Đã xảy ra lỗi không mong muốn."
        messagebox.showerror("Lỗi", message, parent=self)
