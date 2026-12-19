"""Popover Multi-level Sort và Group"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk
from typing import Any

from ...models import GroupConfig, SortRule

_DIR_TO_LABEL = {"asc": "Tăng dần (A→Z)", "desc": "Giảm dần (Z→A)"}
_LABEL_TO_DIR = {v: k for k, v in _DIR_TO_LABEL.items()}


class SortGroupPopover(ttk.Frame):
    task_code = "CMP-04"

    def __init__(
        self,
        parent: tk.Misc,
        properties: list[dict[str, Any]],
        sorts: tuple[SortRule, ...],
        group: GroupConfig | None,
        on_apply: Callable[[tuple[SortRule, ...], GroupConfig | None], None],
    ) -> None:
        super().__init__(parent, padding=10)
        self.properties = list(properties)
        self.on_apply = on_apply
        self._sorts: list[list[str]] = [[r.property_id, r.direction] for r in sorts]
        self._group_prop_var = tk.StringVar(value=group.property_id if group else "")
        self._hide_empty_var = tk.BooleanVar(value=bool(group.hide_empty_groups) if group else False)

        footer = ttk.Frame(self)
        footer.pack(side="bottom", fill="x", pady=(8, 0))
        ttk.Separator(self, orient="horizontal").pack(side="bottom", fill="x")
        ttk.Button(footer, text="Đặt lại", command=self.reset).pack(side="left")
        ttk.Button(footer, text="Áp dụng", style="Accent.TButton", command=self.apply).pack(side="right")

        sort_box = ttk.LabelFrame(self, text="Sắp xếp nhiều tiêu chí", padding=6)
        sort_box.pack(fill="x", pady=(0, 8))
        self.sort_rows = ttk.Frame(sort_box)
        self.sort_rows.pack(fill="x")
        ttk.Button(sort_box, text="+ Thêm tiêu chí sắp xếp", command=self.add_sort).pack(anchor="w", pady=(6, 0))

        group_box = ttk.LabelFrame(self, text="Gom nhóm ghi chú", padding=6)
        group_box.pack(fill="x", pady=(0, 8))

        g_row = ttk.Frame(group_box)
        g_row.pack(fill="x")
        ttk.Label(g_row, text="Nhóm theo:").pack(side="left", padx=(0, 6))

        name_counts: dict[str, int] = {}
        for p in self.properties:
            name_counts[p["name"]] = name_counts.get(p["name"], 0) + 1
        self._prop_labels: list[str] = []
        self._id_by_label: dict[str, str] = {}
        self._label_by_id: dict[str, str] = {}
        for p in self.properties:
            clean = p["name"] if name_counts[p["name"]] == 1 else f"{p['name']} ({p.get('type', '')})"
            self._prop_labels.append(clean)
            self._id_by_label[clean] = p["id"]
            self._id_by_label[f"{p['name']} ({p['id']})"] = p["id"]
            self._id_by_label[p["id"]] = p["id"]
            self._label_by_id[p["id"]] = clean
        self._group_labels = ["(Không nhóm)"] + self._prop_labels

        initial_label = self._label_by_id.get(self._group_prop_var.get(), "(Không nhóm)")
        self._group_display_var = tk.StringVar(value=initial_label)
        g_cb = ttk.Combobox(
            g_row, textvariable=self._group_display_var, values=self._group_labels, state="readonly", width=26
        )
        g_cb.pack(side="left", fill="x", expand=True)
        g_cb.bind("<<ComboboxSelected>>", self._on_group_pick)

        ttk.Checkbutton(group_box, text="Ẩn nhóm không có ghi chú", variable=self._hide_empty_var).pack(
            anchor="w", pady=(6, 0)
        )

        self._render_sorts()

    def _on_group_pick(self, _event: object = None) -> None:
        self._group_prop_var.set(self._id_by_label.get(self._group_display_var.get(), ""))

    def add_sort(self, property_id: str | None = None, direction: str = "asc") -> None:
        pid = property_id or (self.properties[0]["id"] if self.properties else "")
        if not pid:
            return
        self._sorts.append([pid, direction])
        self._render_sorts()

    def remove_sort(self, index: int) -> None:
        if 0 <= index < len(self._sorts):
            self._sorts.pop(index)
            self._render_sorts()

    def move_sort(self, index: int, delta: int) -> None:
        target = index + delta
        if 0 <= index < len(self._sorts) and 0 <= target < len(self._sorts):
            self._sorts[index], self._sorts[target] = self._sorts[target], self._sorts[index]
            self._render_sorts()

    def set_group(self, property_id: str | None, *, hide_empty_groups: bool = False) -> None:
        self._group_prop_var.set(property_id or "")
        self._group_display_var.set(self._label_by_id.get(property_id or "", "(Không nhóm)"))
        self._hide_empty_var.set(hide_empty_groups)

    def reset(self) -> None:
        self._sorts.clear()
        self.set_group(None, hide_empty_groups=False)
        self._render_sorts()
        self.apply()

    def build_result(self) -> tuple[tuple[SortRule, ...], GroupConfig | None]:
        sorts = tuple(SortRule(pid, direction) for pid, direction in self._sorts if pid)
        group_pid = self._group_prop_var.get().strip()
        group = GroupConfig(group_pid, bool(self._hide_empty_var.get())) if group_pid else None
        return sorts, group

    def apply(self) -> tuple[tuple[SortRule, ...], GroupConfig | None]:
        result = self.build_result()
        self.on_apply(*result)
        return result

    def _render_sorts(self) -> None:
        for child in self.sort_rows.winfo_children():
            child.destroy()

        if not self._sorts:
            ttk.Label(self.sort_rows, text="Chưa có quy tắc sắp xếp.", style="Muted.TLabel").pack(anchor="w")
            return

        prop_labels = self._prop_labels
        for idx, entry in enumerate(self._sorts):
            row = ttk.Frame(self.sort_rows)
            row.pack(fill="x", pady=2)

            p_var = tk.StringVar(value=self._label_by_id.get(entry[0], prop_labels[0] if prop_labels else ""))
            p_cb = ttk.Combobox(row, textvariable=p_var, values=prop_labels, state="readonly", width=22)
            p_cb.pack(side="left", padx=(0, 4))
            p_cb.bind(
                "<<ComboboxSelected>>",
                lambda _e, i=idx, v=p_var: self._sorts[i].__setitem__(0, self._id_by_label.get(v.get(), "")),
            )

            d_var = tk.StringVar(value=_DIR_TO_LABEL.get(entry[1], entry[1]))
            d_cb = ttk.Combobox(
                row, textvariable=d_var, values=list(_DIR_TO_LABEL.values()), state="readonly", width=15
            )
            d_cb.pack(side="left", padx=(0, 4))
            d_cb.bind(
                "<<ComboboxSelected>>",
                lambda _e, i=idx, v=d_var: self._sorts[i].__setitem__(1, _LABEL_TO_DIR.get(v.get(), v.get())),
            )

            ttk.Button(row, text="↑", width=2, command=lambda i=idx: self.move_sort(i, -1)).pack(side="left", padx=1)
            ttk.Button(row, text="↓", width=2, command=lambda i=idx: self.move_sort(i, 1)).pack(side="left", padx=1)
            ttk.Button(row, text="×", width=2, command=lambda i=idx: self.remove_sort(i)).pack(side="right")
