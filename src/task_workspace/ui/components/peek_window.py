"""Cửa sổ chi tiết Task: Side Peek / Center Peek / Full Page — chủ sở hữu: TV-03 (CMP-02, US-01.2).

Gồm 3 phần: Tiêu đề, Bảng thuộc tính (dùng `property_cells`), Vùng soạn thảo khối (`block_editor`).
Mọi chỉnh sửa Properties lưu ngay (auto-save) và phát `Events.PAGE_UPDATED` để bảng bên ngoài
cập nhật không cần nút "Lưu".
"""

from __future__ import annotations

import contextlib
import queue
import threading
import tkinter as tk
from collections.abc import Callable
from dataclasses import asdict
from tkinter import ttk
from typing import Any

from ...exceptions import TaskWorkspaceError
from ...models import OpenMode, PageWithValues, PropertyDefinition, PropertyType
from ..context import UIContext
from ..events import Events
from .block_editor import BlockEditor
from .property_cells import PropertyCell, create_cell

_MODE_LABELS: tuple[tuple[OpenMode, str], ...] = (
    (OpenMode.SIDE_PEEK, "Side Peek"),
    (OpenMode.CENTER_PEEK, "Center Peek"),
    (OpenMode.FULL_PAGE, "Full Page"),
)


def _prop_to_dict(defn: PropertyDefinition | dict[str, Any]) -> dict[str, Any]:
    if isinstance(defn, dict):
        return dict(defn)
    return asdict(defn)


class PeekWindow(ttk.Frame):
    task_code = "CMP-02"

    def __init__(
        self,
        parent: tk.Misc,
        ctx: UIContext,
        page_id: str,
        mode: OpenMode = OpenMode.SIDE_PEEK,
        properties: list[PropertyDefinition | dict[str, Any]] | None = None,
        on_close: Callable[[], None] | None = None,
        on_mode_change: Callable[[OpenMode], None] | None = None,
        debounce_ms: int = 250,
    ) -> None:
        super().__init__(parent, style="Panel.TFrame", padding=12)
        self.ctx = ctx
        self.page_id = page_id
        self.mode = mode
        self._provided_properties = [_prop_to_dict(p) for p in properties] if properties is not None else None
        self.on_close = on_close
        self.on_mode_change = on_mode_change
        self.debounce_ms = debounce_ms

        self._page_data: PageWithValues | None = None
        self._cells: dict[str, PropertyCell] = {}
        self._title_timer: str | None = None
        self._inflight_threads: list[threading.Thread] = []
        self._lock = threading.Lock()
        self._ui_queue: queue.SimpleQueue[Callable[[], None]] = queue.SimpleQueue()
        self._poll_timer: str | None = None
        self._destroyed = False

        self.save_status_var = tk.StringVar(value="Đã lưu")
        self.title_var = tk.StringVar(value="")
        self.task_code_var = tk.StringVar(value="")
        self._mode_buttons: dict[OpenMode, ttk.Button] = {}

        self._build_chrome()
        self.bind("<Destroy>", self._on_destroy)
        self._schedule_queue_poll()
        self.set_mode(self.mode, notify=False)
        self.load()

    def _on_destroy(self, event: tk.Event) -> None:
        if event.widget is self:
            self._destroyed = True
            if self._poll_timer:
                with contextlib.suppress(tk.TclError):
                    self.after_cancel(self._poll_timer)
                self._poll_timer = None

    def _schedule_queue_poll(self) -> None:
        if self._destroyed:
            return
        self._drain_ui_queue()
        with contextlib.suppress(tk.TclError):
            self._poll_timer = self.after(30, self._schedule_queue_poll)

    def _drain_ui_queue(self) -> None:
        while not self._ui_queue.empty():
            try:
                fn = self._ui_queue.get_nowait()
            except queue.Empty:
                break
            if not self._destroyed:
                fn()

    def _build_chrome(self) -> None:
        # Thanh công cụ trên cùng: nút đổi chế độ ở góc trên trái (UC-01.2 A1), trạng thái lưu & đóng ở góc phải
        header = ttk.Frame(self)
        header.pack(fill="x", pady=(0, 10))

        mode_bar = ttk.Frame(header)
        mode_bar.pack(side="left")
        for m, label in _MODE_LABELS:
            btn = ttk.Button(mode_bar, text=label, command=lambda target=m: self.set_mode(target))
            btn.pack(side="left", padx=(0, 4))
            self._mode_buttons[m] = btn

        right_bar = ttk.Frame(header)
        right_bar.pack(side="right")
        self.status_label = ttk.Label(right_bar, textvariable=self.save_status_var, style="Muted.TLabel")
        self.status_label.pack(side="left", padx=(0, 8))
        ttk.Button(right_bar, text="✕", width=3, command=self._handle_close).pack(side="right")

        # Vùng nội dung 3 phần: Tiêu đề -> Bảng thuộc tính -> BlockEditor
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True)

        title_row = ttk.Frame(body)
        title_row.pack(fill="x", pady=(0, 10))
        self.code_badge = ttk.Label(
            title_row, textvariable=self.task_code_var, style="Muted.TLabel", font=("Consolas", 9)
        )
        self.code_badge.pack(side="left", padx=(0, 8))
        self.title_entry = tk.Entry(
            title_row,
            textvariable=self.title_var,
            font=("Segoe UI", 15, "bold"),
            relief="flat",
            bg="#FFFFFF",
            highlightthickness=1,
            highlightbackground="#E3E2E0",
            highlightcolor="#0969DA",
        )
        self.title_entry.pack(side="left", fill="x", expand=True)
        self.title_entry.bind("<KeyRelease>", self._on_title_key)
        self.title_entry.bind("<FocusOut>", lambda _e: self._flush_title())
        self.title_entry.bind("<Return>", lambda _e: self._flush_title())

        ttk.Separator(body).pack(fill="x", pady=(0, 8))

        self.props_frame = ttk.Frame(body)
        self.props_frame.pack(fill="x", pady=(0, 10))
        self.props_frame.columnconfigure(1, weight=1)

        ttk.Separator(body).pack(fill="x", pady=(0, 8))

        self.block_editor = BlockEditor(
            body,
            self.ctx,
            self.page_id,
            on_status_change=self._set_save_status,
            debounce_ms=self.debounce_ms,
        )
        self.block_editor.pack(fill="both", expand=True)

    def _set_save_status(self, text: str) -> None:
        if not self._destroyed:
            self.save_status_var.set(text)

    def _safe_after(self, fn: Callable[[], None]) -> None:
        if not self._destroyed:
            self._ui_queue.put(fn)

    def _handle_close(self) -> None:
        self.flush_saves()
        if self.on_close is not None:
            self.on_close()
        else:
            self.destroy()

    def set_mode(self, mode: OpenMode, notify: bool = True) -> None:
        """Chuyển Side peek ⇄ Center peek ⇄ Full page (UC-01.2 A1)."""
        self.mode = mode
        for m, btn in self._mode_buttons.items():
            btn.state(["disabled"] if m == mode else ["!disabled"])
        self._apply_mode_geometry()
        if notify and self.on_mode_change is not None:
            self.on_mode_change(mode)

    def _apply_mode_geometry(self) -> None:
        """Điều chỉnh bố cục tương ứng nếu cửa sổ đang dùng `place` trên container cha."""
        if self.winfo_manager() != "place":
            return
        if self.mode == OpenMode.SIDE_PEEK:
            # Trượt từ bên phải, vẫn để lộ bảng bên trái
            self.place_configure(relx=0.45, rely=0.0, relwidth=0.55, relheight=1.0, anchor="nw")
        elif self.mode == OpenMode.CENTER_PEEK:
            self.place_configure(relx=0.5, rely=0.5, relwidth=0.72, relheight=0.84, anchor="center")
        else:
            self.place_configure(relx=0.0, rely=0.0, relwidth=1.0, relheight=1.0, anchor="nw")

    def place_in_host(self) -> None:
        """Hiển thị `PeekWindow` đè lên widget cha theo chế độ `self.mode` hiện tại."""
        self.place(relx=0.45, rely=0.0, relwidth=0.55, relheight=1.0, anchor="nw")
        self._apply_mode_geometry()
        self.lift()

    def load(self) -> None:
        """Nạp thông tin Page + danh sách thuộc tính qua `ctx.services`."""
        try:
            page_with_vals = self.ctx.services.pages.get_page(self.page_id)
        except NotImplementedError:
            self._set_save_status("Chế độ ngoại tuyến (PageService chưa sẵn sàng)")
            return
        except TaskWorkspaceError as exc:
            self._set_save_status(f"Lỗi tải trang: {exc}")
            return

        self._page_data = page_with_vals
        page = page_with_vals.page
        self.title_var.set(page.title)
        self.task_code_var.set(page.task_code or "")

        prop_defs = self._resolve_properties(page.database_id)
        self._render_properties(prop_defs, page_with_vals.values)

    def _resolve_properties(self, database_id: str | None) -> list[dict[str, Any]]:
        if self._provided_properties is not None:
            return self._provided_properties
        if not database_id:
            return []
        try:
            return [_prop_to_dict(p) for p in self.ctx.services.schema.list_properties(database_id)]
        except (NotImplementedError, TaskWorkspaceError):
            return []

    def _render_properties(self, prop_defs: list[dict[str, Any]], values: dict[str, dict[str, Any]]) -> None:
        for child in self.props_frame.winfo_children():
            child.destroy()
        self._cells.clear()

        current_user = self.ctx.services.session.current_user
        current_uid = current_user.id if current_user is not None else "u-me"

        row_idx = 0
        for defn in prop_defs:
            if defn.get("type") == PropertyType.TITLE.value:
                continue
            pid = str(defn["id"])
            ttk.Label(self.props_frame, text=str(defn.get("name", pid)), style="Muted.TLabel", width=18).grid(
                row=row_idx, column=0, sticky="w", pady=3, padx=(0, 8)
            )
            val = values.get(pid)
            if defn.get("type") == PropertyType.ID.value and not val and self._page_data is not None:
                val = {"text": self._page_data.page.task_code or ""}

            cell = create_cell(
                self.props_frame,
                defn,
                val,
                on_change=lambda new_val, prop_id=pid: self._on_property_changed(prop_id, new_val),
                readonly=defn.get("type") in (PropertyType.ID.value, PropertyType.ROLLUP.value),
                compact=False,
                current_user_id=current_uid,
            )
            cell.grid(row=row_idx, column=1, sticky="ew", pady=3)
            self._cells[pid] = cell
            row_idx += 1

    def _run_save(self, work: Callable[[], Any], on_success: Callable[[], None] | None = None) -> None:
        self._set_save_status("Đang lưu…")

        def worker() -> None:
            try:
                work()
            except TaskWorkspaceError as exc:
                self._safe_after(lambda msg=f"Lỗi lưu: {exc}": self._set_save_status(msg))
                return
            except NotImplementedError as exc:
                self._safe_after(lambda msg=f"Chưa hỗ trợ lưu ({exc})": self._set_save_status(msg))
                return
            except Exception:
                self._safe_after(lambda: self._set_save_status("Không thể lưu thay đổi."))
                return

            def finish() -> None:
                self._set_save_status("Đã lưu")
                if on_success is not None:
                    on_success()

            self._safe_after(finish)

        t = threading.Thread(target=worker, daemon=True)
        with self._lock:
            self._inflight_threads = [th for th in self._inflight_threads if th.is_alive()]
            self._inflight_threads.append(t)
        t.start()

    def _on_title_key(self, _event: object = None) -> None:
        if self._title_timer:
            with contextlib.suppress(tk.TclError):
                self.after_cancel(self._title_timer)
        self._title_timer = self.after(self.debounce_ms, self._flush_title)

    def _flush_title(self) -> None:
        if self._title_timer:
            with contextlib.suppress(tk.TclError):
                self.after_cancel(self._title_timer)
            self._title_timer = None
        if self._page_data is None:
            return
        new_title = self.title_var.get()
        if new_title == self._page_data.page.title:
            return
        self._page_data.page.title = new_title
        pid = self.page_id
        pages_svc = self.ctx.services.pages
        self._run_save(
            lambda: pages_svc.update_title(pid, new_title),
            on_success=lambda: self.ctx.bus.publish(Events.PAGE_UPDATED, page_id=pid),
        )

    def _on_property_changed(self, property_id: str, new_value: dict[str, Any]) -> None:
        """Auto-save ngay khi sửa thuộc tính và phát `Events.PAGE_UPDATED` để bảng ngoài đồng bộ."""
        if self._page_data is not None:
            self._page_data.values[property_id] = dict(new_value)
        pid = self.page_id
        pages_svc = self.ctx.services.pages
        self._run_save(
            lambda: pages_svc.set_property_value(pid, property_id, dict(new_value)),
            on_success=lambda: self.ctx.bus.publish(Events.PAGE_UPDATED, page_id=pid),
        )

    def flush_saves(self, timeout: float = 2.0) -> None:
        """Đẩy hết debounce timer và đợi các luồng lưu đang chạy xong."""
        self._flush_title()
        self.block_editor.flush_saves(timeout=timeout)
        with self._lock:
            threads = list(self._inflight_threads)
        for th in threads:
            th.join(timeout=timeout)
        self._drain_ui_queue()
