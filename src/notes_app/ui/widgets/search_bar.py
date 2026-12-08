"""SearchBar with debounced keyword updates and date/pin/sort filters (ORG-04)."""

from __future__ import annotations

from datetime import date, datetime, time
import re
import tkinter as tk
from tkinter import messagebox, ttk

from ...models import SortField
from ..events import Events


_SORTS = {
    "Cập nhật": SortField.UPDATED_AT,
    "Ngày tạo": SortField.CREATED_AT,
    "Tiêu đề": SortField.TITLE,
}


class SearchBar(ttk.Frame):
    """Search and filter controls that preserve Sidebar fields in the shared FilterState."""

    def __init__(self, parent, ctx) -> None:
        super().__init__(parent, padding=(10, 8))
        self.ctx = ctx
        self._pending_after: str | None = None
        self._syncing = False
        self.keyword = tk.StringVar(value=ctx.filters.query.keyword or "")

        self.columnconfigure(0, weight=1)
        entry = ttk.Entry(self, textvariable=self.keyword)
        entry.grid(row=0, column=0, sticky="ew")
        entry.bind("<Return>", self._commit_keyword)
        self._entry = entry
        ttk.Button(self, text="Xóa", command=self._clear_keyword).grid(row=0, column=1, padx=(6, 0))
        ttk.Button(self, text="Bộ lọc", command=self.open_filters).grid(row=0, column=2, padx=(6, 0))

        self.keyword.trace_add("write", self._schedule_keyword)
        self._unsubscribe = ctx.bus.subscribe(Events.FILTER_CHANGED, self._sync_from_filter_state)
        root = self.winfo_toplevel()
        self._root = root
        self._ctrl_f_binding = root.bind("<Control-f>", self._focus_search, add="+")
        self._filter_window: tk.Toplevel | None = None

    def _schedule_keyword(self, *_args) -> None:
        if self._syncing:
            return
        if self._pending_after is not None:
            self.after_cancel(self._pending_after)
        self._pending_after = self.after(300, self._commit_keyword)

    def _commit_keyword(self, _event=None) -> str:
        if self._pending_after is not None:
            self.after_cancel(self._pending_after)
        self._pending_after = None
        keyword = self.keyword.get().strip() or None
        if keyword != self.ctx.filters.query.keyword:
            self.ctx.filters.update(keyword=keyword)
        return "break"

    def _clear_keyword(self) -> None:
        self.keyword.set("")
        self._entry.focus_set()

    def _focus_search(self, _event=None) -> str:
        self._entry.focus_set()
        self._entry.selection_range(0, "end")
        return "break"

    def open_filters(self) -> None:
        if self._filter_window is not None and self._filter_window.winfo_exists():
            self._filter_window.lift()
            return
        query = self.ctx.filters.query
        window = tk.Toplevel(self)
        self._filter_window = window
        window.title("Bộ lọc ghi chú")
        window.transient(self.winfo_toplevel())
        window.resizable(False, False)
        body = ttk.Frame(window, padding=14)
        body.grid(sticky="nsew")

        ttk.Label(body, text="Từ ngày (YYYY-MM-DD)").grid(row=0, column=0, sticky="w")
        self._from_day = tk.StringVar(value=query.created_from.date().isoformat() if query.created_from else "")
        ttk.Entry(body, textvariable=self._from_day, width=16).grid(row=0, column=1, padx=(10, 0), pady=4)
        ttk.Label(body, text="Đến ngày (YYYY-MM-DD)").grid(row=1, column=0, sticky="w")
        self._to_day = tk.StringVar(value=query.created_to.date().isoformat() if query.created_to else "")
        ttk.Entry(body, textvariable=self._to_day, width=16).grid(row=1, column=1, padx=(10, 0), pady=4)

        self._only_pinned = tk.BooleanVar(value=query.only_pinned)
        ttk.Checkbutton(body, text="Chỉ ghi chú đã ghim", variable=self._only_pinned).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=4
        )
        current_sort = next((name for name, value in _SORTS.items() if value == query.sort_by), "Cập nhật")
        self._sort_name = tk.StringVar(value=current_sort)
        ttk.Label(body, text="Sắp xếp theo").grid(row=3, column=0, sticky="w")
        ttk.Combobox(body, textvariable=self._sort_name, values=tuple(_SORTS), state="readonly", width=14).grid(
            row=3, column=1, padx=(10, 0), pady=4
        )
        self._ascending = tk.BooleanVar(value=query.ascending)
        ttk.Checkbutton(body, text="Tăng dần", variable=self._ascending).grid(
            row=4, column=0, columnspan=2, sticky="w", pady=4
        )
        buttons = ttk.Frame(body)
        buttons.grid(row=5, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(buttons, text="Xóa bộ lọc", command=self._reset_filters).pack(side="left", padx=(0, 6))
        ttk.Button(buttons, text="Áp dụng", command=self._apply_filters).pack(side="left")
        window.protocol("WM_DELETE_WINDOW", window.destroy)

    def _apply_filters(self) -> None:
        try:
            from_day = self._parse_day(self._from_day.get(), "Từ ngày", end=False)
            to_day = self._parse_day(self._to_day.get(), "Đến ngày", end=True)
            if from_day is not None and to_day is not None and from_day > to_day:
                raise ValueError("Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.")
        except ValueError as exc:
            messagebox.showerror("Ngày không hợp lệ", str(exc), parent=self._filter_window)
            return
        self.ctx.filters.update(
            keyword=self.keyword.get().strip() or None,
            created_from=from_day,
            created_to=to_day,
            only_pinned=self._only_pinned.get(),
            sort_by=_SORTS[self._sort_name.get()],
            ascending=self._ascending.get(),
        )
        if self._filter_window is not None:
            self._filter_window.destroy()
            self._filter_window = None

    @staticmethod
    def _parse_day(value: str, label: str, *, end: bool) -> datetime | None:
        cleaned = value.strip()
        if not cleaned:
            return None
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", cleaned) is None:
            raise ValueError(f"{label} cần có dạng YYYY-MM-DD.")
        try:
            parsed = date.fromisoformat(cleaned)
        except ValueError as exc:
            raise ValueError(f"{label} cần có dạng YYYY-MM-DD.") from exc
        return datetime.combine(parsed, time.max if end else time.min)

    def _reset_filters(self) -> None:
        self._from_day.set("")
        self._to_day.set("")
        self._only_pinned.set(False)
        self._sort_name.set("Cập nhật")
        self._ascending.set(False)
        self.ctx.filters.update(
            keyword=self.keyword.get().strip() or None,
            created_from=None,
            created_to=None,
            only_pinned=False,
            sort_by=SortField.UPDATED_AT,
            ascending=False,
        )

    def _sync_from_filter_state(self, query, **_payload) -> None:
        current = query.keyword or ""
        if current == self.keyword.get():
            return
        self._syncing = True
        try:
            self.keyword.set(current)
        finally:
            self._syncing = False

    def destroy(self) -> None:
        if self._pending_after is not None:
            self.after_cancel(self._pending_after)
            self._pending_after = None
        if self._filter_window is not None and self._filter_window.winfo_exists():
            self._filter_window.destroy()
        self._unsubscribe()
        if self._ctrl_f_binding:
            self._root.unbind("<Control-f>", self._ctrl_f_binding)
        super().destroy()
