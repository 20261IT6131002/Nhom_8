"""Tiện ích dùng chung cho các popover cấu hình View của CMP-04 (Filter / Sort / Group).

Nội bộ của gói `components` — không phải API công khai cho TV-02/TV-04.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Sequence
from dataclasses import asdict, is_dataclass
from tkinter import ttk
from typing import Any

Choice = tuple[Any, str]  # (giá trị thật, nhãn hiển thị)

MISSING_PROPERTY_LABEL = "⚠ Thuộc tính đã bị xoá"
ERROR_COLOR = "#CF222E"


def normalize_properties(properties: Sequence[Any]) -> list[dict[str, Any]]:
    """Chấp nhận dict (theo `mock_props`) hoặc dataclass `PropertyDefinition`; `type` luôn là `str`."""
    result: list[dict[str, Any]] = []
    for prop in properties:
        data = asdict(prop) if is_dataclass(prop) and not isinstance(prop, type) else dict(prop)
        ptype = data.get("type")
        data["type"] = str(getattr(ptype, "value", ptype) or "text")
        result.append(data)
    return result


def with_current(choices: Sequence[Choice], value: Any, label: str | None = None) -> list[Choice]:
    """Thêm `value` vào danh sách lựa chọn nếu chưa có (vd. nhãn đã bị xoá) để không làm mất dữ liệu đã lưu."""
    result = list(choices)
    if value is not None and not any(v == value for v, _ in result):
        result.append((value, label or f"⚠ {value}"))
    return result


class ChoiceCombo(ttk.Combobox):
    """Combobox chỉ đọc, trả về giá trị thật (không phải nhãn) qua `on_select(value)`."""

    def __init__(
        self,
        parent: tk.Misc,
        choices: Sequence[Choice],
        value: Any = None,
        on_select: Callable[[Any], None] | None = None,
        width: int = 14,
    ) -> None:
        super().__init__(parent, state="readonly", width=width, values=[label for _, label in choices])
        self._choices = list(choices)
        self._on_select = on_select
        self.set_value(value)
        self.bind("<<ComboboxSelected>>", self._selected)

    @property
    def value(self) -> Any:
        index = self.current()
        return self._choices[index][0] if 0 <= index < len(self._choices) else None

    def set_value(self, value: Any) -> None:
        for index, (candidate, _label) in enumerate(self._choices):
            if candidate == value and type(candidate) is type(value):
                self.current(index)
                return
        self.set("")

    def _selected(self, _event: tk.Event | None = None) -> None:
        self.selection_clear()
        if self._on_select is not None:
            self._on_select(self.value)


def open_popover_window(anchor: tk.Misc, title: str) -> tk.Toplevel:
    """Cửa sổ nổi đặt ngay dưới `anchor` (nút trên toolbar), dùng cho `show()` của các popover."""
    win = tk.Toplevel(anchor)
    win.title(title)
    win.transient(anchor.winfo_toplevel())
    anchor.update_idletasks()
    win.geometry(f"+{anchor.winfo_rootx()}+{anchor.winfo_rooty() + max(anchor.winfo_height(), 22)}")
    return win
