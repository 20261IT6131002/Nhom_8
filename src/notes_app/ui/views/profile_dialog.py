"""Chủ sở hữu: TV-02 — nhiệm vụ AUTH-04. Hộp thoại hồ sơ cá nhân (modal): sửa tên/email, xem thống kê, đổi mật khẩu.

Mở từ menu **Tài khoản → Hồ sơ** (APP-01) bằng `open_profile_dialog(parent, ctx)`.
Sau khi lưu hồ sơ, hộp thoại publish `Events.USER_UPDATED` (user=...) + `STATUS_MESSAGE` để thanh trạng thái/tiêu đề
đổi tên hiển thị ngay.
"""

from __future__ import annotations

import logging
import tkinter as tk
from tkinter import ttk

from ...exceptions import AccountLockedError, AuthenticationError, DatabaseError, DuplicateError, ValidationError
from ...models import NoteQuery
from ...utils import validators
from ..async_task import run_in_background
from ..auth_widgets import FormField, MessageLabel, ensure_styles, friendly_message
from ..context import UIContext
from ..events import Events

logger = logging.getLogger(__name__)

NOT_AVAILABLE = "—"


def _fmt(moment) -> str:
    return moment.strftime("%H:%M %d/%m/%Y") if moment else NOT_AVAILABLE


class ProfileDialog(tk.Toplevel):
    def __init__(self, parent, ctx: UIContext) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.user = ctx.services.session.require_user()
        self.title("Hồ sơ cá nhân")
        self.resizable(False, False)
        self.transient(parent)
        ensure_styles(self)

        body = ttk.Frame(self, padding=16)
        body.pack(fill="both", expand=True)
        tabs = ttk.Notebook(body)
        tabs.pack(fill="both", expand=True)
        self._build_profile_tab(tabs)
        self._build_password_tab(tabs)

        self.bind("<Escape>", lambda _e: self.destroy())
        self._load_stats()
        self.after(10, self._grab)

    def _grab(self) -> None:
        try:
            self.grab_set()
            self.focus_set()
        except tk.TclError:  # cửa sổ chưa hiển thị/đã đóng
            logger.debug("Không đặt được grab cho hộp thoại hồ sơ")

    # ------------------------------------------------------------------ tab hồ sơ
    def _build_profile_tab(self, tabs: ttk.Notebook) -> None:
        tab = ttk.Frame(tabs, padding=12)
        tabs.add(tab, text="Hồ sơ")
        self.profile_message = MessageLabel(tab)
        self.profile_message.pack(fill="x", pady=(0, 6))

        ttk.Label(tab, text="Tên đăng nhập").pack(anchor="w")
        ttk.Label(tab, text=self.user.username, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 6))
        self.display_name = FormField(tab, "Họ tên hiển thị")
        self.display_name.var.set(self.user.display_name or "")
        self.display_name.pack(fill="x")
        self.email = FormField(tab, "Email")
        self.email.var.set(self.user.email)
        self.email.pack(fill="x", pady=(4, 0))
        for field in (self.display_name, self.email):
            field.bind_return(self._save_profile)

        stats = ttk.LabelFrame(tab, text="Tài khoản", padding=8)
        stats.pack(fill="x", pady=(10, 0))
        self._stat_vars: dict[str, tk.StringVar] = {}
        rows = (
            ("created", "Ngày tạo", _fmt(self.user.created_at)),
            ("last_login", "Đăng nhập gần nhất", _fmt(self.user.last_login_at)),
            ("notes", "Số ghi chú", NOT_AVAILABLE),
            ("notebooks", "Số sổ tay", NOT_AVAILABLE),
            ("tags", "Số thẻ", NOT_AVAILABLE),
        )
        for row, (key, label, initial) in enumerate(rows):
            var = tk.StringVar(value=initial)
            self._stat_vars[key] = var
            ttk.Label(stats, text=label + ":").grid(row=row, column=0, sticky="w", padx=(0, 12))
            ttk.Label(stats, textvariable=var).grid(row=row, column=1, sticky="w")

        buttons = ttk.Frame(tab)
        buttons.pack(fill="x", pady=(12, 0))
        self.close_button = ttk.Button(buttons, text="Đóng", command=self.destroy)
        self.close_button.pack(side="right")
        self.save_button = ttk.Button(buttons, text="Lưu", command=self._save_profile)
        self.save_button.pack(side="right", padx=(0, 6))

    def _load_stats(self) -> None:
        """Đếm ở luồng nền; service nào chưa sẵn sàng/lỗi thì giữ dấu "—" chứ không làm hỏng hộp thoại."""
        services = self.ctx.services

        def count(fn) -> str:
            try:
                return str(fn())
            except Exception:  # noqa: BLE001 - thống kê chỉ là phụ, mọi lỗi (kể cả NotImplementedError) đều bỏ qua
                logger.debug("Không lấy được thống kê", exc_info=True)
                return NOT_AVAILABLE

        def work() -> dict[str, str]:
            return {
                "notes": count(lambda: services.notes.list_notes(NoteQuery(page_size=1)).total),
                "notebooks": count(lambda: len(services.notebooks.list_notebooks())),
                "tags": count(lambda: len(services.tags.list_tags())),
            }

        def show(values: dict[str, str]) -> None:
            for key, text in values.items():
                self._stat_vars[key].set(text)

        run_in_background(self, work, show, lambda _exc: None)

    def _save_profile(self) -> None:
        self.profile_message.clear()
        self.display_name.clear_error()
        self.email.clear_error()
        try:
            name = validators.validate_display_name(self.display_name.value)
            email = validators.validate_email(self.email.value)
        except ValidationError as exc:
            (self.display_name if exc.field == "display_name" else self.email).set_error(str(exc))
            return
        self._set_profile_busy(True)
        run_in_background(
            self,
            lambda: self.ctx.services.auth.update_profile(name, email),
            self._on_profile_saved,
            self._on_profile_error,
        )

    def _on_profile_saved(self, user) -> None:
        self._set_profile_busy(False)
        self.user = user
        self.display_name.var.set(user.display_name or "")
        self.email.var.set(user.email)
        self.profile_message.show_success("Đã lưu hồ sơ.")
        self.ctx.bus.publish(Events.USER_UPDATED, user=user)
        self.ctx.bus.publish(Events.STATUS_MESSAGE, text=f"Đã cập nhật hồ sơ của {user.shown_name}")

    def _on_profile_error(self, exc: Exception) -> None:
        self._set_profile_busy(False)
        if isinstance(exc, ValidationError) and exc.field == "display_name":
            self.display_name.set_error(str(exc))
        elif isinstance(exc, (ValidationError, DuplicateError)):
            self.email.set_error(str(exc))
        elif isinstance(exc, DatabaseError):
            self.profile_message.show_error(f"Không kết nối được cơ sở dữ liệu. {exc}".strip())
        else:
            self.profile_message.show_error(friendly_message(exc))

    def _set_profile_busy(self, busy: bool) -> None:
        self.save_button.configure(state="disabled" if busy else "normal")
        self.configure(cursor="watch" if busy else "")

    # ------------------------------------------------------------------ tab đổi mật khẩu
    def _build_password_tab(self, tabs: ttk.Notebook) -> None:
        tab = ttk.Frame(tabs, padding=12)
        tabs.add(tab, text="Đổi mật khẩu")
        self.password_message = MessageLabel(tab)
        self.password_message.pack(fill="x", pady=(0, 6))
        self.old_password = FormField(tab, "Mật khẩu hiện tại", secret=True)
        self.new_password = FormField(tab, "Mật khẩu mới (≥ 8 ký tự, gồm chữ và số)", secret=True)
        self.confirm_password = FormField(tab, "Nhập lại mật khẩu mới", secret=True)
        for field in (self.old_password, self.new_password, self.confirm_password):
            field.pack(fill="x", pady=(2, 0))
            field.bind_return(self._change_password)
        buttons = ttk.Frame(tab)
        buttons.pack(fill="x", pady=(12, 0))
        ttk.Button(buttons, text="Huỷ", command=self.destroy).pack(side="right")
        self.change_button = ttk.Button(buttons, text="Đổi mật khẩu", command=self._change_password)
        self.change_button.pack(side="right", padx=(0, 6))

    def _change_password(self) -> None:
        fields = (self.old_password, self.new_password, self.confirm_password)
        self.password_message.clear()
        for field in fields:
            field.clear_error()
        old, new, confirm = (field.value for field in fields)
        if not old:
            self.old_password.set_error("Vui lòng nhập mật khẩu hiện tại.")
            return
        try:
            validators.validate_password(new)
        except ValidationError as exc:
            self.new_password.set_error(str(exc))
            return
        if new == old:
            self.new_password.set_error("Mật khẩu mới phải khác mật khẩu hiện tại.")
            return
        if new != confirm:
            self.confirm_password.set_error("Mật khẩu nhập lại không khớp.")
            return
        self._set_password_busy(True)
        run_in_background(
            self,
            lambda: self.ctx.services.auth.change_password(old, new),
            lambda _result: self._on_password_changed(),
            self._on_password_error,
        )

    def _on_password_changed(self) -> None:
        self._set_password_busy(False)
        for field in (self.old_password, self.new_password, self.confirm_password):
            field.clear()
        self.password_message.show_success("Đã đổi mật khẩu. Lần đăng nhập sau hãy dùng mật khẩu mới.")
        self.ctx.bus.publish(Events.STATUS_MESSAGE, text="Đã đổi mật khẩu")

    def _on_password_error(self, exc: Exception) -> None:
        self._set_password_busy(False)
        self.old_password.var.set("")
        if isinstance(exc, AccountLockedError):
            self.password_message.show_error(str(exc))
        elif isinstance(exc, AuthenticationError):
            self.old_password.set_error(str(exc))
            self.old_password.entry.focus_set()
        elif isinstance(exc, ValidationError):
            self.new_password.set_error(str(exc))
        elif isinstance(exc, DatabaseError):
            self.password_message.show_error(f"Không kết nối được cơ sở dữ liệu. {exc}".strip())
        else:
            self.password_message.show_error(friendly_message(exc))

    def _set_password_busy(self, busy: bool) -> None:
        self.change_button.configure(state="disabled" if busy else "normal")
        self.configure(cursor="watch" if busy else "")


def open_profile_dialog(parent, ctx: UIContext) -> ProfileDialog:
    """Mở hộp thoại hồ sơ (modal). Gọi từ menu **Tài khoản → Hồ sơ**."""
    return ProfileDialog(parent, ctx)
