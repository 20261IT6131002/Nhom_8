"""Cửa sổ gốc — chủ sở hữu: TV-02 (VIEW-01).

Bố cục: cột trái là danh sách Database, vùng giữa là `DatabaseScreen`. Bản khung nạp Mock Props để mở được ngay
mà không cần MySQL; khi API-0x xong, thay `MOCK_VIEW_PROPS` bằng dữ liệu từ `ctx.services.queries.run_view(...)`.
"""

from __future__ import annotations

import logging
import tkinter as tk
from tkinter import messagebox, ttk

from .. import __version__
from ..bootstrap import Container
from ..exceptions import TaskWorkspaceError
from .context import UIContext
from .events import EventBus
from .mock_props import MOCK_VIEW_PROPS
from .theme import apply_theme
from .views.database_screen import DatabaseScreen

logger = logging.getLogger(__name__)


class TaskWorkspaceApp(tk.Tk):
    def __init__(self, services: Container) -> None:
        super().__init__()
        self.title(f"Task Workspace {__version__}")
        self.geometry("1200x720")
        self.minsize(900, 500)
        apply_theme(self, "light")
        self.report_callback_exception = self._on_unhandled_error

        self.ctx = UIContext(services=services, bus=EventBus())

        panes = ttk.PanedWindow(self, orient="horizontal")
        panes.pack(fill="both", expand=True)
        # TODO(VIEW-01): danh sách Database + nút tạo mới
        self.sidebar = ttk.Frame(panes, style="Panel.TFrame", padding=12)
        ttk.Label(self.sidebar, text="Databases", font=("Segoe UI", 11, "bold"), style="Panel.TLabel").pack(anchor="w")
        self.screen = DatabaseScreen(panes)
        panes.add(self.sidebar, weight=1)
        panes.add(self.screen, weight=5)

        self.screen.render(MOCK_VIEW_PROPS)

    def start(self) -> None:
        self.mainloop()

    def _on_unhandled_error(self, exc_type, exc, tb) -> None:
        """Bắt lỗi chưa xử lý trong callback Tkinter: log đầy đủ, hiện thông báo thân thiện."""
        logger.error("Lỗi chưa xử lý", exc_info=(exc_type, exc, tb))
        if isinstance(exc, NotImplementedError):
            message = f"Tính năng chưa hiện thực (mã nhiệm vụ: {exc})."
        elif isinstance(exc, TaskWorkspaceError):
            message = str(exc)
        else:
            message = "Đã xảy ra lỗi không mong muốn."
        messagebox.showerror("Lỗi", message, parent=self)
