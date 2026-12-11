"""Phần chung của Table View và List View: một `ttk.Treeview` hiển thị bản ghi, có Group thu gọn/mở rộng,
nút OPEN khi rê chuột vào tên, kéo dòng giữa các nhóm và nút `+ New` — chủ sở hữu: TV-02 (VIEW-02).

`ttk.Treeview` vẽ lười nên cuộn mượt với hàng trăm bản ghi mà không phải tạo widget cho từng ô.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from ..callbacks import ViewCallbacks
from ..mock_props import ViewProps
from .layout_base import BaseLayoutView
from .value_format import NO_VALUE_LABEL

GROUP_PREFIX = "group:"


class RecordTree(BaseLayoutView):
    """Lớp cha: dựng cây dòng theo `props["groups"]`; lớp con quyết định cột và nội dung từng dòng."""

    show_mode = "tree headings"

    def __init__(self, parent, callbacks: ViewCallbacks | None = None) -> None:
        super().__init__(parent, callbacks)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(self, show=self.show_mode, selectmode="browse")
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.hsb = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=self.vsb.set, xscrollcommand=self._on_xscroll)
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.vsb.grid(row=0, column=1, sticky="ns")
        self.hsb.grid(row=1, column=0, sticky="ew")
        self.footer_row = 2  # lớp con có thể chèn dòng chân cột vào hàng này
        self.new_button = ttk.Button(self, text="+ Thêm dòng mới", command=lambda: self.callbacks.on_page_create({}))
        self.new_button.grid(row=3, column=0, sticky="w", padx=8, pady=6)

        self._collapsed_groups: set[str] = set()
        self._page_group: dict[str, Any] = {}  # page_id -> khoá nhóm
        self._group_keys: dict[str, Any] = {}  # iid nhóm -> khoá nhóm
        self._open_button = tk.Label(
            self.tree, text="OPEN", cursor="hand2", font=("Segoe UI", 8, "bold"), relief="solid", borderwidth=1,
            bg="#FFFFFF", fg="#0969DA",
        )
        self._open_target: str | None = None
        self._drag: dict[str, Any] | None = None

        self.tree.bind("<Motion>", self._on_motion, add="+")
        self.tree.bind("<Leave>", self._on_leave, add="+")
        self.tree.bind("<<TreeviewOpen>>", self._on_node_open, add="+")
        self.tree.bind("<<TreeviewClose>>", self._on_node_close, add="+")
        self.tree.bind("<ButtonPress-1>", self._on_press, add="+")
        self.tree.bind("<ButtonRelease-1>", self._on_release, add="+")
        self._open_button.bind("<Button-1>", lambda _e: self._open_current())

    # ----- chỗ lớp con ghi đè -----
    def configure_columns(self, props: ViewProps) -> None:
        raise NotImplementedError

    def row_text(self, page: dict[str, Any]) -> str:
        return page.get("title", "")

    def row_values(self, page: dict[str, Any]) -> tuple[str, ...]:
        return ()

    def group_values(self, group: dict[str, Any], pages: list[dict[str, Any]]) -> tuple[str, ...]:
        return ()

    def after_render(self, props: ViewProps) -> None:
        return None

    def _on_xscroll(self, first: str, last: str) -> None:
        self.hsb.set(first, last)

    # ----- vẽ -----
    def render(self, props: ViewProps) -> None:
        self.props = props
        self._page_group.clear()
        self._group_keys.clear()
        self.configure_columns(props)
        self.tree.delete(*self.tree.get_children())
        pages = {p["id"]: p for p in props.get("pages", [])}
        groups = props.get("groups") or []
        hide_empty = bool((props.get("view", {}).get("group_config") or {}).get("hide_empty_groups"))
        if groups:
            for index, group in enumerate(groups):
                members = [pages[i] for i in group.get("page_ids", []) if i in pages]
                if hide_empty and not members:
                    continue
                key = group.get("key")
                iid = f"{GROUP_PREFIX}{index}"
                self._group_keys[iid] = key
                label = group.get("label") or NO_VALUE_LABEL
                self.tree.insert(
                    "", "end", iid=iid, text=f"{label}  ({len(members)})",
                    values=self.group_values(group, members), open=iid not in self._collapsed_groups, tags=("group",),
                )
                self._insert_pages(iid, members, key)
        else:
            self._insert_pages("", list(pages.values()), None)
        self.tree.tag_configure("group", background="#F6F8FA", font=("Segoe UI", 9, "bold"))
        self.after_render(props)

    def _insert_pages(self, parent: str, pages: list[dict[str, Any]], group_key: Any) -> None:
        for page in pages:
            self._page_group[page["id"]] = group_key
            self.tree.insert(parent, "end", iid=page["id"], text=self.row_text(page), values=self.row_values(page))

    # ----- nút OPEN -----
    def _is_page_row(self, iid: str) -> bool:
        return bool(iid) and not iid.startswith(GROUP_PREFIX)

    def _on_motion(self, event: tk.Event) -> None:
        iid = self.tree.identify_row(event.y)
        if self._is_page_row(iid) and self.tree.identify_column(event.x) == "#0" and self._drag is None:
            bbox = self.tree.bbox(iid, "#0")
            if bbox:
                x, y, width, height = bbox
                self._open_target = iid
                self._open_button.place(x=x + width - 52, y=y + 1, width=48, height=max(height - 2, 14))
                return
        self._hide_open()

    def _on_leave(self, event: tk.Event) -> None:
        # Con trỏ đi vào chính nút OPEN (con của tree) cũng sinh <Leave>: khi đó giữ nút lại để bấm được.
        if self.winfo_containing(event.x_root, event.y_root) is not self._open_button:
            self._hide_open()

    def _hide_open(self) -> None:
        self._open_target = None
        self._open_button.place_forget()

    def _open_current(self) -> None:
        if self._open_target:
            self.callbacks.on_row_open(self._open_target)

    # ----- thu gọn / mở rộng nhóm -----
    def _on_node_open(self, _event: object = None) -> None:
        self._track_toggle(expanded=True)

    def _on_node_close(self, _event: object = None) -> None:
        self._track_toggle(expanded=False)

    def _track_toggle(self, expanded: bool) -> None:
        iid = self.tree.focus()
        if iid in self._group_keys:
            (self._collapsed_groups.discard if expanded else self._collapsed_groups.add)(iid)
        elif self._is_page_row(iid):
            self.on_page_toggle(iid, expanded)

    def on_page_toggle(self, page_id: str, expanded: bool) -> None:
        """Mở/đóng một dòng có Sub-items (VIEW-06)."""

    # ----- kéo dòng sang nhóm khác (UC-03.2 A1) -----
    def _on_press(self, event: tk.Event) -> None:
        iid = self.tree.identify_row(event.y)
        if self.tree.identify_region(event.x, event.y) in ("cell", "tree") and self._is_page_row(iid):
            self._drag = {"id": iid, "y": event.y, "active": False}
        else:
            self._drag = None

    def _on_release(self, event: tk.Event) -> None:
        drag, self._drag = self._drag, None
        if not drag or not self._group_keys or abs(event.y - drag["y"]) < 5:
            return
        target = self.group_key_at(event.y)
        if target is not _MISSING and target != self._page_group.get(drag["id"], _MISSING):
            self.callbacks.on_page_drop_group(drag["id"], target)

    def group_key_at(self, y: int) -> Any:
        """Khoá nhóm của dòng tại toạ độ `y` (cả dòng tiêu đề nhóm); `_MISSING` nếu thả ngoài vùng hợp lệ."""
        iid = self.tree.identify_row(y)
        if iid in self._group_keys:
            return self._group_keys[iid]
        if iid in self._page_group:
            return self._page_group[iid]
        return _MISSING


_MISSING = object()
