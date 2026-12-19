"""Thanh tab các View của một Database"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any

from ..callbacks import ViewCallbacks
from ..theme import THEMES

LAYOUT_LABELS: dict[str, str] = {
    "table": "Bảng",
    "board": "Kanban",
    "timeline": "Timeline",
    "calendar": "Lịch",
    "list": "Danh sách",
}
LAYOUT_ICONS: dict[str, str] = {
    "table": "▦",
    "board": "▥",
    "timeline": "═",
    "calendar": "◷",
    "list": "≡",
}
DRAG_THRESHOLD_PX = 5


class NewViewDialog(tk.Toplevel):
    """Hộp thoại tạo View mới: chọn layout (Table/Board/Timeline/Calendar/List) và đặt tên."""

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent)
        self.title("Tạo View mới")
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.result: tuple[str, str] | None = None

        self._title_var = tk.StringVar(value=LAYOUT_LABELS["table"])
        self._typed = False

        body = ttk.Frame(self, padding=16)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="Loại View").grid(row=0, column=0, sticky="w")
        self.layout_box = ttk.Combobox(
            body, state="readonly", values=[LAYOUT_LABELS[k] for k in LAYOUT_LABELS], width=24
        )
        self.layout_box.current(0)
        self.layout_box.grid(row=1, column=0, sticky="ew", pady=(2, 10))
        self.layout_box.bind("<<ComboboxSelected>>", self._on_layout_changed)

        ttk.Label(body, text="Tên View").grid(row=2, column=0, sticky="w")
        self.name_entry = ttk.Entry(body, textvariable=self._title_var, width=26)
        self.name_entry.grid(row=3, column=0, sticky="ew", pady=(2, 12))
        self.name_entry.bind("<Key>", lambda _e: setattr(self, "_typed", True))
        self.name_entry.bind("<Return>", lambda _e: self.submit())

        buttons = ttk.Frame(body)
        buttons.grid(row=4, column=0, sticky="e")
        ttk.Button(buttons, text="Huỷ", command=self.destroy).pack(side="right")
        self.ok_button = ttk.Button(buttons, text="Tạo", command=self.submit)
        self.ok_button.pack(side="right", padx=(0, 8))
        self.bind("<Escape>", lambda _e: self.destroy())

    @property
    def layout_type(self) -> str:
        label = self.layout_box.get()
        return next((k for k, v in LAYOUT_LABELS.items() if v == label), "table")

    def _on_layout_changed(self, _event: object = None) -> None:
        if not self._typed:
            self._title_var.set(LAYOUT_LABELS[self.layout_type])

    def submit(self) -> None:
        name = self._title_var.get().strip() or LAYOUT_LABELS[self.layout_type]
        self.result = (name, self.layout_type)
        self.destroy()

    def ask(self) -> tuple[str, str] | None:
        """Hiện hộp thoại dạng modal, trả về `(tên, layout)` hoặc None nếu huỷ."""
        self.grab_set()
        self.name_entry.focus_set()
        self.name_entry.selection_range(0, "end")
        self.wait_window(self)
        return self.result


def ask_new_view(parent: tk.Misc) -> tuple[str, str] | None:
    return NewViewDialog(parent).ask()


class ViewTabBar(ttk.Frame):
    """Hàng tab View + nút `+`."""

    def __init__(self, parent: tk.Misc, callbacks: ViewCallbacks | None = None) -> None:
        super().__init__(parent)
        self.callbacks = callbacks or ViewCallbacks()
        self._palette = THEMES["light"]
        self._views: dict[str, dict[str, Any]] = {}
        self._order: list[str] = []
        self._selected: str | None = None
        self._tabs: dict[str, tk.Label] = {}
        self._drag: dict[str, Any] | None = None
        self._editor: ttk.Entry | None = None

        self._row = ttk.Frame(self, padding=(12, 0, 0, 0))
        self._row.pack(side="left", fill="x")
        self._indicator = tk.Frame(self._row, height=2, background=self._palette["accent"])
        self.add_button = tk.Label(
            self, text="+", cursor="hand2", padx=10, pady=6, font=("Segoe UI", 11, "bold"),
            fg=self._palette["muted"], bg=self._palette["bg"],
        )
        self.add_button.pack(side="left", padx=(4, 0))
        self.add_button.bind("<Button-1>", lambda _e: self.create_view_interactive())
        self.add_button.bind("<Enter>", lambda _e: self.add_button.configure(fg=self._palette["fg"]))
        self.add_button.bind("<Leave>", lambda _e: self.add_button.configure(fg=self._palette["muted"]))

        self.delete_button = tk.Label(
            self, text="🗑", cursor="hand2", padx=6, pady=6, font=("Segoe UI", 10),
            fg=self._palette["muted"], bg=self._palette["bg"],
        )
        self.delete_button.pack(side="left", padx=(2, 0))
        self.delete_button.bind("<Button-1>", lambda _e: self.delete_view_interactive(self._selected))
        self.delete_button.bind("<Enter>", lambda _e: self.delete_button.configure(fg=self._palette["fg"]))
        self.delete_button.bind("<Leave>", lambda _e: self.delete_button.configure(fg=self._palette["muted"]))

    def apply_palette(self, palette: dict[str, str]) -> None:
        self._palette = palette
        self._indicator.configure(background=palette["accent"])
        self.add_button.configure(fg=palette["muted"], bg=palette["bg"])
        self.delete_button.configure(fg=palette["muted"], bg=palette["bg"])
        for view_id, label in self._tabs.items():
            self._style_tab(view_id, label)

    @property
    def order(self) -> list[str]:
        return list(self._order)

    @property
    def selected(self) -> str | None:
        return self._selected

    def set_views(self, views: list[dict[str, Any]], selected_id: str | None) -> None:
        """Vẽ lại tab theo `props["views"]`; bỏ qua nếu không có gì đổi (tránh làm mất thao tác đang dở)."""
        same = (
            [v["id"] for v in views] == self._order
            and {v["id"]: v.get("name") for v in views} == {k: v.get("name") for k, v in self._views.items()}
            and selected_id == self._selected
        )
        if same or self._drag is not None:
            return
        self._cancel_rename()
        self._views = {v["id"]: v for v in views}
        self._order = [v["id"] for v in views]
        self._selected = selected_id
        for label in self._tabs.values():
            label.destroy()
        self._tabs = {}
        for view_id in self._order:
            self._tabs[view_id] = self._make_tab(view_id)
        self._layout_tabs()

    def _make_tab(self, view_id: str) -> tk.Label:
        view = self._views[view_id]
        icon = LAYOUT_ICONS.get(view.get("layout_type", "table"), "▦")
        label = tk.Label(
            self._row, text=f"{icon}  {view.get('name', '?')}", padx=12, pady=7, cursor="hand2",
            font=("Segoe UI", 9),
        )
        label.bind("<ButtonPress-1>", lambda e, v=view_id: self._on_press(e, v))
        label.bind("<B1-Motion>", lambda e, v=view_id: self._on_motion(e, v))
        label.bind("<ButtonRelease-1>", lambda e, v=view_id: self._on_release(e, v))
        label.bind("<Double-Button-1>", lambda _e, v=view_id: self.begin_rename(v))
        label.bind("<Button-3>", lambda e, v=view_id: self._show_menu(e, v))
        label.bind("<Enter>", lambda _e, v=view_id, lbl=label: self._on_hover(v, lbl, True))
        label.bind("<Leave>", lambda _e, v=view_id, lbl=label: self._on_hover(v, lbl, False))
        return label

    def _on_hover(self, view_id: str, label: tk.Label, entered: bool) -> None:
        if view_id == self._selected:
            return
        palette = self._palette
        label.configure(
            bg=palette.get("panel", "#F7F8FA") if entered else palette["bg"],
            fg=palette["fg"] if entered else palette["muted"],
        )

    def _layout_tabs(self) -> None:
        self._indicator.grid_forget()
        for column, view_id in enumerate(self._order):
            label = self._tabs[view_id]
            label.grid(row=0, column=column, sticky="ns")
            self._style_tab(view_id, label)
            if view_id == self._selected:
                self._indicator.grid(row=1, column=column, sticky="ew")

    def _style_tab(self, view_id: str, label: tk.Label) -> None:
        palette = self._palette
        dragging = self._drag is not None and self._drag["id"] == view_id and self._drag["active"]
        if view_id == self._selected:
            label.configure(bg=palette["bg"], fg=palette["accent"], font=("Segoe UI", 9, "bold"))
        else:
            label.configure(bg=palette["bg"], fg=palette["muted"], font=("Segoe UI", 9))
        if dragging:
            label.configure(relief="solid", borderwidth=1)
        else:
            label.configure(relief="flat", borderwidth=0)

    def select(self, view_id: str) -> None:
        if view_id in self._views:
            self.callbacks.on_view_select(view_id)

    def create_view_interactive(self) -> None:
        picked = ask_new_view(self)
        if picked:
            self.callbacks.on_view_create(*picked)

    def begin_rename(self, view_id: str) -> None:
        label = self._tabs.get(view_id)
        if label is None:
            return
        self._cancel_rename()
        entry = ttk.Entry(self._row, width=max(8, len(self._views[view_id].get("name", "")) + 2))
        entry.insert(0, self._views[view_id].get("name", ""))
        entry.grid(row=0, column=self._order.index(view_id), sticky="ns")
        entry.lift()
        entry.focus_set()
        entry.selection_range(0, "end")
        entry.bind("<Return>", lambda _e: self.commit_rename(view_id, entry.get()))
        entry.bind("<Escape>", lambda _e: self._cancel_rename())
        entry.bind("<FocusOut>", lambda _e: self.commit_rename(view_id, entry.get()))
        self._editor = entry

    def commit_rename(self, view_id: str, name: str) -> None:
        editor, self._editor = self._editor, None
        if editor is not None:
            editor.destroy()
        name = name.strip()
        if name and view_id in self._views and name != self._views[view_id].get("name"):
            self.callbacks.on_view_rename(view_id, name)

    def _cancel_rename(self) -> None:
        editor, self._editor = self._editor, None
        if editor is not None:
            editor.destroy()

    def delete_view_interactive(self, view_id: str | None) -> None:
        if not view_id or view_id not in self._views:
            return
        if len(self._order) <= 1:
            messagebox.showinfo(
                "Không thể xoá",
                "Mỗi sổ ghi chú cần giữ lại ít nhất 1 góc nhìn.",
                parent=self.winfo_toplevel(),
            )
            return
        name = self._views[view_id].get("name", view_id)
        if messagebox.askyesno(
            "Xoá góc nhìn",
            f"Bạn có chắc muốn xoá góc nhìn “{name}”?",
            parent=self.winfo_toplevel(),
        ):
            self.callbacks.on_view_delete(view_id)

    def _show_menu(self, event: tk.Event, view_id: str) -> None:
        menu = tk.Menu(self, tearoff=False)
        menu.add_command(label="Đổi tên", command=lambda: self.begin_rename(view_id))
        menu.add_command(
            label="Xoá góc nhìn",
            state="normal" if len(self._order) > 1 else "disabled",
            command=lambda: self.delete_view_interactive(view_id),
        )
        menu.tk_popup(event.x_root, event.y_root)

    def _on_press(self, event: tk.Event, view_id: str) -> None:
        self._drag = {"id": view_id, "start_x": event.x_root, "active": False, "from": list(self._order)}

    def _on_motion(self, event: tk.Event, view_id: str) -> None:
        drag = self._drag
        if drag is None or drag["id"] != view_id:
            return
        if not drag["active"]:
            if abs(event.x_root - drag["start_x"]) < DRAG_THRESHOLD_PX:
                return
            drag["active"] = True
        self.move_tab(view_id, self._index_at(event.x_root, view_id))

    def _on_release(self, _event: tk.Event, view_id: str) -> None:
        drag, self._drag = self._drag, None
        if drag is None or drag["id"] != view_id:
            return
        if not drag["active"]:
            self.select(view_id)
            return
        self._style_tab(view_id, self._tabs[view_id])
        if self._order != drag["from"]:
            self.callbacks.on_view_reorder(list(self._order))

    def _index_at(self, x_root: int, dragged_id: str) -> int:
        """Vị trí chèn của tab đang kéo = số tab khác có tâm nằm bên trái con trỏ."""
        centers = [
            self._tabs[v].winfo_rootx() + self._tabs[v].winfo_width() / 2 for v in self._order if v != dragged_id
        ]
        return sum(1 for c in centers if c < x_root)

    def move_tab(self, view_id: str, new_index: int) -> None:
        """Dời tab trong danh sách hiển thị (chưa phát callback — callback chỉ phát khi thả chuột)."""
        if view_id not in self._order:
            return
        new_index = max(0, min(new_index, len(self._order) - 1))
        if self._order.index(view_id) == new_index:
            return
        self._order.remove(view_id)
        self._order.insert(new_index, view_id)
        self._layout_tabs()
