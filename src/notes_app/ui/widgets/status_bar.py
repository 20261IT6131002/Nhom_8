"""Chủ sở hữu: TV-05 — nhiệm vụ APP-01. Thanh trạng thái: thông báo, người dùng, trạng thái kết nối DB.

Lắng nghe: STATUS_MESSAGE (text).
"""

from __future__ import annotations

from tkinter import StringVar, ttk

from ..events import Events


class StatusBar(ttk.Frame):
    def __init__(self, parent, ctx) -> None:
        super().__init__(parent, padding=(8, 2))
        self._text = StringVar(value="Sẵn sàng")
        ttk.Label(self, textvariable=self._text).pack(side="left")
        ctx.bus.subscribe(Events.STATUS_MESSAGE, self._on_message)

    def _on_message(self, text: str) -> None:
        self._text.set(text)
