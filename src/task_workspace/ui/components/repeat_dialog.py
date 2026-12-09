"""Hộp thoại lịch lặp Repeat — chủ sở hữu: TV-03 (CMP-05, US-05.1, UC-05.1).

Every day / Every week (chọn các thứ) / Every month / Every year, kèm giờ khởi tạo (vd. Monday 08:30).
Trả về dữ liệu khớp bảng `recurring_schedules`; việc tính `next_run_at` là của TV-05 (`compute_next_run`).
"""

from __future__ import annotations

from collections.abc import Callable
from tkinter import ttk
from typing import Any


class RepeatDialog(ttk.Frame):
    task_code = "CMP-05"

    def __init__(
        self, parent, on_save: Callable[[dict[str, Any]], None], initial: dict[str, Any] | None = None
    ) -> None:
        super().__init__(parent)
        self.on_save, self.initial = on_save, initial
        ttk.Label(self, text=f"TODO({self.task_code}) Repeat dialog", style="Muted.TLabel").pack(padx=12, pady=12)
