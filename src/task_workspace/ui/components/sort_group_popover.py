"""Popover Multi-level Sort và Group — chủ sở hữu: TV-03 (CMP-04, US-03.2).

Sort xếp chồng nhiều quy tắc, kéo thả đổi thứ tự ưu tiên; Group chọn thuộc tính + "Hide empty groups".

Component thuần: không gọi service; kết quả trả qua `on_apply(sorts, group)`. Thứ tự `sorts` = thứ tự ưu tiên
(khớp `sort_config` trong docs/data-contract.md). Có thể chỉ hiện một phần bằng `show_sort` / `show_group`
(toolbar có hai nút riêng `on_open_sort` / `on_open_group`).

Chạy thử không cần Backend: `python -m task_workspace.ui.components.sort_group_popover`.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk
from typing import Any

from ...models import GroupConfig, SortRule
from ._popover_common import (
    ERROR_COLOR,
    MISSING_PROPERTY_LABEL,
    Choice,
    ChoiceCombo,
    normalize_properties,
    open_popover_window,
    with_current,
)

DIRECTION_CHOICES: tuple[Choice, ...] = (("asc", "Ascending"), ("desc", "Descending"))
NO_GROUP = None  # giá trị của lựa chọn "(Không nhóm)"

# Kiểu không sắp xếp / không nhóm được ở giao diện. Thuộc tính đã lưu sẵn trong View vẫn hiển thị để không mất dữ liệu.
UNSORTABLE_TYPES = frozenset({"relation"})
UNGROUPABLE_TYPES = frozenset({"title", "id", "text", "url"})


class SortGroupPopover(ttk.Frame):
    task_code = "CMP-04"

    def __init__(
        self,
        parent,
        properties: list[dict],
        sorts: tuple[SortRule, ...],
        group: GroupConfig | None,
        on_apply: Callable[[tuple[SortRule, ...], GroupConfig | None], None],
        *,
        show_sort: bool = True,
        show_group: bool = True,
        live: bool = False,
    ) -> None:
        """`live=True`: gọi `on_apply` ngay sau mỗi thay đổi hợp lệ (View cập nhật theo thời gian thực)."""
        super().__init__(parent, padding=10)
        self.properties = normalize_properties(properties)
        self.sorts, self.group, self.on_apply = tuple(sorts), group, on_apply
        self.show_sort, self.show_group, self.live = show_sort, show_group, live
        self._props_by_id = {p["id"]: p for p in self.properties}
        self._sorts: list[SortRule] = list(sorts)
        self._group_id: str | None = group.property_id if group else NO_GROUP
        self._hide_empty = tk.BooleanVar(master=self, value=bool(group and group.hide_empty_groups))
        self.error_var = tk.StringVar(master=self, value="")
        self._sort_rows: list[ttk.Frame] = []
        self._drag_from: int | None = None
        self._drag_to: int | None = None

        self._sort_box = ttk.Frame(self)
        self._group_box = ttk.Frame(self)
        if show_sort:
            self._sort_box.pack(fill="x")
        if show_group:
            if show_sort:
                ttk.Separator(self).pack(fill="x", pady=8)
            self._group_box.pack(fill="x")
        footer = ttk.Frame(self)
        footer.pack(fill="x", pady=(10, 0))
        ttk.Button(footer, text="Áp dụng", command=self.apply).pack(side="right")
        ttk.Label(footer, textvariable=self.error_var, foreground=ERROR_COLOR, wraplength=320, justify="left").pack(
            side="right", padx=8
        )
        self._render()

    # ------------------------------------------------------------------ API công khai
    @classmethod
    def show(
        cls,
        anchor: tk.Misc,
        properties: list[dict],
        sorts: tuple[SortRule, ...],
        group: GroupConfig | None,
        on_apply,
        **kwargs: Any,
    ) -> tk.Toplevel:
        """Mở popover dưới `anchor`; bấm "Áp dụng" thành công thì đóng cửa sổ."""
        only_group = kwargs.get("show_sort") is False
        win = open_popover_window(anchor, "Group" if only_group else "Sort / Group")

        def _apply_and_close(result_sorts: tuple[SortRule, ...], result_group: GroupConfig | None) -> None:
            on_apply(result_sorts, result_group)
            win.destroy()

        cls(win, properties, sorts, group, _apply_and_close, **kwargs).pack(fill="both", expand=True)
        return win

    def get_result(self) -> tuple[tuple[SortRule, ...], GroupConfig | None]:
        group = GroupConfig(self._group_id, bool(self._hide_empty.get())) if self._group_id else None
        return tuple(self._sorts), group

    def validate(self) -> list[str]:
        errors: list[str] = []
        seen: set[str] = set()
        for rule in self._sorts:
            if rule.property_id not in self._props_by_id:
                errors.append("Có quy tắc sắp xếp trỏ tới thuộc tính đã bị xoá — chọn lại hoặc xoá quy tắc.")
            elif rule.property_id in seen:
                errors.append(f"Thuộc tính “{self._props_by_id[rule.property_id]['name']}” bị sắp xếp hai lần.")
            seen.add(rule.property_id)
        if self._group_id and self._group_id not in self._props_by_id:
            errors.append("Thuộc tính nhóm đã bị xoá — chọn lại hoặc bỏ nhóm.")
        return errors

    def apply(self) -> bool:
        errors = self.validate()
        if errors:
            self.error_var.set(errors[0])
            return False
        self.error_var.set("")
        self.sorts, self.group = self.get_result()
        self.on_apply(self.sorts, self.group)
        return True

    def add_sort(self, property_id: str | None = None, direction: str = "asc") -> SortRule | None:
        """Thêm quy tắc xuống cuối (ưu tiên thấp nhất). Mặc định chọn thuộc tính đầu tiên chưa được dùng."""
        if property_id is None:
            property_id = next((p["id"] for p in self._free_properties()), None)
            if property_id is None:
                return None
        rule = SortRule(property_id, direction)
        self._sorts.append(rule)
        self._changed()
        return rule

    def remove_sort(self, index: int) -> None:
        del self._sorts[index]
        self._changed()

    def set_sort_property(self, index: int, property_id: str) -> None:
        self._sorts[index] = SortRule(property_id, self._sorts[index].direction)
        self._changed()

    def set_sort_direction(self, index: int, direction: str) -> None:
        self._sorts[index] = SortRule(self._sorts[index].property_id, direction)
        self._changed()

    def move_sort(self, source: int, target: int) -> None:
        """Đưa quy tắc ở vị trí `source` tới vị trí `target` (0 = ưu tiên cao nhất)."""
        target = max(0, min(target, len(self._sorts) - 1))
        if source == target:
            return
        self._sorts.insert(target, self._sorts.pop(source))
        self._changed()

    def clear_sorts(self) -> None:
        self._sorts.clear()
        self._changed()

    def set_group(self, property_id: str | None) -> None:
        self._group_id = property_id
        if property_id is None:
            self._hide_empty.set(False)
        self._changed()

    def set_hide_empty(self, value: bool) -> None:
        self._hide_empty.set(bool(value))
        self._changed()

    # ------------------------------------------------------------------ logic nội bộ
    def _free_properties(self) -> list[dict[str, Any]]:
        used = {rule.property_id for rule in self._sorts}
        return [p for p in self.properties if p["type"] not in UNSORTABLE_TYPES and p["id"] not in used]

    def _changed(self) -> None:
        self.error_var.set("")
        self._render()
        if self.live and not self.validate():
            self.apply()

    # ------------------------------------------------------------------ giao diện
    def _render(self) -> None:
        for box in (self._sort_box, self._group_box):
            for child in box.winfo_children():
                child.destroy()
        if self.show_sort:
            self._draw_sort_section()
        if self.show_group:
            self._draw_group_section()

    def _draw_sort_section(self) -> None:
        header = ttk.Frame(self._sort_box)
        header.pack(fill="x")
        ttk.Label(header, text="Sort", font=("TkDefaultFont", 10, "bold")).pack(side="left")
        if self._sorts:
            ttk.Button(header, text="Xoá tất cả", command=self.clear_sorts).pack(side="right")
        self._sort_rows = []
        if not self._sorts:
            ttk.Label(self._sort_box, text="Chưa có quy tắc sắp xếp", style="Muted.TLabel").pack(anchor="w", pady=2)
        for index, rule in enumerate(self._sorts):
            self._draw_sort_row(index, rule)
        add = ttk.Button(self._sort_box, text="+ Add sort", command=self.add_sort)
        add.pack(anchor="w", pady=(4, 0))
        if not self._free_properties():
            add.state(["disabled"])

    def _draw_sort_row(self, index: int, rule: SortRule) -> None:
        row = ttk.Frame(self._sort_box)
        row.pack(fill="x", pady=2)
        self._sort_rows.append(row)
        handle = ttk.Label(row, text="⠿", width=2, cursor="fleur")
        handle.pack(side="left")
        handle.bind("<ButtonPress-1>", lambda e, i=index: self._drag_start(e, i))
        handle.bind("<B1-Motion>", self._drag_motion)
        handle.bind("<ButtonRelease-1>", self._drag_end)
        ttk.Label(row, text=str(index + 1), width=2, style="Muted.TLabel").pack(side="left")

        definition = self._props_by_id.get(rule.property_id)
        choices: list[Choice] = [
            (p["id"], p["name"])
            for p in self.properties
            if p["type"] not in UNSORTABLE_TYPES and (p["id"] == rule.property_id or self._not_used(p["id"]))
        ]
        if definition is None:
            choices.append((rule.property_id, MISSING_PROPERTY_LABEL))
        elif definition["type"] in UNSORTABLE_TYPES:
            choices.append((rule.property_id, definition["name"]))
        ChoiceCombo(row, choices, rule.property_id, lambda pid, i=index: self.set_sort_property(i, pid), width=18).pack(
            side="left", padx=2
        )
        ChoiceCombo(
            row,
            with_current(DIRECTION_CHOICES, rule.direction),
            rule.direction,
            lambda d, i=index: self.set_sort_direction(i, d),
            width=11,
        ).pack(side="left", padx=2)
        ttk.Button(row, text="✕", width=3, command=lambda i=index: self.remove_sort(i)).pack(side="right")
        down = ttk.Button(row, text="▼", width=3, command=lambda i=index: self.move_sort(i, i + 1))
        down.pack(side="right")
        up = ttk.Button(row, text="▲", width=3, command=lambda i=index: self.move_sort(i, i - 1))
        up.pack(side="right")
        if index == 0:
            up.state(["disabled"])
        if index == len(self._sorts) - 1:
            down.state(["disabled"])

    def _not_used(self, property_id: str) -> bool:
        return all(rule.property_id != property_id for rule in self._sorts)

    def _draw_group_section(self) -> None:
        ttk.Label(self._group_box, text="Group", font=("TkDefaultFont", 10, "bold")).pack(anchor="w")
        row = ttk.Frame(self._group_box)
        row.pack(fill="x", pady=2)
        ttk.Label(row, text="Group by", style="Muted.TLabel", width=9).pack(side="left")
        choices: list[Choice] = [(NO_GROUP, "(Không nhóm)")]
        choices += [
            (p["id"], p["name"])
            for p in self.properties
            if p["type"] not in UNGROUPABLE_TYPES or p["id"] == self._group_id
        ]
        if self._group_id and self._group_id not in self._props_by_id:
            choices.append((self._group_id, MISSING_PROPERTY_LABEL))
        ChoiceCombo(row, choices, self._group_id, self.set_group, width=22).pack(side="left", padx=2)
        hide = ttk.Checkbutton(
            self._group_box,
            text="Hide empty groups",
            variable=self._hide_empty,
            command=lambda: self.set_hide_empty(self._hide_empty.get()),
        )
        hide.pack(anchor="w", pady=2)
        if not self._group_id:
            hide.state(["disabled"])

    # ----- kéo thả đổi thứ tự ưu tiên (có thêm nút ▲▼ cho thao tác bằng bàn phím) -----
    def _index_at(self, y_root: int) -> int:
        """Vị trí hàng Sort đang nằm dưới con trỏ (kẹp trong [0, n-1])."""
        for index, row in enumerate(self._sort_rows):
            if y_root < row.winfo_rooty() + row.winfo_height():
                return index
        return max(len(self._sort_rows) - 1, 0)

    def _drag_start(self, _event: Any, index: int) -> None:
        self._drag_from = self._drag_to = index

    def _drag_motion(self, event: Any) -> None:
        if self._drag_from is None:
            return
        target = self._index_at(event.y_root)
        if target == self._drag_to:
            return
        self._drag_to = target
        for index, row in enumerate(self._sort_rows):  # tô sáng hàng sẽ nhận vị trí
            row.configure(style="Panel.TFrame" if index == target and target != self._drag_from else "TFrame")

    def _drag_end(self, event: Any = None) -> None:
        source, target = self._drag_from, self._drag_to
        self._drag_from = self._drag_to = None
        if source is None or target is None:
            return
        if event is not None:
            target = self._index_at(event.y_root)
        if target != source:
            self.move_sort(source, target)
        else:
            self._render()


def _demo() -> None:
    from ..mock_props import MOCK_VIEW_PROPS
    from ..theme import apply_theme

    root = tk.Tk()
    root.title("CMP-04 — Sort / Group popover (demo)")
    apply_theme(root)
    SortGroupPopover(
        root,
        MOCK_VIEW_PROPS["properties"],
        (SortRule("p-status", "asc"), SortRule("p-due", "desc")),
        GroupConfig("p-status", True),
        lambda sorts, group: print([s.to_json() for s in sorts], group),
    ).pack(fill="both", expand=True)
    root.mainloop()


if __name__ == "__main__":
    _demo()
