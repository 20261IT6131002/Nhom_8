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
from .events import EventBus, Events
from .mock_session import MockSession
from .theme import apply_theme
from .views.database_screen import DatabaseScreen
from .views.linked_view_embed import DashboardPage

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

        self.session = MockSession(self.ctx.bus)
        panes = ttk.PanedWindow(self, orient="horizontal")
        self.status = ttk.Label(self, text="", style="Muted.TLabel", anchor="w", padding=(8, 2))
        self.status.pack(side="bottom", fill="x")
        panes.pack(fill="both", expand=True)

        self.sidebar = ttk.Frame(panes, style="Panel.TFrame", padding=12)
        ttk.Label(self.sidebar, text="Databases", font=("Segoe UI", 11, "bold"), style="Panel.TLabel").pack(anchor="w")
        self.database_list = tk.Listbox(self.sidebar, activestyle="none", exportselection=False, borderwidth=0)
        for database in self.session.databases:
            self.database_list.insert("end", database["name"])
        self.database_list.selection_set(0)
        self.database_list.pack(fill="both", expand=True, pady=(8, 0))
        self.database_list.bind("<<ListboxSelect>>", self._on_database_clicked)

        ttk.Button(self.sidebar, text="Dashboard", command=self.show_dashboard).pack(fill="x", pady=(8, 0))

        content = ttk.Frame(panes)
        content.columnconfigure(0, weight=1)
        content.rowconfigure(0, weight=1)
        self.screen = DatabaseScreen(content, self.session.callbacks)
        self.dashboard = DashboardPage(content, self.session.callbacks)
        self.screen.grid(row=0, column=0, sticky="nsew")
        self.dashboard.grid(row=0, column=0, sticky="nsew")
        self.current_page = "database"  # trang đang nằm trên cùng: "database" | "dashboard"
        panes.add(self.sidebar, weight=1)
        panes.add(content, weight=5)

        self.session.on_render = self.screen.render
        self.session.on_dashboard_render = self.dashboard.render
        self.ctx.bus.subscribe(Events.DATABASE_SELECTED, self._on_database_selected)
        self.ctx.bus.subscribe(Events.STATUS_MESSAGE, self._on_status_message)
        self.screen.render(self.session.props)
        self._raise_page("database")  # DashboardPage tạo sau nên mặc định đè lên: đưa màn hình Database lên trên

    def _on_database_clicked(self, _event: object = None) -> None:
        selection = self.database_list.curselection()
        if selection:
            self.ctx.bus.publish(Events.DATABASE_SELECTED, database_id=self.session.databases[selection[0]]["id"])

    def _raise_page(self, page: str) -> None:
        self.current_page = page
        (self.screen if page == "database" else self.dashboard).tkraise()

    def _on_database_selected(self, database_id: str) -> None:
        self._raise_page("database")
        self.session.select_database(database_id)

    def show_dashboard(self) -> None:
        """Hiện trang Dashboard mẫu (các khối Linked View, VIEW-05)."""
        self.dashboard.render(self.session.dashboard_blocks())
        self._raise_page("dashboard")

    def _on_status_message(self, text: str) -> None:
        self.status.configure(text=text)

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
