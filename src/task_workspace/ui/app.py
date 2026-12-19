"""Cửa sổ gốc"""

from __future__ import annotations

import contextlib
import logging
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, simpledialog, ttk
from typing import Any

from .. import __version__
from ..bootstrap import Container
from ..exceptions import TaskWorkspaceError
from ..models import FilterGroup, GroupConfig, OpenMode, SortRule
from .components.automation_builder import AutomationBuilder
from .components.filter_popover import FilterPopover
from .components.peek_window import PeekWindow
from .components.repeat_dialog import RepeatDialog
from .components.schema_popover import SchemaPopover
from .components.sort_group_popover import SortGroupPopover
from .components.template_modal import TemplateModal
from .context import UIContext
from .events import EventBus, Events
from .live_session import LiveSession
from .mock_session import MockSession
from .theme import apply_theme
from .views.database_screen import DatabaseScreen
from .views.linked_view_embed import DashboardPage

logger = logging.getLogger(__name__)


def _should_try_live_db(services: Container) -> bool:
    cfg = services.config
    return bool(cfg.db.password or cfg.current_user_id or cfg.db.user != "root")


class TaskWorkspaceApp(tk.Tk):
    def __init__(self, services: Container) -> None:
        super().__init__()
        self.title(f"Sổ Ghi Chú Cá Nhân {__version__}")
        self.geometry("1280x760")
        self.minsize(960, 560)
        self._theme_name = "light"
        self._palette = apply_theme(self, self._theme_name)
        self.report_callback_exception = self._on_unhandled_error

        self.ctx = UIContext(services=services, bus=EventBus())
        self._live_mode = False
        self.session: MockSession | LiveSession = self._create_session(services)

        self.session.callbacks.on_row_open = self.open_peek
        self.session.callbacks.on_open_filter = self.open_filter_popover
        self.session.callbacks.on_open_sort = self.open_sort_group_popover
        self.session.callbacks.on_open_group = self.open_sort_group_popover
        self.session.callbacks.on_open_properties = self.open_schema_popover
        self.session.callbacks.on_search = self.session.set_search_query
        self.session.callbacks.on_page_delete = self._delete_page_with_confirm

        self._popovers: dict[str, tk.Toplevel] = {}
        self._peek_win: tk.Toplevel | None = None
        self._peek_widget: PeekWindow | None = None
        self._peek_page_id: str | None = None

        status_bar = ttk.Frame(self, style="StatusBar.TFrame", padding=(12, 4))
        status_bar.pack(side="bottom", fill="x")
        ttk.Separator(self, orient="horizontal").pack(side="bottom", fill="x")

        self._conn_dot = ttk.Label(
            status_bar,
            text="●" if self._live_mode else "○",
            style="StatusBar.TLabel",
            foreground=self._palette["success"] if self._live_mode else self._palette["warning"],
        )
        self._conn_dot.pack(side="left", padx=(0, 6))
        self.status = ttk.Label(status_bar, text="", style="StatusBar.TLabel", anchor="w")
        self.status.pack(side="left", fill="x", expand=True)
        ttk.Label(
            status_bar,
            text="Ctrl+N: Ghi chú mới  •  Ctrl+F: Tìm kiếm  •  F5: Làm mới  •  Esc: Đóng",
            style="StatusBar.TLabel",
        ).pack(side="right")

        panes = ttk.PanedWindow(self, orient="horizontal")
        panes.pack(fill="both", expand=True)

        self.sidebar = ttk.Frame(panes, style="Panel.TFrame", padding=(12, 14), width=225)
        self.sidebar.pack_propagate(False)
        self._build_sidebar()

        self._main_container = ttk.Frame(panes)
        self._main_container.columnconfigure(0, weight=1)
        self._main_container.rowconfigure(0, weight=1)

        self._content_frame = ttk.Frame(self._main_container)
        self._content_frame.grid(row=0, column=0, sticky="nsew")
        self._content_frame.columnconfigure(0, weight=1)
        self._content_frame.rowconfigure(0, weight=1)

        self.screen = DatabaseScreen(self._content_frame, self.session.callbacks)
        self.dashboard = DashboardPage(self._content_frame, self.session.callbacks)
        self.screen.grid(row=0, column=0, sticky="nsew")
        self.dashboard.grid(row=0, column=0, sticky="nsew")
        self.current_page = "database"

        self._peek_sep = ttk.Separator(self._main_container, orient="vertical")
        self._side_peek_host = ttk.Frame(self._main_container, width=460)
        self._side_peek_host.pack_propagate(False)

        panes.add(self.sidebar, weight=0)
        panes.add(self._main_container, weight=1)
        self._panes = panes
        self.after(50, lambda: self._panes.sashpos(0, 225))

        self.session.on_render = self.screen.render
        self.session.on_dashboard_render = self.dashboard.render
        self.ctx.bus.subscribe(Events.DATABASE_SELECTED, self._on_database_selected)
        self.ctx.bus.subscribe(Events.STATUS_MESSAGE, self._on_status_message)
        self.ctx.bus.subscribe(Events.PAGE_UPDATED, self._on_page_updated)
        self.ctx.bus.subscribe(Events.SCHEMA_CHANGED, self._on_schema_changed)
        self.screen.render(self.session.props)
        self._raise_page("database")

        self.bind("<F5>", lambda _e: self.refresh_workspace())
        self.bind("<Escape>", lambda _e: self.close_peek())
        self.bind("<Control-f>", self._focus_search)
        self.bind("<Control-n>", self._shortcut_new_note)

        if self._live_mode:
            self.status.configure(text="Sẵn sàng • Dữ liệu đã đồng bộ")
            services.recurring.start(interval_seconds=60)
        else:
            self.status.configure(text="Chế độ ngoại tuyến (chưa kết nối CSDL)")

        self._fired_reminders: set[tuple[str, str]] = set()
        self._reminder_job: str | None = self.after(15_000, self._check_reminders)

    def _build_sidebar(self) -> None:
        brand = ttk.Frame(self.sidebar, style="Panel.TFrame")
        brand.pack(fill="x", pady=(0, 12))
        ttk.Label(
            brand, text="◆ Sổ Ghi Chú", font=("Segoe UI", 12, "bold"), style="Panel.TLabel"
        ).pack(anchor="w")

        db_hdr = ttk.Frame(self.sidebar, style="Panel.TFrame")
        db_hdr.pack(fill="x", pady=(4, 4))
        ttk.Label(db_hdr, text="SỔ GHI CHÚ", style="PanelHeader.TLabel").pack(side="left")

        self.database_list = tk.Listbox(
            self.sidebar,
            activestyle="none",
            exportselection=False,
            borderwidth=0,
            highlightthickness=0,
            font=("Segoe UI", 10),
            bg=self._palette["panel"],
            fg=self._palette["fg"],
            selectbackground=self._palette["select_bg"],
            selectforeground=self._palette["select_fg"],
            cursor="hand2",
        )
        self._populate_database_list()
        self.database_list.pack(fill="both", expand=True, pady=(2, 8))
        self.database_list.bind("<<ListboxSelect>>", self._on_database_clicked)

        ttk.Button(
            self.sidebar, text="+  Tạo sổ mới", style="Nav.TButton", command=self.create_database_interactive
        ).pack(fill="x", pady=(0, 2))
        ttk.Button(
            self.sidebar, text="🗑  Xoá sổ đang chọn", style="Nav.TButton", command=self.delete_database_interactive
        ).pack(fill="x", pady=(0, 10))

        ttk.Separator(self.sidebar, orient="horizontal").pack(fill="x", pady=(0, 8))
        ttk.Label(self.sidebar, text="TIỆN ÍCH", style="PanelHeader.TLabel").pack(anchor="w", pady=(0, 4))

        ttk.Button(self.sidebar, text="⊞  Tổng quan", style="Nav.TButton", command=self.show_dashboard).pack(
            fill="x", pady=1
        )
        ttk.Button(
            self.sidebar, text="⏱  Mẫu & Lịch lặp", style="Nav.TButton", command=self.open_template_modal
        ).pack(fill="x", pady=1)
        ttk.Button(
            self.sidebar, text="⚡  Tự động hóa", style="Nav.TButton", command=self.open_automation_builder
        ).pack(fill="x", pady=1)

        ttk.Separator(self.sidebar, orient="horizontal").pack(fill="x", pady=8)
        ttk.Button(self.sidebar, text="↻  Làm mới (F5)", style="Nav.TButton", command=self.refresh_workspace).pack(
            fill="x", pady=1
        )
        self._theme_btn = ttk.Button(
            self.sidebar, text="🌙  Giao diện Tối", style="Nav.TButton", command=self.toggle_theme
        )
        self._theme_btn.pack(fill="x", pady=1)

    def _populate_database_list(self, select_index: int = 0) -> None:
        self.database_list.delete(0, "end")
        for database in self.session.databases:
            icon = database.get("icon") or "📄"
            self.database_list.insert("end", f" {icon}  {database['name']}")
        if self.session.databases:
            idx = max(0, min(select_index, len(self.session.databases) - 1))
            self.database_list.selection_set(idx)

    def toggle_theme(self) -> None:
        self._theme_name = "dark" if self._theme_name == "light" else "light"
        self._palette = apply_theme(self, self._theme_name)
        self.database_list.configure(
            bg=self._palette["panel"],
            fg=self._palette["fg"],
            selectbackground=self._palette["select_bg"],
            selectforeground=self._palette["select_fg"],
        )
        self.screen.tabs.apply_palette(self._palette)
        self.screen.render(self.session.props)
        if self.current_page == "dashboard":
            self.dashboard.render(self.session.dashboard_blocks())
        self._conn_dot.configure(
            foreground=self._palette["success"] if self._live_mode else self._palette["warning"]
        )
        self._theme_btn.configure(
            text="☀  Giao diện Sáng" if self._theme_name == "dark" else "🌙  Giao diện Tối"
        )
        self.ctx.bus.publish(
            Events.STATUS_MESSAGE,
            text=f"Đã chuyển sang giao diện {'Tối' if self._theme_name == 'dark' else 'Sáng'}.",
        )

    def _focus_search(self, _event: object = None) -> None:
        if self.current_page == "database":
            self.screen.toolbar.search_entry.focus_set()
            self.screen.toolbar.search_entry.selection_range(0, "end")

    def _shortcut_new_note(self, _event: object = None) -> None:
        if self.current_page == "database":
            self.session.callbacks.on_page_create({})

    def refresh_workspace(self) -> None:
        if isinstance(self.session, LiveSession):
            self.session.reload_databases()
            cur_idx = next(
                (i for i, d in enumerate(self.session.databases) if d["id"] == self.session.database_id), 0
            )
            self._populate_database_list(cur_idx)
            self.session.refresh()
            if self.current_page == "dashboard":
                self.dashboard.render(self.session.dashboard_blocks())
            self.ctx.bus.publish(Events.STATUS_MESSAGE, text="Đã làm mới dữ liệu từ MySQL.")
        else:
            self.screen.render(self.session.props)
            self.ctx.bus.publish(Events.STATUS_MESSAGE, text="Đã làm mới giao diện.")

    def create_database_interactive(self) -> None:
        name = simpledialog.askstring("Tạo sổ ghi chú mới", "Nhập tên sổ ghi chú:", parent=self)
        if not name or not name.strip():
            return
        clean = name.strip()
        if isinstance(self.session, LiveSession):
            self.session.create_database(clean, id_prefix="NOTE")
            cur_idx = next(
                (i for i, d in enumerate(self.session.databases) if d["id"] == self.session.database_id), 0
            )
            self._populate_database_list(cur_idx)
            self._raise_page("database")
        else:
            self.ctx.bus.publish(Events.STATUS_MESSAGE, text=f"Chế độ cục bộ không lưu sổ mới “{clean}”.")

    def delete_database_interactive(self) -> None:
        if len(self.session.databases) <= 1:
            messagebox.showinfo(
                "Không thể xoá",
                "Ứng dụng cần giữ lại ít nhất 1 sổ ghi chú.",
                parent=self,
            )
            return
        cur = next((d for d in self.session.databases if d["id"] == self.session.database_id), None)
        if cur is None:
            return
        if not messagebox.askyesno(
            "Xoá sổ ghi chú",
            f"Bạn có chắc muốn xoá sổ “{cur['name']}” và toàn bộ ghi chú bên trong?",
            parent=self,
        ):
            return
        self.close_peek()
        self.session.delete_database(cur["id"])
        self._populate_database_list(0)
        self._raise_page("database")

    def _create_session(self, services: Container) -> MockSession | LiveSession:
        if _should_try_live_db(services) and services.db.ping():
            try:
                live = LiveSession(services, self.ctx.bus)
                self._live_mode = True
                return live
            except Exception as exc:
                logger.warning("Không thể mở LiveSession (%s), chuyển về Mock Props.", exc)
        return MockSession(self.ctx.bus)

    def _on_database_clicked(self, _event: object = None) -> None:
        selection = self.database_list.curselection()
        if selection and 0 <= selection[0] < len(self.session.databases):
            self.ctx.bus.publish(Events.DATABASE_SELECTED, database_id=self.session.databases[selection[0]]["id"])

    def _raise_page(self, page: str) -> None:
        self.current_page = page
        (self.screen if page == "database" else self.dashboard).tkraise()

    def _on_database_selected(self, database_id: str) -> None:
        self.close_peek()
        self.screen.toolbar.search_var.set("")
        self._raise_page("database")
        self.session.select_database(database_id)

    def _on_page_updated(self, **_kwargs: Any) -> None:
        if isinstance(self.session, LiveSession):
            self.session.refresh()
        else:
            self.screen.render(self.session.props)

    def _on_schema_changed(self, **_kwargs: Any) -> None:
        if isinstance(self.session, LiveSession):
            self.session.refresh()

    def _delete_page_with_confirm(self, page_id: str) -> None:
        title = next((p.get("title", "") for p in self.session.props.get("pages", []) if p["id"] == page_id), page_id)
        if not messagebox.askyesno(
            "Chuyển vào thùng rác",
            f"Chuyển ghi chú “{title}” vào thùng rác?",
            parent=self,
        ):
            return
        self._delete_page(page_id)

    def _delete_page(self, page_id: str) -> None:
        if self._peek_page_id == page_id:
            self.close_peek()
        self.session.delete_page(page_id)

    def show_dashboard(self) -> None:
        """Hiện trang Dashboard (các khối Linked View, )."""
        self.close_peek()
        self.dashboard.render(self.session.dashboard_blocks())
        self._raise_page("dashboard")

    def _open_singleton_window(self, key: str, title: str, width: int, height: int) -> tk.Toplevel | None:
        existing = self._popovers.get(key)
        if existing is not None and existing.winfo_exists():
            existing.deiconify()
            existing.lift()
            existing.focus_force()
            return None
        win = tk.Toplevel(self)
        win.title(title)
        win.transient(self)
        win.configure(background=self._palette["bg"])
        self._center_window(win, width, height)
        win.bind("<Escape>", lambda _e, w=win: w.destroy())
        win.bind("<Destroy>", lambda _e, k=key: self._popovers.pop(k, None))
        self._popovers[key] = win
        return win

    def _center_window(self, win: tk.Toplevel, width: int, height: int) -> None:
        self.update_idletasks()
        x = self.winfo_rootx() + max(0, (self.winfo_width() - width) // 2)
        y = self.winfo_rooty() + max(0, (self.winfo_height() - height) // 2)
        win.geometry(f"{width}x{height}+{x}+{y}")

    def close_peek(self) -> None:
        if self._peek_win is not None and self._peek_win.winfo_exists():
            self._peek_win.destroy()
        self._peek_win = None
        if self._peek_widget is not None:
            with contextlib.suppress(tk.TclError):
                self._peek_widget.destroy()
            self._peek_widget = None
        self._peek_page_id = None
        self._peek_sep.grid_forget()
        self._side_peek_host.grid_forget()
        self._content_frame.grid(row=0, column=0, sticky="nsew")

    def open_peek(self, page_id: str, mode: OpenMode | None = None) -> None:
        self.close_peek()
        props = self.session.props
        page_data = next((p for p in props.get("pages", []) if p["id"] == page_id), None)
        if mode is None:
            mode_raw = (props.get("view", {}).get("view_config") or {}).get("open_mode", "side_peek")
            try:
                mode = OpenMode(mode_raw)
            except ValueError:
                mode = OpenMode.SIDE_PEEK

        self._peek_page_id = page_id

        def _switch_mode(new_mode: OpenMode) -> None:
            if new_mode is not mode:
                self.open_peek(page_id, mode=new_mode)

        if mode is OpenMode.CENTER_PEEK:
            win = tk.Toplevel(self)
            win.title(f"Chi tiết: {(page_data or {}).get('title') or page_id}")
            win.transient(self)
            win.configure(background=self._palette["bg"])
            self._center_window(win, 720, 620)
            win.bind("<Escape>", lambda _e: self.close_peek())
            win.protocol("WM_DELETE_WINDOW", self.close_peek)
            self._peek_win = win
            host: tk.Misc = win
        elif mode is OpenMode.FULL_PAGE:
            self._content_frame.grid_remove()
            self._side_peek_host.configure(width=0)
            self._side_peek_host.pack_propagate(True)
            self._side_peek_host.grid(row=0, column=0, columnspan=3, sticky="nsew")
            host = self._side_peek_host
        else:
            self._content_frame.grid(row=0, column=0, sticky="nsew")
            self._peek_sep.grid(row=0, column=1, sticky="ns")
            self._side_peek_host.configure(width=460)
            self._side_peek_host.pack_propagate(False)
            self._side_peek_host.grid(row=0, column=2, sticky="ns")
            host = self._side_peek_host

        peek = PeekWindow(
            host,
            self.ctx,
            page_id,
            mode=mode,
            page_data=page_data if not self._live_mode else None,
            properties=props.get("properties", []),
            on_close=self.close_peek,
            on_mode_change=_switch_mode,
            on_property_change=None if self._live_mode else self.session.edit_cell,
            on_delete=self._delete_page,
        )
        peek.pack(fill="both", expand=True)
        self._peek_widget = peek

    def open_schema_popover(self) -> None:
        self.ctx.bus.publish(Events.STATUS_MESSAGE, text="Mở quản lý thuộc tính")
        win = self._open_singleton_window("schema", "Quản lý thuộc tính", 540, 500)
        if win is None:
            return
        props = self.session.props
        SchemaPopover(
            win,
            self.ctx,
            self.session.database_id,
            properties=None if self._live_mode else props.get("properties", []),
            on_changed=None if self._live_mode else self.session.apply_schema_properties,
        ).pack(fill="both", expand=True)

    def open_filter_popover(self) -> None:
        self.ctx.bus.publish(Events.STATUS_MESSAGE, text="Mở bộ lọc (Filter)")
        win = self._open_singleton_window("filter", "Bộ lọc nâng cao", 600, 420)
        if win is None:
            return
        props = self.session.props
        tree = FilterGroup.from_json(props.get("view", {}).get("filter_config"))

        def _apply(group: FilterGroup) -> None:
            self.session.apply_filter(group)
            win.destroy()

        FilterPopover(win, props.get("properties", []), tree, on_apply=_apply).pack(fill="both", expand=True)

    def open_sort_group_popover(self) -> None:
        self.ctx.bus.publish(Events.STATUS_MESSAGE, text="Mở sắp xếp & gom nhóm")
        win = self._open_singleton_window("sort_group", "Sắp xếp & Gom nhóm", 480, 380)
        if win is None:
            return
        props = self.session.props
        view = props.get("view", {})
        sorts = tuple(SortRule(s["property_id"], s.get("direction", "asc")) for s in (view.get("sort_config") or []))
        grp_raw = view.get("group_config")
        grp = GroupConfig(grp_raw["property_id"], bool(grp_raw.get("hide_empty_groups"))) if grp_raw else None

        def _apply(new_sorts: tuple[SortRule, ...], new_group: GroupConfig | None) -> None:
            self.session.apply_sort_group(new_sorts, new_group)
            win.destroy()

        SortGroupPopover(win, props.get("properties", []), sorts, grp, on_apply=_apply).pack(fill="both", expand=True)

    def open_template_modal(self) -> None:
        win = self._open_singleton_window("template", "Mẫu ghi chú & Lịch lặp lại", 640, 640)
        if win is None:
            return
        props = self.session.props
        notebook = ttk.Notebook(win)
        notebook.pack(fill="both", expand=True, padx=6, pady=6)

        saved_schedule: dict[str, Any] = {}

        def _on_tpl_save(payload: dict[str, Any]) -> None:
            if isinstance(self.session, LiveSession):
                self.session.save_template_and_schedule(payload, saved_schedule or None)
            else:
                self.ctx.bus.publish(Events.STATUS_MESSAGE, text=f"Đã lưu mẫu '{payload['name']}' (Mock).")
            win.destroy()

        def _on_repeat_save(sched: dict[str, Any]) -> None:
            saved_schedule.clear()
            saved_schedule.update(sched)
            summary = f"Lịch lặp: {sched['frequency']} lúc {sched['run_time'][:5]}"
            tpl_tab.set_schedule_summary(summary)
            self.ctx.bus.publish(
                Events.STATUS_MESSAGE,
                text=f"Đã gắn lịch lặp {sched['frequency']} lúc {sched['run_time'][:5]} — hãy bấm 'Lưu mẫu' ở tab Mẫu.",
            )

        tpl_tab = TemplateModal(
            notebook, self.ctx, self.session.database_id, properties=props.get("properties", []), on_saved=_on_tpl_save
        )
        rep_tab = RepeatDialog(notebook, on_save=_on_repeat_save)
        notebook.add(tpl_tab, text="Mẫu ghi chú")
        notebook.add(rep_tab, text="Lịch lặp tự động")

    def open_automation_builder(self) -> None:
        win = self._open_singleton_window("automation", "Tự động hóa (Khi → Thực hiện)", 520, 460)
        if win is None:
            return
        props = self.session.props

        def _on_create(payload: dict[str, Any]) -> None:
            if isinstance(self.session, LiveSession):
                self.session.save_automation(payload)
            else:
                self.ctx.bus.publish(Events.STATUS_MESSAGE, text=f"Đã tạo Automation '{payload['name']}' (Mock).")
            win.destroy()

        AutomationBuilder(win, props.get("properties", []), on_create=_on_create).pack(fill="both", expand=True)

    def _on_status_message(self, text: str) -> None:
        self.status.configure(text=text)

    def _check_reminders(self) -> None:
        """Kiểm tra định kỳ các lời nhắc nhở (cột Date có giờ hoặc nhắc đến hạn) và báo popup."""
        self._reminder_job = None
        try:
            now = datetime.now()
            props = self.session.props or {}
            date_prop_ids = [
                p["id"]
                for p in props.get("properties", [])
                if p.get("type") == "date"
            ]
            for page in props.get("pages", []):
                vals = page.get("values") or {}
                for pid in date_prop_ids:
                    v = vals.get(pid) or {}
                    start_raw = str(v.get("start") or "").strip()
                    if not start_raw or ("T" not in start_raw and " " not in start_raw):
                        continue
                    try:
                        due_dt = datetime.fromisoformat(start_raw.replace(" ", "T")[:19])
                    except ValueError:
                        continue
                    key = (str(page["id"]), start_raw)
                    if due_dt <= now and key not in self._fired_reminders:
                        self._fired_reminders.add(key)
                        title = page.get("title") or "Ghi chú"
                        self.ctx.bus.publish(Events.STATUS_MESSAGE, text=f"⏰ Nhắc nhở: {title} ({start_raw})")
                        when_text = start_raw.replace("T", " ")
                        messagebox.showinfo(
                            "⏰ Nhắc nhở ghi chú",
                            f"Đã đến giờ nhắc nhở cho ghi chú:\n\n• {title}\n• Thời gian: {when_text}",
                            parent=self,
                        )
        except Exception:
            logger.debug("Bỏ qua lỗi kiểm tra nhắc nhở", exc_info=True)
        with contextlib.suppress(tk.TclError):
            if self.winfo_exists():
                self._reminder_job = self.after(15_000, self._check_reminders)

    def destroy(self) -> None:
        if self._reminder_job is not None:
            with contextlib.suppress(tk.TclError):
                self.after_cancel(self._reminder_job)
            self._reminder_job = None
        try:
            self.ctx.services.recurring.stop()
            self.ctx.services.db.close()
        except Exception:
            pass
        super().destroy()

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
