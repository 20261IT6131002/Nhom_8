"""Chủ sở hữu: TV-02 — nhiệm vụ AUTH-03. Màn hình đăng ký.

Mỗi ô được kiểm tra ngay khi rời ô (dùng đúng các hàm `utils.validators` mà `AuthService` cũng dùng, nên thông báo
giống nhau) và lỗi hiện **cạnh từng ô**. Lỗi từ service mang `ValidationError.field` được gắn về đúng ô đó.
Gọi service ở luồng nền như `LoginView` (xem docstring của file đó).
"""

from __future__ import annotations

from collections.abc import Callable
from tkinter import ttk

from ...exceptions import DatabaseError, DuplicateError, ValidationError
from ...utils import validators
from ..async_task import run_in_background
from ..auth_widgets import FormField, MessageLabel, ensure_styles, friendly_message
from .base import BaseView


class RegisterView(BaseView):
    def __init__(self, parent, ctx, nav) -> None:
        super().__init__(parent, ctx, nav)
        ensure_styles(self)
        self._busy = False

        box = ttk.Frame(self, padding=32)
        box.grid(row=0, column=0)
        ttk.Label(box, text="Tạo tài khoản", font=("Segoe UI", 18, "bold")).pack(pady=(0, 12))
        self.message = MessageLabel(box)
        self.message.pack(fill="x", pady=(0, 8))

        self.fields: dict[str, FormField] = {
            "username": FormField(box, "Tên đăng nhập (3–50 ký tự: chữ, số, _ .)"),
            "email": FormField(box, "Email"),
            "display_name": FormField(box, "Họ tên hiển thị (không bắt buộc)"),
            "password": FormField(box, "Mật khẩu (≥ 8 ký tự, gồm chữ và số)", secret=True),
            "confirm": FormField(box, "Nhập lại mật khẩu", secret=True),
        }
        # Mỗi bộ kiểm tra: ô → hàm nhận giá trị và ném ValidationError nếu sai.
        self._checks: dict[str, Callable[[str], object]] = {
            "username": validators.validate_username,
            "email": validators.validate_email,
            "display_name": validators.validate_display_name,
            "password": validators.validate_password,
            "confirm": self._check_confirm,
        }
        for name, field in self.fields.items():
            field.pack(fill="x", pady=(2, 0))
            field.bind_blur(lambda n=name: self._validate_field(n, on_blur=True))
            field.bind_return(self._submit)

        self.submit_button = ttk.Button(box, text="Đăng ký", command=self._submit)
        self.submit_button.pack(fill="x", pady=(12, 4))
        self.back_button = ttk.Button(box, text="← Về đăng nhập", command=lambda: self.nav.show("login"))
        self.back_button.pack(pady=(4, 0))

    def on_show(self, **kwargs) -> None:
        for field in self.fields.values():
            field.clear()
        self.message.clear()
        self._set_busy(False)
        self.fields["username"].entry.focus_set()

    # ------------------------------------------------------------------ kiểm tra
    def _check_confirm(self, value: str) -> str:
        if value != self.fields["password"].value:
            raise ValidationError("Mật khẩu nhập lại không khớp.", field="confirm")
        return value

    def _validate_field(self, name: str, on_blur: bool = False) -> bool:
        field = self.fields[name]
        value = field.value
        if on_blur and not value:
            return True  # chưa gõ gì: để lúc bấm "Đăng ký" mới báo thiếu
        try:
            self._checks[name](value)
        except ValidationError as exc:
            field.set_error(str(exc))
            return False
        field.clear_error()
        return True

    def _validate_all(self) -> bool:
        first_invalid: str | None = None
        for name in self.fields:
            if not self._validate_field(name) and first_invalid is None:
                first_invalid = name
        if first_invalid:
            self.fields[first_invalid].entry.focus_set()
        return first_invalid is None

    # ------------------------------------------------------------------ gửi form
    def _submit(self) -> None:
        if self._busy:
            return
        self.message.clear()
        if not self._validate_all():
            return
        username = self.fields["username"].value.strip()
        email = self.fields["email"].value
        password = self.fields["password"].value
        display_name = self.fields["display_name"].value
        self._set_busy(True)
        run_in_background(
            self,
            lambda: self.ctx.services.auth.register(username, email, password, display_name or None),
            lambda _user: self._on_success(username),
            self._on_error,
        )

    def _on_success(self, username: str) -> None:
        self._set_busy(False)
        self.nav.show("login", username=username, notice="Đăng ký thành công. Hãy đăng nhập.")

    def _on_error(self, exc: Exception) -> None:
        self._set_busy(False)
        target: str | None = None
        if isinstance(exc, ValidationError) and exc.field in self.fields:
            target = exc.field
        elif isinstance(exc, DuplicateError):
            target = "username" if "Tên đăng nhập" in str(exc) else "email" if "Email" in str(exc) else None
        if target:
            self.fields[target].set_error(str(exc))
            self.fields[target].entry.focus_set()
        elif isinstance(exc, DatabaseError):
            self.message.show_error(f"Không kết nối được cơ sở dữ liệu. {exc}".strip())
        else:
            self.message.show_error(friendly_message(exc))

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        state = "disabled" if busy else "normal"
        self.submit_button.configure(state=state)
        self.back_button.configure(state=state)
        self.configure(cursor="watch" if busy else "")
