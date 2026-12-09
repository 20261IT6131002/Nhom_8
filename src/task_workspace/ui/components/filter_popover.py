"""Popover Advanced Filter — chủ sở hữu: TV-03 (CMP-04, US-03.1, UC-03.1).

Dựng/sửa cây `FilterGroup` (AND/OR lồng nhau); toán tử hiển thị theo kiểu thuộc tính (`FilterEngine.supported_ops`);
Date có bộ lọc tương đối (Today, Tomorrow, Past week, Next 7 days...), Person có giá trị động Me.
Trả cây qua `on_apply`.
"""

from __future__ import annotations

from collections.abc import Callable
from tkinter import ttk

from ...models import FilterGroup


class FilterPopover(ttk.Frame):
    task_code = "CMP-04"

    def __init__(
        self, parent, properties: list[dict], tree: FilterGroup, on_apply: Callable[[FilterGroup], None]
    ) -> None:
        super().__init__(parent)
        self.properties, self.tree, self.on_apply = properties, tree, on_apply
        ttk.Label(self, text=f"TODO({self.task_code}) Filter popover", style="Muted.TLabel").pack(padx=12, pady=12)
