"""Component hiển thị & chỉnh sửa từng kiểu thuộc tính — chủ sở hữu: TV-03 (CMP-01, US-01.1, US-04.1).

Là component THUẦN: nhận `definition` (dict cột) + `value` (value_json) và báo thay đổi qua `on_change(value_json)`;
không gọi service. TV-02 nhúng vào ô bảng / thẻ Kanban / Peek bằng `create_cell(...)`.
"""

from __future__ import annotations

from collections.abc import Callable
from tkinter import ttk
from typing import Any

ChangeHandler = Callable[[dict[str, Any]], None]


class PropertyCell(ttk.Frame):
    """Lớp cha. Bản khung chỉ hiện giá trị dạng chữ; lớp con (StatusCell, SelectCell, ...) ghi đè `render_value`."""

    type_name = "text"

    def __init__(
        self,
        parent,
        definition: dict[str, Any],
        value: dict[str, Any] | None = None,
        on_change: ChangeHandler | None = None,
        readonly: bool = False,
    ) -> None:
        super().__init__(parent)
        self.definition, self.value, self.on_change, self.readonly = definition, value, on_change, readonly
        self._label = ttk.Label(self)
        self._label.pack(anchor="w")
        self.render_value()

    def set_value(self, value: dict[str, Any] | None) -> None:
        self.value = value
        self.render_value()

    def render_value(self) -> None:
        v = self.value or {}
        text = v.get("label") or v.get("text") or v.get("number") or v.get("start") or ""
        self._label.configure(text=str(text))


# Mỗi lớp dưới đây do CMP-01 hiện thực đầy đủ (hiển thị + trình chỉnh sửa).
class TitleCell(PropertyCell):
    """Tên bản ghi."""

    type_name = "title"


class StatusCell(PropertyCell):
    """3 nhóm To-do / In Progress / Complete, nhiều nhãn mỗi nhóm."""

    type_name = "status"


class SelectCell(PropertyCell):
    """chọn 1 nhãn."""

    type_name = "select"


class MultiSelectCell(PropertyCell):
    """chọn nhiều nhãn."""

    type_name = "multi_select"


class DateCell(PropertyCell):
    """Date Picker: ngày bắt đầu, bật/tắt ngày kết thúc, giờ cụ thể."""

    type_name = "date"


class PersonCell(PropertyCell):
    """chọn người."""

    type_name = "person"


class NumberCell(PropertyCell):
    """số."""

    type_name = "number"


class CheckboxCell(PropertyCell):
    """hộp kiểm."""

    type_name = "checkbox"


class IdCell(PropertyCell):
    """chỉ đọc, mã tự tăng như TASK-7."""

    type_name = "id"


class RollupCell(PropertyCell):
    """số hoặc thanh tiến độ Bar/Ring."""

    type_name = "rollup"


class CreatedTimeCell(PropertyCell):
    """Thời điểm tạo bản ghi (chỉ đọc)."""

    type_name = "created_time"

    def __init__(
        self,
        parent,
        definition: dict[str, Any],
        value: dict[str, Any] | None = None,
        on_change: ChangeHandler | None = None,
        readonly: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, definition, value, on_change, readonly=True, **kwargs)

    def render_value(self) -> None:
        v = self.value or {}
        text = v.get("created_time") or v.get("timestamp") or v.get("text") or v.get("start") or ""
        self._label.configure(text=str(text))


class LastEditedTimeCell(PropertyCell):
    """Thời điểm chỉnh sửa gần nhất (chỉ đọc)."""

    type_name = "last_edited_time"

    def __init__(
        self,
        parent,
        definition: dict[str, Any],
        value: dict[str, Any] | None = None,
        on_change: ChangeHandler | None = None,
        readonly: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, definition, value, on_change, readonly=True, **kwargs)

    def render_value(self) -> None:
        v = self.value or {}
        text = (
            v.get("last_edited_time")
            or v.get("edited_time")
            or v.get("timestamp")
            or v.get("text")
            or ""
        )
        self._label.configure(text=str(text))

class RelationCell(PropertyCell):
    """Liên kết tới bản ghi/trang khác."""

    type_name = "relation"

    def render_value(self) -> None:
        v = self.value or {}
        text = v.get("label") or v.get("title") or v.get("text") or v.get("id") or ""
        self._label.configure(text=str(text))


DEFAULT_MOCK_USERS: list[dict[str, Any]] = [
    {"id": "user-1", "name": "Minh"},
    {"id": "user-2", "name": "Lan"},
    {"id": "user-3", "name": "Nam"},
]

STATUS_GROUP_ORDER: tuple[str, ...] = ("todo", "in_progress", "complete")

STATUS_GROUP_LABELS: dict[str, str] = {
    "todo": "To-do",
    "in_progress": "In Progress",
    "complete": "Complete",
}

CELL_TYPES: dict[str, type[PropertyCell]] = {
    cls.type_name: cls
    for cls in (
        TitleCell,
        StatusCell,
        SelectCell,
        MultiSelectCell,
        DateCell,
        PersonCell,
        NumberCell,
        CheckboxCell,
        IdCell,
        RollupCell,
        CreatedTimeCell,
        LastEditedTimeCell,
    )
}


def create_cell(
    parent,
    definition: dict[str, Any],
    value: dict[str, Any] | None = None,
    on_change: ChangeHandler | None = None,
    readonly: bool = False,
) -> PropertyCell:
    """Factory theo `definition["type"]`; kiểu chưa có component riêng dùng `PropertyCell` mặc định."""
    cls = CELL_TYPES.get(definition.get("type", "text"), PropertyCell)
    return cls(parent, definition, value, on_change, readonly)

