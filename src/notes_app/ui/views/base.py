from __future__ import annotations

from tkinter import ttk

from ..context import UIContext


class BaseView(ttk.Frame):
    """Lớp cha của mọi màn hình. Subclass ghi đè `on_show`/`on_hide` thay vì làm việc trong `__init__`
    (view được tạo một lần nhưng có thể hiển thị nhiều lần)."""

    def __init__(self, parent, ctx: UIContext, nav) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.nav = nav  # ViewManager
        self._unsubscribers: list = []
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

    def subscribe(self, event: str, handler) -> None:
        """Đăng ký sự kiện và tự huỷ khi view bị destroy."""
        self._unsubscribers.append(self.ctx.bus.subscribe(event, handler))

    def on_show(self, **kwargs) -> None:  # noqa: B027 — hook rỗng có chủ đích
        """Gọi mỗi lần view được hiển thị."""

    def on_hide(self) -> None:  # noqa: B027
        """Gọi trước khi view bị ẩn (dừng timer, lưu nháp...)."""

    def destroy(self) -> None:
        for unsubscribe in self._unsubscribers:
            unsubscribe()
        self._unsubscribers.clear()
        super().destroy()
