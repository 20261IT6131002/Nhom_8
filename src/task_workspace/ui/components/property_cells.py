"""Component hiển thị & chỉnh sửa từng kiểu thuộc tính — chủ sở hữu: TV-03 (CMP-01, US-01.1, US-04.1).

Là component THUẦN: nhận `definition` (dict cột) + `value` (value_json) và báo thay đổi qua `on_change(value_json)`;
không gọi service. TV-02 nhúng vào ô bảng / thẻ Kanban / Peek bằng `create_cell(...)`.
"""

from __future__ import annotations

import contextlib
import re
import tkinter as tk
from collections.abc import Callable
from datetime import date, datetime
from tkinter import ttk
from typing import Any

from ..theme import OPTION_COLORS

ChangeHandler = Callable[[dict[str, Any]], None]

# Bảng màu dự phòng nếu seed/config dùng tên màu mở rộng ngoài `OPTION_COLORS`
_EXTRA_OPTION_COLORS: dict[str, str] = {
    "emerald": "#D1FAE5",
    "teal": "#CCFBF1",
}

STATUS_GROUP_LABELS: dict[str, str] = {
    "todo": "To-do",
    "in_progress": "In Progress",
    "complete": "Complete",
}
STATUS_GROUP_ORDER: tuple[str, ...] = ("todo", "in_progress", "complete")

DEFAULT_MOCK_USERS: list[dict[str, str]] = [
    {"id": "u-me", "full_name": "Tôi (Me)", "email": "me@taskflow.vn"},
    {"id": "00000001-0000-4000-8000-000000000001", "full_name": "Nguyễn Minh Khôi", "email": "khoi.nguyen@taskflow.vn"},
    {"id": "00000001-0000-4000-8000-000000000002", "full_name": "Trần Thảo Vy", "email": "vy.tran@taskflow.vn"},
    {"id": "00000001-0000-4000-8000-000000000003", "full_name": "Lê Hoàng Nam", "email": "nam.le@taskflow.vn"},
    {"id": "00000001-0000-4000-8000-000000000004", "full_name": "Phạm Gia Huy", "email": "huy.pham@taskflow.vn"},
]


def resolve_option_color(color_name: str | None) -> str:
    """Trả về mã hex cho màu nhãn; tự fallback về màu mặc định nếu tên màu lạ."""
    key = (color_name or "default").lower()
    return OPTION_COLORS.get(key) or _EXTRA_OPTION_COLORS.get(key) or OPTION_COLORS["default"]


def format_date_display(value: dict[str, Any] | None) -> str:
    """Định dạng chuỗi hiển thị gọn cho giá trị Date theo `docs/data-contract.md`."""
    if not value or not value.get("start"):
        return ""
    include_time = bool(value.get("include_time"))
    start = _format_iso_part(str(value["start"]), include_time)
    end_raw = value.get("end")
    if end_raw:
        end = _format_iso_part(str(end_raw), include_time)
        return f"{start} → {end}"
    return start


def _format_iso_part(raw: str, include_time: bool) -> str:
    text = raw.strip()
    if include_time:
        return text.replace("T", " ")[:16]
    return text[:10]


def _normalize_date_input(raw_date: str, raw_time: str, include_time: bool) -> str | None:
    """Kiểm tra ngày `YYYY-MM-DD` (và giờ `HH:MM` nếu bật) → chuỗi ISO chuẩn hoặc None nếu rỗng."""
    cleaned = raw_date.strip()
    if not cleaned:
        return None
    date.fromisoformat(cleaned)
    if not include_time:
        return cleaned
    time_text = raw_time.strip() or "09:00"
    if not re.fullmatch(r"\d{2}:\d{2}(:\d{2})?", time_text):
        raise ValueError("Giờ phải có dạng HH:MM")
    parts = [int(p) for p in time_text.split(":")]
    if not (0 <= parts[0] <= 23 and 0 <= parts[1] <= 59):
        raise ValueError("Giờ không hợp lệ")
    hhmmss = f"{parts[0]:02d}:{parts[1]:02d}:{parts[2]:02d}" if len(parts) == 3 else f"{parts[0]:02d}:{parts[1]:02d}:00"
    return f"{cleaned}T{hhmmss}"


def _extract_date_and_time(raw: Any) -> tuple[str, str]:
    if not raw:
        return "", "09:00"
    text = str(raw).strip()
    date_part = text[:10]
    time_part = text[11:16] if len(text) >= 16 and text[10] in ("T", " ") else "09:00"
    return date_part, time_part


def _close_popover(win: tk.Toplevel | None) -> None:
    if win is not None:
        with contextlib.suppress(tk.TclError):
            win.destroy()


def _position_popover(anchor: tk.Widget, win: tk.Toplevel, width: int = 260, height: int = 240) -> None:
    win.update_idletasks()
    x = anchor.winfo_rootx()
    y = anchor.winfo_rooty() + max(anchor.winfo_height(), 22)
    win.geometry(f"{width}x{height}+{x}+{y}")


class PropertyCell(ttk.Frame):
    """Lớp cha cho mọi ô thuộc tính; đồng thời xử lý `text`, `url`, và kiểu lạ không làm vỡ giao diện."""

    type_name = "text"

    def __init__(
        self,
        parent: tk.Misc,
        definition: dict[str, Any],
        value: dict[str, Any] | None = None,
        on_change: ChangeHandler | None = None,
        readonly: bool = False,
        compact: bool = True,
        **_kwargs: Any,
    ) -> None:
        super().__init__(parent)
        self.definition = definition
        self.value = dict(value) if isinstance(value, dict) else value
        self.on_change = on_change
        self.readonly = readonly
        self.compact = compact
        self._editing = False
        self._entry: ttk.Entry | None = None
        self._popover: tk.Toplevel | None = None

        self._label = ttk.Label(self, anchor="w", cursor="" if self.readonly else "hand2")
        self._label.pack(fill="x", expand=True, anchor="w")
        if not self.readonly and self.definition.get("type", "text") in ("text", "url", "title"):
            self._label.bind("<Button-1>", self._start_inline_edit)
            self._label.bind("<Double-Button-1>", self._start_inline_edit)
        self.render_value()

    def set_value(self, value: dict[str, Any] | None) -> None:
        """Cập nhật giá trị hiển thị mà không phát `on_change`."""
        self.value = dict(value) if isinstance(value, dict) else value
        self.render_value()

    def emit_change(self, new_value: dict[str, Any]) -> None:
        """Cập nhật `self.value`, vẽ lại và gọi `on_change` đúng một lần khi giá trị thay đổi."""
        normalized = dict(new_value)
        if normalized == (self.value or {}):
            self.render_value()
            return
        self.value = normalized
        self.render_value()
        if self.on_change is not None:
            self.on_change(dict(normalized))

    def render_value(self) -> None:
        v = self.value or {}
        text = v.get("text")
        if text is None:
            text = v.get("label")
        if text is None:
            text = v.get("number")
        if text is None:
            text = v.get("start")
        if text is None and "checked" in v:
            text = "✓" if v["checked"] else ""
        if text is None:
            text = ""
        self._label.configure(text=str(text))

    def _start_inline_edit(self, _event: object = None) -> None:
        if self.readonly or self._editing:
            return
        self._editing = True
        self._label.pack_forget()
        current_text = str((self.value or {}).get("text") or "")
        var = tk.StringVar(value=current_text)
        entry = ttk.Entry(self, textvariable=var)
        entry.pack(fill="x", expand=True)
        entry.focus_set()
        entry.selection_range(0, "end")
        self._entry = entry

        def commit(_evt: object = None) -> None:
            if not self._editing:
                return
            self._editing = False
            new_text = var.get()
            with contextlib.suppress(tk.TclError):
                entry.destroy()
            self._entry = None
            self._label.pack(fill="x", expand=True, anchor="w")
            self.emit_change({"text": new_text})

        def cancel(_evt: object = None) -> None:
            if not self._editing:
                return
            self._editing = False
            with contextlib.suppress(tk.TclError):
                entry.destroy()
            self._entry = None
            self._label.pack(fill="x", expand=True, anchor="w")
            self.render_value()

        entry.bind("<Return>", commit)
        entry.bind("<FocusOut>", commit)
        entry.bind("<Escape>", cancel)

    def start_edit(self) -> None:
        """Mở chế độ chỉnh sửa theo kiểu của component (tiện cho bàn phím và test)."""
        if not self.readonly:
            self._start_inline_edit()


class TitleCell(PropertyCell):
    """Tên bản ghi (`{"text": "..."}`)."""

    type_name = "title"

    def render_value(self) -> None:
        text = (self.value or {}).get("text") or ""
        self._label.configure(text=str(text), font=("Segoe UI", 9, "bold") if not self.compact else ("Segoe UI", 9))


class _PillCell(PropertyCell):
    """Lớp nền dùng nhãn màu (pill) cho Status / Select / Multi-select."""

    def __init__(
        self,
        parent: tk.Misc,
        definition: dict[str, Any],
        value: dict[str, Any] | None = None,
        on_change: ChangeHandler | None = None,
        readonly: bool = False,
        compact: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, definition, value, on_change, readonly, compact=compact, **kwargs)
        self._label.pack_forget()
        self._pill_box = ttk.Frame(self)
        self._pill_box.pack(fill="x", expand=True, anchor="w")
        if not self.readonly:
            self._pill_box.bind("<Button-1>", lambda _e: self.start_edit())
        self.render_value()

    def _clear_pills(self) -> None:
        for child in self._pill_box.winfo_children():
            child.destroy()

    def _add_pill(self, text: str, color_name: str | None = None, muted: bool = False) -> None:
        bg = "#F6F8FA" if muted else resolve_option_color(color_name)
        fg = "#6E7781" if muted else "#1F2328"
        lbl = tk.Label(
            self._pill_box,
            text=text,
            bg=bg,
            fg=fg,
            padx=6,
            pady=1 if self.compact else 2,
            font=("Segoe UI", 8 if self.compact else 9),
            cursor="" if self.readonly else "hand2",
        )
        lbl.pack(side="left", padx=(0, 4))
        if not self.readonly:
            lbl.bind("<Button-1>", lambda _e: self.start_edit())


class StatusCell(_PillCell):
    """3 nhóm To-do / In Progress / Complete, nhiều nhãn mỗi nhóm."""

    type_name = "status"

    def _option_lookup(self) -> dict[str, tuple[str, dict[str, Any]]]:
        groups = (self.definition.get("config") or {}).get("groups") or {}
        found: dict[str, tuple[str, dict[str, Any]]] = {}
        for group_key in STATUS_GROUP_ORDER:
            for opt in groups.get(group_key, []):
                if opt.get("id"):
                    found[str(opt["id"])] = (group_key, opt)
        return found

    def render_value(self) -> None:
        if not hasattr(self, "_pill_box"):
            return
        self._clear_pills()
        v = self.value or {}
        opt_id = v.get("option_id")
        if not opt_id:
            self._add_pill("Chọn trạng thái..." if not self.readonly else "—", muted=True)
            return
        lookup = self._option_lookup()
        _, opt = lookup.get(str(opt_id), (v.get("group", "todo"), {}))
        label = v.get("label") or opt.get("label") or str(opt_id)
        color = opt.get("color") or "default"
        self._add_pill(str(label), color)

    def select_option(self, option_id: str) -> None:
        """Chọn một nhãn Status theo `option_id` và phát `on_change`."""
        if self.readonly:
            return
        lookup = self._option_lookup()
        if option_id not in lookup:
            return
        group_key, opt = lookup[option_id]
        _close_popover(self._popover)
        self._popover = None
        self.emit_change({"option_id": option_id, "label": opt.get("label", option_id), "group": group_key})

    def start_edit(self) -> None:
        if self.readonly:
            return
        _close_popover(self._popover)
        win = tk.Toplevel(self)
        win.title(self.definition.get("name", "Trạng thái"))
        win.transient(self.winfo_toplevel())
        self._popover = win

        groups = (self.definition.get("config") or {}).get("groups") or {}
        container = ttk.Frame(win, padding=8)
        container.pack(fill="both", expand=True)
        for group_key in STATUS_GROUP_ORDER:
            ttk.Label(container, text=STATUS_GROUP_LABELS[group_key], style="Muted.TLabel").pack(
                anchor="w", pady=(4, 2)
            )
            for opt in groups.get(group_key, []):
                oid = str(opt.get("id", ""))
                lbl = str(opt.get("label", oid))
                btn = tk.Button(
                    container,
                    text=lbl,
                    anchor="w",
                    relief="flat",
                    bg=resolve_option_color(opt.get("color")),
                    fg="#1F2328",
                    padx=8,
                    pady=3,
                    command=lambda o=oid: self.select_option(o),
                )
                btn.pack(fill="x", pady=1)

        _position_popover(self, win, width=220, height=260)


class SelectCell(_PillCell):
    """Chọn 1 nhãn (`{"option_id": "...", "label": "..."}`)."""

    type_name = "select"

    def _choice_options(self) -> list[dict[str, Any]]:
        return list((self.definition.get("config") or {}).get("options") or [])

    def render_value(self) -> None:
        if not hasattr(self, "_pill_box"):
            return
        self._clear_pills()
        v = self.value or {}
        opt_id = v.get("option_id")
        if not opt_id:
            self._add_pill("Chọn nhãn..." if not self.readonly else "—", muted=True)
            return
        opt = next((o for o in self._choice_options() if o.get("id") == opt_id), {})
        label = v.get("label") or opt.get("label") or str(opt_id)
        self._add_pill(str(label), opt.get("color"))

    def select_option(self, option_id: str | None) -> None:
        """Chọn nhãn theo `option_id` (hoặc `None` để xoá chọn) và phát `on_change`."""
        if self.readonly:
            return
        _close_popover(self._popover)
        self._popover = None
        if not option_id:
            self.emit_change({})
            return
        opt = next((o for o in self._choice_options() if o.get("id") == option_id), None)
        if opt is None:
            return
        self.emit_change({"option_id": option_id, "label": opt.get("label", option_id)})

    def start_edit(self) -> None:
        if self.readonly:
            return
        _close_popover(self._popover)
        win = tk.Toplevel(self)
        win.title(self.definition.get("name", "Chọn nhãn"))
        win.transient(self.winfo_toplevel())
        self._popover = win

        container = ttk.Frame(win, padding=8)
        container.pack(fill="both", expand=True)
        for opt in self._choice_options():
            oid = str(opt.get("id", ""))
            tk.Button(
                container,
                text=str(opt.get("label", oid)),
                anchor="w",
                relief="flat",
                bg=resolve_option_color(opt.get("color")),
                fg="#1F2328",
                padx=8,
                pady=3,
                command=lambda o=oid: self.select_option(o),
            ).pack(fill="x", pady=1)
        ttk.Button(container, text="Xoá lựa chọn", command=lambda: self.select_option(None)).pack(
            fill="x", pady=(6, 0)
        )
        _position_popover(self, win, width=210, height=230)


class MultiSelectCell(_PillCell):
    """Chọn nhiều nhãn (`{"option_ids": [...]}`)."""

    type_name = "multi_select"

    def _choice_options(self) -> list[dict[str, Any]]:
        return list((self.definition.get("config") or {}).get("options") or [])

    def render_value(self) -> None:
        if not hasattr(self, "_pill_box"):
            return
        self._clear_pills()
        selected_ids = list((self.value or {}).get("option_ids") or [])
        if not selected_ids:
            self._add_pill("Chọn nhiều nhãn..." if not self.readonly else "—", muted=True)
            return
        by_id = {str(o.get("id")): o for o in self._choice_options()}
        for oid in selected_ids:
            opt = by_id.get(str(oid), {})
            self._add_pill(str(opt.get("label", oid)), opt.get("color"))

    def set_selected_ids(self, option_ids: list[str]) -> None:
        """Ghi danh sách `option_ids` hợp lệ và phát `on_change`."""
        if self.readonly:
            return
        valid_order = [str(o.get("id")) for o in self._choice_options()]
        wanted = set(option_ids)
        ordered = [oid for oid in valid_order if oid in wanted]
        self.emit_change({"option_ids": ordered})

    def start_edit(self) -> None:
        if self.readonly:
            return
        _close_popover(self._popover)
        win = tk.Toplevel(self)
        win.title(self.definition.get("name", "Chọn nhiều nhãn"))
        win.transient(self.winfo_toplevel())
        self._popover = win

        container = ttk.Frame(win, padding=8)
        container.pack(fill="both", expand=True)
        current = set((self.value or {}).get("option_ids") or [])
        vars_by_id: dict[str, tk.BooleanVar] = {}
        for opt in self._choice_options():
            oid = str(opt.get("id", ""))
            var = tk.BooleanVar(value=oid in current)
            vars_by_id[oid] = var
            ttk.Checkbutton(container, text=str(opt.get("label", oid)), variable=var).pack(anchor="w", pady=1)

        def apply_choices() -> None:
            chosen = [oid for oid, var in vars_by_id.items() if var.get()]
            _close_popover(self._popover)
            self._popover = None
            self.set_selected_ids(chosen)

        ttk.Button(container, text="Áp dụng", command=apply_choices).pack(fill="x", pady=(8, 0))
        _position_popover(self, win, width=220, height=250)


class DateCell(PropertyCell):
    """Date Picker: ngày bắt đầu, bật/tắt ngày kết thúc, giờ cụ thể."""

    type_name = "date"

    def __init__(
        self,
        parent: tk.Misc,
        definition: dict[str, Any],
        value: dict[str, Any] | None = None,
        on_change: ChangeHandler | None = None,
        readonly: bool = False,
        compact: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, definition, value, on_change, readonly, compact=compact, **kwargs)
        if not self.readonly:
            self._label.bind("<Button-1>", lambda _e: self.start_edit())

    def render_value(self) -> None:
        text = format_date_display(self.value)
        self._label.configure(text=text or ("Chọn ngày..." if not self.readonly else "—"))

    def set_date_range(
        self,
        start: str | None,
        end: str | None = None,
        include_time: bool = False,
    ) -> None:
        """Cập nhật giá trị Date đúng định dạng `docs/data-contract.md` và gọi `on_change`."""
        if self.readonly:
            return
        if not start:
            self.emit_change({})
            return
        payload: dict[str, Any] = {"start": start, "include_time": bool(include_time)}
        if end:
            payload["end"] = end
        else:
            payload["end"] = None
        self.emit_change(payload)

    def start_edit(self) -> None:
        if self.readonly:
            return
        _close_popover(self._popover)
        win = tk.Toplevel(self)
        win.title(self.definition.get("name", "Chọn ngày"))
        win.transient(self.winfo_toplevel())
        self._popover = win

        cfg = self.definition.get("config") or {}
        allow_end = bool(cfg.get("allow_end_date", cfg.get("enable_end_date", True)))
        v = self.value or {}
        s_date, s_time = _extract_date_and_time(v.get("start"))
        e_date, e_time = _extract_date_and_time(v.get("end"))

        start_date_var = tk.StringVar(value=s_date or datetime.now().strftime("%Y-%m-%d"))
        start_time_var = tk.StringVar(value=s_time)
        end_enabled_var = tk.BooleanVar(value=bool(v.get("end")))
        end_date_var = tk.StringVar(value=e_date or start_date_var.get())
        end_time_var = tk.StringVar(value=e_time)
        include_time_var = tk.BooleanVar(value=bool(v.get("include_time", cfg.get("include_time", False))))
        err_var = tk.StringVar(value="")

        frame = ttk.Frame(win, padding=10)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text="Ngày bắt đầu (YYYY-MM-DD):").pack(anchor="w")
        start_row = ttk.Frame(frame)
        start_row.pack(fill="x", pady=(2, 6))
        ttk.Entry(start_row, textvariable=start_date_var, width=13).pack(side="left")
        start_time_entry = ttk.Entry(start_row, textvariable=start_time_var, width=7)

        end_box = ttk.Frame(frame)
        end_check = ttk.Checkbutton(frame, text="Ngày kết thúc (End date)", variable=end_enabled_var)
        end_date_entry = ttk.Entry(end_box, textvariable=end_date_var, width=13)
        end_time_entry = ttk.Entry(end_box, textvariable=end_time_var, width=7)

        def refresh_visibility() -> None:
            if include_time_var.get():
                start_time_entry.pack(side="left", padx=(6, 0))
                end_time_entry.pack(side="left", padx=(6, 0))
            else:
                start_time_entry.pack_forget()
                end_time_entry.pack_forget()
            if allow_end and end_enabled_var.get():
                end_box.pack(fill="x", pady=(2, 6))
                end_date_entry.pack(side="left")
            else:
                end_box.pack_forget()

        if allow_end:
            end_check.configure(command=refresh_visibility)
            end_check.pack(anchor="w", pady=(2, 2))
        ttk.Checkbutton(frame, text="Bao gồm giờ cụ thể", variable=include_time_var, command=refresh_visibility).pack(
            anchor="w", pady=(2, 6)
        )
        ttk.Label(frame, textvariable=err_var, foreground="#CF222E").pack(anchor="w")

        def apply_date() -> None:
            try:
                inc_t = include_time_var.get()
                start_iso = _normalize_date_input(start_date_var.get(), start_time_var.get(), inc_t)
                if not start_iso:
                    err_var.set("Vui lòng nhập ngày bắt đầu.")
                    return
                end_iso = None
                if allow_end and end_enabled_var.get():
                    end_iso = _normalize_date_input(end_date_var.get(), end_time_var.get(), inc_t)
                    if end_iso and end_iso < start_iso:
                        err_var.set("Ngày kết thúc phải sau ngày bắt đầu.")
                        return
            except ValueError as exc:
                err_var.set(f"Ngày/giờ không hợp lệ: {exc}")
                return
            _close_popover(self._popover)
            self._popover = None
            self.set_date_range(start_iso, end_iso, inc_t)

        def clear_date() -> None:
            _close_popover(self._popover)
            self._popover = None
            self.set_date_range(None)

        btns = ttk.Frame(frame)
        btns.pack(fill="x", pady=(8, 0))
        ttk.Button(btns, text="Áp dụng", command=apply_date).pack(side="left")
        ttk.Button(btns, text="Xoá", command=clear_date).pack(side="right")
        refresh_visibility()
        _position_popover(self, win, width=270, height=250)


class PersonCell(PropertyCell):
    """Chọn thành viên từ danh sách, hỗ trợ lựa chọn nhanh 'Me'."""

    type_name = "person"

    def __init__(
        self,
        parent: tk.Misc,
        definition: dict[str, Any],
        value: dict[str, Any] | None = None,
        on_change: ChangeHandler | None = None,
        readonly: bool = False,
        compact: bool = True,
        users: list[dict[str, Any]] | None = None,
        current_user_id: str | None = None,
        **kwargs: Any,
    ) -> None:
        cfg = definition.get("config") or {}
        self.users: list[dict[str, Any]] = list(users or cfg.get("users") or DEFAULT_MOCK_USERS)
        self.current_user_id = current_user_id or cfg.get("current_user_id") or "u-me"
        super().__init__(parent, definition, value, on_change, readonly, compact=compact, **kwargs)
        if not self.readonly:
            self._label.bind("<Button-1>", lambda _e: self.start_edit())

    def _user_name(self, user_id: str) -> str:
        if user_id == self.current_user_id:
            match = next((u for u in self.users if u["id"] == user_id), None)
            return match["full_name"] if match else "Me"
        match = next((u for u in self.users if u["id"] == user_id), None)
        return str(match["full_name"]) if match else user_id

    def render_value(self) -> None:
        v = self.value or {}
        user_ids = v.get("user_ids") or ([v["user_id"]] if v.get("user_id") else [])
        if not user_ids:
            self._label.configure(text="Chưa gán" if not self.readonly else "—")
            return
        names = [self._user_name(str(uid)) for uid in user_ids]
        self._label.configure(text=", ".join(names))

    def select_user(self, user_id: str | None) -> None:
        """Chọn một người dùng (hoặc `None` để bỏ gán) và phát `on_change`."""
        if self.readonly:
            return
        _close_popover(self._popover)
        self._popover = None
        if not user_id:
            self.emit_change({})
            return
        self.emit_change({"user_id": user_id})

    def start_edit(self) -> None:
        if self.readonly:
            return
        _close_popover(self._popover)
        win = tk.Toplevel(self)
        win.title(self.definition.get("name", "Chọn thành viên"))
        win.transient(self.winfo_toplevel())
        self._popover = win

        container = ttk.Frame(win, padding=8)
        container.pack(fill="both", expand=True)
        ttk.Button(
            container,
            text=f"★ Me ({self._user_name(self.current_user_id)})",
            command=lambda: self.select_user(self.current_user_id),
        ).pack(fill="x", pady=(0, 4))
        for user in self.users:
            uid = str(user["id"])
            if uid == self.current_user_id:
                continue
            ttk.Button(
                container,
                text=str(user.get("full_name", uid)),
                command=lambda u=uid: self.select_user(u),
            ).pack(fill="x", pady=1)
        ttk.Button(container, text="Bỏ chọn", command=lambda: self.select_user(None)).pack(fill="x", pady=(6, 0))
        _position_popover(self, win, width=230, height=240)


class NumberCell(PropertyCell):
    """Số (`{"number": 16}`), hỗ trợ đơn vị (`unit`) và độ chính xác (`precision`)."""

    type_name = "number"

    def __init__(
        self,
        parent: tk.Misc,
        definition: dict[str, Any],
        value: dict[str, Any] | None = None,
        on_change: ChangeHandler | None = None,
        readonly: bool = False,
        compact: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, definition, value, on_change, readonly, compact=compact, **kwargs)
        if not self.readonly:
            self._label.bind("<Button-1>", self._start_number_edit)

    def render_value(self) -> None:
        num = (self.value or {}).get("number")
        if num is None or num == "":
            self._label.configure(text="")
            return
        cfg = self.definition.get("config") or {}
        unit = str(cfg.get("unit") or "")
        if isinstance(num, float) and num.is_integer():
            text = str(int(num))
        else:
            text = str(num)
        self._label.configure(text=f"{text} {unit}".strip())

    def set_number(self, raw_text: str) -> bool:
        """Parse số và phát `on_change`; trả `False` nếu chuỗi không hợp lệ."""
        if self.readonly:
            return False
        cleaned = raw_text.strip()
        if not cleaned:
            self.emit_change({})
            return True
        try:
            parsed: int | float = int(cleaned) if re.fullmatch(r"[+-]?\d+", cleaned) else float(cleaned)
        except ValueError:
            return False
        self.emit_change({"number": parsed})
        return True

    def _start_number_edit(self, _event: object = None) -> None:
        if self.readonly or self._editing:
            return
        self._editing = True
        self._label.pack_forget()
        num = (self.value or {}).get("number")
        var = tk.StringVar(value="" if num is None else str(num))
        entry = ttk.Entry(self, textvariable=var, width=12)
        entry.pack(fill="x", expand=True)
        entry.focus_set()
        entry.selection_range(0, "end")
        self._entry = entry

        def commit(_evt: object = None) -> None:
            if not self._editing:
                return
            self._editing = False
            ok = self.set_number(var.get())
            with contextlib.suppress(tk.TclError):
                entry.destroy()
            self._entry = None
            self._label.pack(fill="x", expand=True, anchor="w")
            if not ok:
                self.render_value()

        entry.bind("<Return>", commit)
        entry.bind("<FocusOut>", commit)

    def start_edit(self) -> None:
        self._start_number_edit()


class CheckboxCell(PropertyCell):
    """Hộp kiểm (`{"checked": bool}`)."""

    type_name = "checkbox"

    def __init__(
        self,
        parent: tk.Misc,
        definition: dict[str, Any],
        value: dict[str, Any] | None = None,
        on_change: ChangeHandler | None = None,
        readonly: bool = False,
        compact: bool = True,
        **kwargs: Any,
    ) -> None:
        self._var = tk.BooleanVar(value=bool((value or {}).get("checked", False)))
        super().__init__(parent, definition, value, on_change, readonly, compact=compact, **kwargs)
        self._label.pack_forget()
        state = "disabled" if self.readonly else "normal"
        self._check = ttk.Checkbutton(self, variable=self._var, command=self._on_toggle, state=state)
        self._check.pack(anchor="w")
        self.render_value()

    def render_value(self) -> None:
        if hasattr(self, "_var"):
            self._var.set(bool((self.value or {}).get("checked", False)))

    def _on_toggle(self) -> None:
        if self.readonly:
            self.render_value()
            return
        self.emit_change({"checked": bool(self._var.get())})

    def toggle(self) -> None:
        """Đảo trạng thái checkbox và phát `on_change` (nếu không `readonly`)."""
        if self.readonly:
            return
        self._var.set(not self._var.get())
        self._on_toggle()


class IdCell(PropertyCell):
    """Chỉ đọc, mã tự tăng như `TASK-7`."""

    type_name = "id"

    def __init__(
        self,
        parent: tk.Misc,
        definition: dict[str, Any],
        value: dict[str, Any] | None = None,
        on_change: ChangeHandler | None = None,
        readonly: bool = True,
        compact: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, definition, value, on_change, readonly=True, compact=compact, **kwargs)

    def render_value(self) -> None:
        v = self.value or {}
        code = v.get("text") or v.get("task_code") or ""
        self._label.configure(text=str(code), style="Muted.TLabel", font=("Consolas", 9))

    def start_edit(self) -> None:
        return None


class RollupCell(PropertyCell):
    """Hiển thị số, ngày hoặc thanh tiến độ Bar/Ring (`display`: `number` | `bar` | `ring`)."""

    type_name = "rollup"

    def __init__(
        self,
        parent: tk.Misc,
        definition: dict[str, Any],
        value: dict[str, Any] | None = None,
        on_change: ChangeHandler | None = None,
        readonly: bool = True,
        compact: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, definition, value, on_change, readonly=True, compact=compact, **kwargs)
        self._canvas: tk.Canvas | None = None
        self.render_value()

    def render_value(self) -> None:
        if hasattr(self, "_canvas") and self._canvas is not None:
            self._canvas.destroy()
            self._canvas = None

        cfg = self.definition.get("config") or {}
        display = str(cfg.get("display") or cfg.get("display_format") or "number").lower()
        v = self.value or {}
        num = v.get("number")

        if display in ("bar", "ring") and isinstance(num, (int, float)):
            pct = max(0.0, min(100.0, float(num)))
            self._label.pack_forget()
            if display == "bar":
                canvas = tk.Canvas(self, width=110, height=18, highlightthickness=0, bg="#FFFFFF")
                canvas.pack(anchor="w")
                canvas.create_rectangle(2, 5, 74, 13, fill="#E3E2E0", outline="")
                fill_w = 2 + (72 * pct / 100.0)
                if pct > 0:
                    canvas.create_rectangle(2, 5, fill_w, 13, fill="#1F883D" if pct >= 100 else "#0969DA", outline="")
                canvas.create_text(80, 9, text=f"{int(round(pct))}%", anchor="w", font=("Segoe UI", 8))
            else:
                canvas = tk.Canvas(self, width=72, height=26, highlightthickness=0, bg="#FFFFFF")
                canvas.pack(anchor="w")
                canvas.create_oval(3, 3, 23, 23, outline="#E3E2E0", width=3)
                if pct >= 99.9:
                    canvas.create_oval(3, 3, 23, 23, outline="#1F883D", width=3)
                elif pct > 0:
                    canvas.create_arc(
                        3, 3, 23, 23, start=90, extent=-(360.0 * pct / 100.0), style="arc", outline="#0969DA", width=3
                    )
                canvas.create_text(30, 13, text=f"{int(round(pct))}%", anchor="w", font=("Segoe UI", 8))
            self._canvas = canvas
            return

        self._label.pack(fill="x", expand=True, anchor="w")
        if num is not None:
            text = f"{int(num)}%" if str(cfg.get("function", "")).startswith("percent") else str(num)
        elif v.get("date"):
            text = str(v["date"])
        else:
            text = str(v.get("text") or "0")
        self._label.configure(text=text)

    def start_edit(self) -> None:
        return None


class _ReadonlyMetaCell(PropertyCell):
    """Các kiểu tự động chỉ đọc như `created_time`, `last_edited_time`."""

    def __init__(
        self,
        parent: tk.Misc,
        definition: dict[str, Any],
        value: dict[str, Any] | None = None,
        on_change: ChangeHandler | None = None,
        readonly: bool = True,
        compact: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, definition, value, on_change, readonly=True, compact=compact, **kwargs)


class CreatedTimeCell(_ReadonlyMetaCell):
    type_name = "created_time"


class LastEditedTimeCell(_ReadonlyMetaCell):
    type_name = "last_edited_time"


class RelationCell(PropertyCell):
    """Hiển thị liên kết Relation dạng nhãn tóm tắt."""

    type_name = "relation"

    def render_value(self) -> None:
        v = self.value or {}
        items = v.get("pages") or v.get("titles") or []
        if isinstance(items, list) and items:
            text = ", ".join(str(i.get("title", i) if isinstance(i, dict) else i) for i in items)
        else:
            text = str(v.get("text") or v.get("label") or "")
        self._label.configure(text=text or "—")


CELL_TYPES: dict[str, type[PropertyCell]] = {
    cls.type_name: cls
    for cls in (
        TitleCell,
        StatusCell,
        SelectCell,
        MultiSelectCell,
        DateCell,
        PersonCell,
        NumberCell,
        CheckboxCell,
        IdCell,
        RollupCell,
        CreatedTimeCell,
        LastEditedTimeCell,
        RelationCell,
    )
}


def create_cell(
    parent: tk.Misc,
    definition: dict[str, Any],
    value: dict[str, Any] | None = None,
    on_change: ChangeHandler | None = None,
    readonly: bool = False,
    **kwargs: Any,
) -> PropertyCell:
    """Factory theo `definition["type"]`; kiểu chưa có component riêng dùng `PropertyCell` mặc định."""
    cls = CELL_TYPES.get(definition.get("type", "text"), PropertyCell)
    return cls(parent, definition, value, on_change, readonly, **kwargs)


def _run_demo() -> None:
    """Trang demo nhỏ kiểm tra tất cả kiểu thuộc tính (CMP-01)."""
    root = tk.Tk()
    root.title("CMP-01 Demo: Property Cells")
    root.geometry("560x520")
    frame = ttk.Frame(root, padding=16)
    frame.pack(fill="both", expand=True)

    log_var = tk.StringVar(value="Thay đổi giá trị ô để xem payload on_change...")
    samples: list[tuple[dict[str, Any], dict[str, Any]]] = [
        ({"id": "p-id", "name": "Mã", "type": "id", "config": {"prefix": "TASK"}}, {"text": "TASK-7"}),
        ({"id": "p-title", "name": "Tiêu đề", "type": "title", "config": {}}, {"text": "Hoàn thiện CMP-01"}),
        (
            {
                "id": "p-status",
                "name": "Trạng thái",
                "type": "status",
                "config": {
                    "groups": {
                        "todo": [{"id": "st_todo", "label": "Chưa làm", "color": "default"}],
                        "in_progress": [{"id": "st_doing", "label": "Đang làm", "color": "blue"}],
                        "complete": [{"id": "st_done", "label": "Hoàn thành", "color": "green"}],
                    }
                },
            },
            {"option_id": "st_doing", "label": "Đang làm", "group": "in_progress"},
        ),
        (
            {
                "id": "p-pri",
                "name": "Ưu tiên",
                "type": "select",
                "config": {
                    "options": [
                        {"id": "pri_high", "label": "High", "color": "orange"},
                        {"id": "pri_low", "label": "Low", "color": "gray"},
                    ]
                },
            },
            {"option_id": "pri_high", "label": "High"},
        ),
        (
            {
                "id": "p-tags",
                "name": "Thẻ",
                "type": "multi_select",
                "config": {
                    "options": [
                        {"id": "t_ui", "label": "UI/UX", "color": "pink"},
                        {"id": "t_py", "label": "Python", "color": "blue"},
                    ]
                },
            },
            {"option_ids": ["t_ui"]},
        ),
        (
            {"id": "p-due", "name": "Hạn", "type": "date", "config": {"allow_end_date": True, "include_time": False}},
            {"start": "2026-12-10", "end": "2026-12-12", "include_time": False},
        ),
        ({"id": "p-person", "name": "Người làm", "type": "person", "config": {}}, {"user_id": "u-me"}),
        ({"id": "p-hours", "name": "Số giờ", "type": "number", "config": {"unit": "h"}}, {"number": 8}),
        ({"id": "p-done", "name": "QA Verified", "type": "checkbox", "config": {}}, {"checked": True}),
        (
            {"id": "p-bar", "name": "Tiến độ (Bar)", "type": "rollup", "config": {"display": "bar"}},
            {"number": 65},
        ),
        (
            {"id": "p-ring", "name": "Tiến độ (Ring)", "type": "rollup", "config": {"display": "ring"}},
            {"number": 80},
        ),
    ]

    for row_idx, (defn, val) in enumerate(samples):
        ttk.Label(frame, text=defn["name"], width=16).grid(row=row_idx, column=0, sticky="w", pady=4)
        cell = create_cell(
            frame,
            defn,
            val,
            on_change=lambda new_v, name=defn["name"]: log_var.set(f"[{name}] -> {new_v}"),
        )
        cell.grid(row=row_idx, column=1, sticky="ew", padx=(8, 0), pady=4)
    frame.columnconfigure(1, weight=1)
    ttk.Label(frame, textvariable=log_var, wraplength=500).grid(
        row=len(samples), column=0, columnspan=2, sticky="w", pady=(14, 0)
    )
    root.mainloop()


if __name__ == "__main__":
    _run_demo()
