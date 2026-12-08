"""Chủ sở hữu: TV-02 — nhiệm vụ AUTH-03. Màn hình đăng nhập.

Cách chọn xử lý chậm (theo yêu cầu AUTH-03): lời gọi `AuthService.login` chạy ở **luồng nền**
(`ui.async_task.run_in_background`), kết quả quay về luồng UI qua `after()`; trong lúc chờ nút bị vô hiệu hoá
và con trỏ đổi sang đồng hồ cát nên giao diện không đơ khi MySQL chậm.
"""

from __future__ import annotations

import logging
from tkinter import ttk

from ...exceptions import AccountLockedError, AuthenticationError, DatabaseError, NotesAppError
from ..async_task import run_in_background
from ..auth_widgets import FormField, MessageLabel, ensure_styles, friendly_message
from ..events import Events
from .base import BaseView

logger = logging.getLogger(__name__)


class LoginView(BaseView):
    def __init__(self, parent, ctx, nav) -> None:
        super().__init__(parent, ctx, nav)
        ensure_styles(self)
        self._busy = False

        box = ttk.Frame(self, padding=32)
        box.grid(row=0, column=0)
        ttk.Label(box, text="Ghi chú Cá nhân", font=("Segoe UI", 20, "bold")).pack(pady=(0, 4))
        ttk.Label(box, text="Đăng nhập để tiếp tục", style="Hint.TLabel").pack(pady=(0, 16))

        self.message = MessageLabel(box)
        self.message.pack(fill="x", pady=(0, 8))

        self.identifier = FormField(box, "Tên đăng nhập hoặc email")
        self.identifier.pack(fill="x")
        self.password = FormField(box, "Mật khẩu", secret=True)
        self.password.pack(fill="x", pady=(4, 0))
        for field in (self.identifier, self.password):
            field.bind_return(self._submit)

        self.login_button = ttk.Button(box, text="Đăng nhập", command=self._submit)
        self.login_button.pack(fill="x", pady=(12, 4))
        self.retry_button = ttk.Button(box, text="Thử lại kết nối", command=self._retry_connection)
        # (nút "Thử lại" chỉ hiện khi lỗi kết nối DB)

        links = ttk.Frame(box)
        links.pack(fill="x", pady=(8, 0))
        ttk.Label(links, text="Chưa có tài khoản?").pack(side="left")
        self.register_button = ttk.Button(
            links, text="Đăng ký", style="Toolbutton", command=lambda: self.nav.show("register")
        )
        self.register_button.pack(side="left", padx=4)

    # ------------------------------------------------------------------ vòng đời
    def on_show(self, username: str | None = None, notice: str | None = None, **kwargs) -> None:
        """`username`/`notice` do màn hình đăng ký truyền sang sau khi tạo tài khoản."""
        self.password.clear()
        self.identifier.clear_error()
        self.password.clear_error()
        self.message.clear()
        self._hide_retry()
        if username:
            self.identifier.var.set(username)
        if notice:
            self.message.show_success(notice)
        self._set_busy(False)
        (self.password if self.identifier.value else self.identifier).entry.focus_set()

    # ------------------------------------------------------------------ gửi form
    def _submit(self) -> None:
        if self._busy:
            return
        identifier = self.identifier.value.strip()
        password = self.password.value
        self.message.clear()
        self.identifier.set_error("" if identifier else "Vui lòng nhập tên đăng nhập hoặc email.")
        self.password.set_error("" if password else "Vui lòng nhập mật khẩu.")
        if not identifier:
            self.identifier.entry.focus_set()
            return
        if not password:
            self.password.entry.focus_set()
            return

        self._hide_retry()
        self._set_busy(True)
        services = self.ctx.services

        def work():
            user = services.auth.login(identifier, password)
            # Dọn thùng rác quá hạn của riêng người này. Chưa có (NOTE-02) hoặc lỗi thì bỏ qua, không chặn đăng nhập.
            try:
                services.notes.purge_expired_trash()
            except NotImplementedError:
                pass
            except NotesAppError:
                logger.warning("Không dọn được thùng rác lúc đăng nhập", exc_info=True)
            return user

        run_in_background(self, work, self._on_success, self._on_error)

    def _on_success(self, user) -> None:
        self.password.clear()
        self._set_busy(False)
        self.ctx.bus.publish(Events.USER_LOGGED_IN, user=user)
        self.nav.show("main")

    def _on_error(self, exc: Exception) -> None:
        self._set_busy(False)
        self.password.var.set("")
        if isinstance(exc, AccountLockedError):
            self.message.show_error(str(exc))
        elif isinstance(exc, AuthenticationError):
            self.message.show_error(str(exc))
            self.password.entry.focus_set()
        elif isinstance(exc, DatabaseError):
            self.message.show_error(f"Không kết nối được cơ sở dữ liệu. {exc}".strip())
            self.retry_button.pack(fill="x", pady=(0, 4), after=self.login_button)
        else:
            self.message.show_error(friendly_message(exc))

    # ------------------------------------------------------------------ lỗi kết nối
    def _retry_connection(self) -> None:
        """Kiểm tra lại kết nối bằng `db.ping()` (ở luồng nền); thông được thì bảo người dùng đăng nhập lại."""
        if self._busy:
            return
        self._set_busy(True)
        self.message.clear()

        def done(connected) -> None:
            self._set_busy(False)
            if connected:
                self._hide_retry()
                self.message.show_success("Đã kết nối lại cơ sở dữ liệu. Bạn có thể đăng nhập.")
            else:
                self.message.show_error("Vẫn chưa kết nối được cơ sở dữ liệu. Hãy kiểm tra MySQL rồi thử lại.")

        run_in_background(self, self.ctx.services.db.ping, done, self._on_error)

    def _hide_retry(self) -> None:
        self.retry_button.pack_forget()

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        state = "disabled" if busy else "normal"
        for button in (self.login_button, self.retry_button, self.register_button):
            button.configure(state=state)
        self.configure(cursor="watch" if busy else "")
