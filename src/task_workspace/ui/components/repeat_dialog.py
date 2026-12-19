"""Hộp thoại lịch lặp tự động"""

from __future__ import annotations

import re
import tkinter as tk
from collections.abc import Callable
from tkinter import ttk
from typing import Any

from ...models import Frequency

_DAYS: list[tuple[str, str]] = [
    ("MON", "T2"),
    ("TUE", "T3"),
    ("WED", "T4"),
    ("THU", "T5"),
    ("FRI", "T6"),
    ("SAT", "T7"),
    ("SUN", "CN"),
]

_FREQ_TO_LABEL: dict[str, str] = {
    Frequency.DAILY.value: "Hàng ngày",
    Frequency.WEEKLY.value: "Hàng tuần",
    Frequency.MONTHLY.value: "Hàng tháng",
    Frequency.YEARLY.value: "Hàng năm",
}
_LABEL_TO_FREQ: dict[str, str] = {v: k for k, v in _FREQ_TO_LABEL.items()}


class RepeatDialog(ttk.Frame):
    task_code = "CMP-05"

    def __init__(
        self,
        parent: tk.Misc,
        on_save: Callable[[dict[str, Any]], None],
        initial: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(parent, padding=12)
        self.on_save = on_save
        self.initial = dict(initial or {})

        footer = ttk.Frame(self)
        footer.pack(side="bottom", fill="x", pady=(8, 0))
        ttk.Separator(self, orient="horizontal").pack(side="bottom", fill="x")
        self.confirm_label = ttk.Label(footer, text="", foreground="#059669")
        self.confirm_label.pack(side="left")
        ttk.Button(footer, text="Áp dụng lịch lặp", style="Accent.TButton", command=self.save).pack(side="right")

        ttk.Label(self, text="Lịch tự động tạo ghi chú định kỳ", font=("Segoe UI", 11, "bold")).pack(
            anchor="w", pady=(0, 4)
        )
        ttk.Label(
            self,
            text="Bước 1: Chọn chu kỳ rồi bấm 'Áp dụng lịch lặp'. Bước 2: Sang tab 'Mẫu ghi chú' bấm 'Lưu mẫu'.",
            style="Muted.TLabel",
            wraplength=540,
        ).pack(anchor="w", pady=(0, 8))

        self.error_label = ttk.Label(self, text="", foreground="#DC2626")
        self.error_label.pack(anchor="w")

        form = ttk.Frame(self)
        form.pack(fill="x")

        init_freq_code = str(self.initial.get("frequency") or Frequency.WEEKLY.value)
        ttk.Label(form, text="Chu kỳ lặp:").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)
        self.frequency_var = tk.StringVar(value=_FREQ_TO_LABEL.get(init_freq_code, init_freq_code))
        freq_cb = ttk.Combobox(
            form,
            textvariable=self.frequency_var,
            values=list(_FREQ_TO_LABEL.values()),
            state="readonly",
            width=16,
        )
        freq_cb.grid(row=0, column=1, sticky="w", pady=4)
        freq_cb.bind("<<ComboboxSelected>>", lambda _e: self._sync_visibility())

        ttk.Label(form, text="Lặp sau mỗi:").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=4)
        self.interval_var = tk.StringVar(value=str(self.initial.get("interval_value") or 1))
        ttk.Entry(form, textvariable=self.interval_var, width=8).grid(row=1, column=1, sticky="w", pady=4)

        ttk.Label(form, text="Giờ tạo (HH:MM):").grid(row=2, column=0, sticky="w", padx=(0, 8), pady=4)
        raw_time = str(self.initial.get("run_time") or "08:30")
        self.time_var = tk.StringVar(value=raw_time[:5])
        ttk.Entry(form, textvariable=self.time_var, width=10).grid(row=2, column=1, sticky="w", pady=4)

        ttk.Label(form, text="Múi giờ:").grid(row=3, column=0, sticky="w", padx=(0, 8), pady=4)
        self.timezone_var = tk.StringVar(value=str(self.initial.get("timezone") or "Asia/Ho_Chi_Minh"))
        ttk.Entry(form, textvariable=self.timezone_var, width=22).grid(row=3, column=1, sticky="w", pady=4)

        self.days_frame = ttk.LabelFrame(self, text="Chọn các thứ trong tuần", padding=6)
        init_days = set(self.initial.get("days_of_week") or ["MON"])
        self.day_vars: dict[str, tk.BooleanVar] = {}
        for code, label in _DAYS:
            var = tk.BooleanVar(value=code in init_days)
            self.day_vars[code] = var
            ttk.Checkbutton(self.days_frame, text=label, variable=var).pack(side="left", padx=2)

        self.month_frame = ttk.Frame(self)
        ttk.Label(self.month_frame, text="Ngày trong tháng (1–31):").pack(side="left", padx=(0, 6))
        self.dom_var = tk.StringVar(value=str(self.initial.get("day_of_month") or 1))
        ttk.Entry(self.month_frame, textvariable=self.dom_var, width=5).pack(side="left", padx=(0, 12))
        self.moy_label = ttk.Label(self.month_frame, text="Tháng (1–12):")
        self.moy_var = tk.StringVar(value=str(self.initial.get("month_of_year") or 1))
        self.moy_entry = ttk.Entry(self.month_frame, textvariable=self.moy_var, width=5)

        self.active_var = tk.BooleanVar(value=bool(self.initial.get("is_active", True)))
        ttk.Checkbutton(self, text="Kích hoạt lịch lặp tự động", variable=self.active_var).pack(
            anchor="w", pady=(10, 4)
        )

        self._sync_visibility()

    def _resolve_frequency(self) -> str:
        raw = self.frequency_var.get().strip()
        return _LABEL_TO_FREQ.get(raw, raw)

    def _sync_visibility(self) -> None:
        self.days_frame.pack_forget()
        self.month_frame.pack_forget()
        self.moy_label.pack_forget()
        self.moy_entry.pack_forget()

        freq = self._resolve_frequency()
        if freq == Frequency.WEEKLY.value:
            self.days_frame.pack(fill="x", pady=(6, 0))
        elif freq in (Frequency.MONTHLY.value, Frequency.YEARLY.value):
            self.month_frame.pack(fill="x", pady=(6, 0))
            if freq == Frequency.YEARLY.value:
                self.moy_label.pack(side="left", padx=(0, 4))
                self.moy_entry.pack(side="left")

    def build_schedule(self) -> dict[str, Any]:
        freq = self._resolve_frequency()
        interval = int(self.interval_var.get())
        if interval < 1:
            raise ValueError("Khoảng lặp phải lớn hơn hoặc bằng 1.")

        raw_time = self.time_var.get().strip()
        if not re.fullmatch(r"\d{2}:\d{2}(:\d{2})?", raw_time):
            raise ValueError("Giờ tạo phải có định dạng HH:MM (ví dụ: 08:30).")
        parts = [int(p) for p in raw_time.split(":")]
        if not (0 <= parts[0] <= 23 and 0 <= parts[1] <= 59):
            raise ValueError("Giờ tạo không hợp lệ.")
        run_time = f"{parts[0]:02d}:{parts[1]:02d}:{parts[2] if len(parts) == 3 else 0:02d}"

        days_of_week: list[str] | None = None
        day_of_month: int | None = None
        month_of_year: int | None = None

        if freq == Frequency.WEEKLY.value:
            days_of_week = [code for code, var in self.day_vars.items() if var.get()]
            if not days_of_week:
                raise ValueError("Lịch lặp theo tuần phải chọn ít nhất 1 thứ.")
        elif freq in (Frequency.MONTHLY.value, Frequency.YEARLY.value):
            day_of_month = int(self.dom_var.get())
            if not (1 <= day_of_month <= 31):
                raise ValueError("Ngày trong tháng phải từ 1 đến 31.")
            if freq == Frequency.YEARLY.value:
                month_of_year = int(self.moy_var.get())
                if not (1 <= month_of_year <= 12):
                    raise ValueError("Tháng trong năm phải từ 1 đến 12.")

        return {
            "frequency": freq,
            "interval_value": interval,
            "days_of_week": days_of_week,
            "day_of_month": day_of_month,
            "month_of_year": month_of_year,
            "run_time": run_time,
            "timezone": self.timezone_var.get().strip() or "Asia/Ho_Chi_Minh",
            "is_active": bool(self.active_var.get()),
        }

    def save(self) -> dict[str, Any] | None:
        self.error_label.configure(text="")
        self.confirm_label.configure(text="")
        try:
            payload = self.build_schedule()
        except ValueError as exc:
            self.error_label.configure(text=str(exc))
            return None
        freq_lbl = _FREQ_TO_LABEL.get(payload["frequency"], payload["frequency"])
        self.confirm_label.configure(text=f"✓ Đã gắn lịch: {freq_lbl} lúc {payload['run_time'][:5]}")
        self.on_save(payload)
        return payload
