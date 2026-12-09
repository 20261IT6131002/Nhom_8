"""Popover Multi-level Sort và Group — chủ sở hữu: TV-03 (CMP-04, US-03.2).

Sort xếp chồng nhiều quy tắc, kéo thả đổi thứ tự ưu tiên; Group chọn thuộc tính + "Hide empty groups".
"""

from __future__ import annotations

from collections.abc import Callable
from tkinter import ttk

from ...models import GroupConfig, SortRule


class SortGroupPopover(ttk.Frame):
    task_code = "CMP-04"

    def __init__(
        self,
        parent,
        properties: list[dict],
        sorts: tuple[SortRule, ...],
        group: GroupConfig | None,
        on_apply: Callable[[tuple[SortRule, ...], GroupConfig | None], None],
    ) -> None:
        super().__init__(parent)
        self.properties, self.sorts, self.group, self.on_apply = properties, sorts, group, on_apply
        text = f"TODO({self.task_code}) Sort / Group popover"
        ttk.Label(self, text=text, style="Muted.TLabel").pack(padx=12, pady=12)
