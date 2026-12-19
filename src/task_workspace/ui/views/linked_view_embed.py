"""Khung nhúng Linked View trên trang Dashboard"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from ..callbacks import ViewCallbacks
from ..mock_props import ViewProps
from .dates import date_property_id
from .layout_base import BaseLayoutView
from .layouts import LAYOUTS, NEEDS_DATE_PROPERTY

EMBED_HEIGHT = 300


class LinkedViewEmbed(ttk.Frame):
    task_code = "VIEW-05"

    def __init__(self, parent, callbacks: ViewCallbacks | None = None, height: int = EMBED_HEIGHT) -> None:
        super().__init__(parent, borderwidth=1, relief="solid")
        self.callbacks = callbacks or ViewCallbacks()
        self.inner: BaseLayoutView | None = None
        self.props: ViewProps = {}
        self.source_available = True

        head = ttk.Frame(self, padding=(12, 8), style="Panel.TFrame")
        head.pack(fill="x")
        self.name_label = ttk.Label(head, font=("Segoe UI", 11, "bold"), style="Panel.TLabel")
        self.name_label.pack(side="left")
        self.arrow = ttk.Label(
            head, text="↗", foreground="#0969DA", font=("Segoe UI", 11, "bold"), style="Panel.TLabel"
        )
        self.arrow.pack(side="left", padx=(6, 0))
        self.source_label = ttk.Label(head, style="PanelMuted.TLabel")
        self.source_label.pack(side="right")
        ttk.Separator(self, orient="horizontal").pack(fill="x")
        self.body = ttk.Frame(self, height=height)
        self.body.pack(fill="both", expand=True)
        self.body.pack_propagate(False)
        self.body.columnconfigure(0, weight=1)
        self.body.rowconfigure(0, weight=1)

        self.lost = ttk.Frame(self.body, padding=24)
        self.lost_message = ttk.Label(self.lost, wraplength=520, justify="left")
        self.lost_message.pack(anchor="w")
        self.restore_button = ttk.Button(self.lost, text="Khôi phục", command=self.restore)
        self.restore_button.pack(anchor="w", pady=(12, 0))
        self.notice = ttk.Label(self.body, style="Muted.TLabel", padding=24)

    def render(self, props: ViewProps, source_available: bool = True) -> None:
        """`source_available=False` → hiện thông báo mất nguồn + nút khôi phục (`on_linked_source_restore`)."""
        self.props, self.source_available = props, source_available
        view = props.get("view", {})
        database = props.get("database", {})
        self.name_label.configure(text=view.get("name") or database.get("name", ""))
        show_arrow = (view.get("view_config") or {}).get("show_source_arrow", True)
        if show_arrow:
            self.arrow.pack(side="left", padx=(6, 0))
        else:
            self.arrow.pack_forget()
        self.source_label.configure(text=f"Nguồn: {database.get('name', '')}")

        if not source_available:
            self._drop_inner()
            self.notice.grid_remove()
            self.lost_message.configure(
                text=(
                    f"Sổ nguồn “{database.get('name', '')}” đã bị chuyển vào thùng rác "
                    "nên bảng tổng hợp này tạm ngưng hiển thị."
                )
            )
            self.lost.grid(row=0, column=0, sticky="nw")
            return
        self.lost.grid_remove()
        layout = view.get("layout_type", "list")

        if layout in NEEDS_DATE_PROPERTY and not date_property_id(props):
            self._drop_inner()
            self.notice.configure(
                text="Chọn một cột Ngày cho góc nhìn này ở sổ nguồn để hiển thị Lịch / Dòng thời gian."
            )
            self.notice.grid(row=0, column=0, sticky="nw")
            return
        self.notice.grid_remove()
        if self.inner is None or self.inner.layout_type != layout:
            self._drop_inner()
            self.inner = LAYOUTS[layout](self.body, self.callbacks)
            self.inner.grid(row=0, column=0, sticky="nsew")
        self.inner.render(props)

    def restore(self) -> None:
        self.callbacks.on_linked_source_restore(self.props.get("database", {}).get("id", ""))

    def _drop_inner(self) -> None:
        if self.inner is not None:
            self.inner.destroy()
            self.inner = None


class DashboardPage(ttk.Frame):
    """Trang Dashboard: xếp nhiều khối nhúng theo chiều dọc; trang cuộn dọc, mỗi khối còn cuộn độc lập bên trong."""

    def __init__(self, parent, callbacks: ViewCallbacks | None = None) -> None:
        super().__init__(parent)
        self.callbacks = callbacks or ViewCallbacks()
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.canvas = tk.Canvas(self, highlightthickness=0, background="#FFFFFF")
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.vsb.grid(row=0, column=1, sticky="ns")
        self.stack = ttk.Frame(self.canvas)
        self._window = self.canvas.create_window(0, 0, window=self.stack, anchor="nw")
        self.stack.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._window, width=e.width))
        self.canvas.bind("<MouseWheel>", self._on_mousewheel)
        self.stack.bind("<MouseWheel>", self._on_mousewheel)
        self.embeds: list[LinkedViewEmbed] = []

    def _on_mousewheel(self, event: tk.Event) -> None:
        if event.delta:
            self.canvas.yview_scroll(int(-event.delta / 120), "units")

    def render(self, blocks: list[dict[str, Any]]) -> None:
        """`blocks`: danh sách `{"props": ViewProps, "source_available": bool}` theo thứ tự từ trên xuống."""
        bg = ttk.Style(self).lookup("TFrame", "background") or "#FFFFFF"
        self.canvas.configure(background=bg)
        while len(self.embeds) > len(blocks):
            self.embeds.pop().destroy()
        while len(self.embeds) < len(blocks):
            embed = LinkedViewEmbed(self.stack, self.callbacks)
            embed.pack(fill="x", padx=16, pady=(14, 0))
            embed.bind("<MouseWheel>", self._on_mousewheel, add="+")
            self.embeds.append(embed)
        for embed, block in zip(self.embeds, blocks, strict=True):
            embed.render(block["props"], block.get("source_available", True))
