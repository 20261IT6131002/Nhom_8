"""Thành phần giao diện dùng chung cho đăng nhập/đăng ký/hồ sơ — chủ sở hữu: TV-02 (AUTH-03)."""

from __future__ import annotations

import logging
import tkinter as tk
from tkinter import ttk

from ..exceptions import NotesAppError

logger = logging.getLogger(__name__)

ERROR_COLOR = "#E5534B"  # đủ tương phản trên nền sáng (#FFFFFF) lẫn tối (#0D1117)
SUCCESS_COLOR = "#2DA44E"
UNEXPECTED_ERROR = "Đã xảy ra lỗi không mong muốn. Vui lòng thử lại."


def ensure_styles(widget: tk.Misc) -> None:
    style = ttk.Style(widget)
    style.configure("Error.TLabel", foreground=ERROR_COLOR)
    style.configure("Success.TLabel", foreground=SUCCESS_COLOR)
    style.configure("Hint.TLabel", font=("Segoe UI", 9))


def friendly_message(exc: Exception) -> str:
    """Thông báo cho người dùng: lỗi nghiệp vụ hiện nguyên văn, lỗi lạ được ghi log và che đi (không traceback)."""
    if isinstance(exc, NotesAppError):
        return str(exc)
    logger.error("Lỗi không lường trước ở giao diện xác thực", exc_info=exc)
    return UNEXPECTED_ERROR


class FormField(ttk.Frame):
    """Nhãn + ô nhập + dòng báo lỗi ngay bên dưới (và nút Hiện/Ẩn nếu là mật khẩu)."""

    def __init__(self, parent, label: str, *, secret: bool = False, width: int = 34) -> None:
        super().__init__(parent)
        self.var = tk.StringVar()
        self.error = tk.StringVar()
        self._secret = secret
        self.columnconfigure(0, weight=1)

        ttk.Label(self, text=label).grid(row=0, column=0, columnspan=2, sticky="w")
        self.entry = ttk.Entry(self, textvariable=self.var, width=width, show="•" if secret else "")
        self.entry.grid(row=1, column=0, sticky="ew")
        if secret:
            self._toggle = ttk.Button(self, text="Hiện", width=5, command=self._toggle_secret)
            self._toggle.grid(row=1, column=1, padx=(4, 0))
        self._error_label = ttk.Label(self, textvariable=self.error, style="Error.TLabel", wraplength=320)
        self._error_label.grid(row=2, column=0, columnspan=2, sticky="w")

    def _toggle_secret(self) -> None:
        showing = self.entry.cget("show") == ""
        self.entry.configure(show="•" if showing else "")
        self._toggle.configure(text="Hiện" if showing else "Ẩn")

    @property
    def value(self) -> str:
        return self.var.get()

    def set_error(self, message: str) -> None:
        self.error.set(message)

    def clear_error(self) -> None:
        self.error.set("")

    def clear(self) -> None:
        self.var.set("")
        self.clear_error()
        if self._secret:  # luôn quay về trạng thái ẩn ký tự
            self.entry.configure(show="•")
            self._toggle.configure(text="Hiện")

    def bind_return(self, callback) -> None:
        self.entry.bind("<Return>", lambda _event: callback())

    def bind_blur(self, callback) -> None:
        self.entry.bind("<FocusOut>", lambda _event: callback())


class MessageLabel(ttk.Label):
    """Dòng thông báo chung của form (lỗi hoặc thành công)."""

    def __init__(self, parent) -> None:
        self._text = tk.StringVar()
        super().__init__(parent, textvariable=self._text, wraplength=360, justify="left")

    def show_error(self, message: str) -> None:
        self.configure(style="Error.TLabel")
        self._text.set(message)

    def show_success(self, message: str) -> None:
        self.configure(style="Success.TLabel")
        self._text.set(message)

    def clear(self) -> None:
        self._text.set("")
