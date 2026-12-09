"""Trình tạo quy tắc Automation (When → Do) — chủ sở hữu: TV-03 (CMP-05, US-05.2, UC-05.2).

Trigger: Page added | Property edited (thuộc tính + giá trị). Action: Edit property (giá trị tĩnh hoặc Now/Today/
Person who triggered), Add page to..., Edit pages in.... Trả dữ liệu khớp `database_automations` qua `on_create`.
"""

from __future__ import annotations

from collections.abc import Callable
from tkinter import ttk
from typing import Any


class AutomationBuilder(ttk.Frame):
    task_code = "CMP-05"

    def __init__(self, parent, properties: list[dict], on_create: Callable[[dict[str, Any]], None]) -> None:
        super().__init__(parent)
        self.properties, self.on_create = properties, on_create
        ttk.Label(self, text=f"TODO({self.task_code}) Automation builder", style="Muted.TLabel").pack(padx=12, pady=12)
