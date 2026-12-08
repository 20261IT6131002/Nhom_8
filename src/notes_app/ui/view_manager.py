"""Điều hướng giữa các màn hình (view) — chủ sở hữu: TV-05 (nhiệm vụ APP-01)."""

from __future__ import annotations

import logging
from collections.abc import Callable
from tkinter import ttk

from .context import UIContext
from .views.base import BaseView

logger = logging.getLogger(__name__)

ViewFactory = Callable[[ttk.Frame, UIContext, "ViewManager"], BaseView]


class ViewManager:
    """Đăng ký view theo tên, tạo lười (lazy) và chuyển đổi bằng `show(name, **kwargs)`.

        manager.register("login", lambda parent, ctx, nav: LoginView(parent, ctx, nav))
        manager.show("main")
    """

    def __init__(self, container: ttk.Frame, ctx: UIContext) -> None:
        self._container = container
        self._ctx = ctx
        self._factories: dict[str, ViewFactory] = {}
        self._views: dict[str, BaseView] = {}
        self._current: str | None = None

    @property
    def current(self) -> str | None:
        return self._current

    def register(self, name: str, factory: ViewFactory) -> None:
        self._factories[name] = factory

    def show(self, name: str, **kwargs) -> BaseView:
        if name not in self._factories:
            raise KeyError(f"View chưa đăng ký: {name}")
        if self._current and self._current in self._views:
            self._views[self._current].on_hide()
            self._views[self._current].grid_remove()
        view = self._views.get(name)
        if view is None:
            view = self._factories[name](self._container, self._ctx, self)
            view.grid(row=0, column=0, sticky="nsew")
            self._views[name] = view
        else:
            view.grid()
        self._current = name
        logger.debug("Hiển thị view %s", name)
        view.on_show(**kwargs)
        return view

    def reset(self) -> None:
        """Huỷ toàn bộ view đã tạo (dùng khi đăng xuất để xoá dữ liệu cũ khỏi màn hình)."""
        for view in self._views.values():
            view.destroy()
        self._views.clear()
        self._current = None
