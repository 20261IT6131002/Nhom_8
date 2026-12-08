"""Sidebar cho sổ tay, thẻ và các nhóm ghi chú cố định (ORG-03)."""

from __future__ import annotations

import tkinter as tk
from tkinter import colorchooser, messagebox, simpledialog, ttk

from ...exceptions import NotesAppError, ValidationError
from ..events import Events
from ..sidebar_state import filter_changes_for_selection


class Sidebar(ttk.Frame):
    """Hiển thị tổ chức ghi chú và chuyển lựa chọn thành NoteQuery qua FilterState."""

    _FIXED = (
        ("fixed:all", "Tất cả ghi chú"),
        ("fixed:pinned", "Ghim"),
        ("fixed:inbox", "Chưa phân loại (Inbox)"),
        ("fixed:archived", "Lưu trữ"),
        ("fixed:trashed", "Thùng rác"),
    )

    def __init__(self, parent, ctx) -> None:
        super().__init__(parent, padding=8)
        self.ctx = ctx
        self._selected_iids: tuple[str, ...] = ("fixed:all",)
        self._unsubscribers = [
            ctx.bus.subscribe(Events.NOTEBOOKS_CHANGED, self._on_data_changed),
            ctx.bus.subscribe(Events.TAGS_CHANGED, self._on_data_changed),
            ctx.bus.subscribe(Events.NOTE_SAVED, self._on_data_changed),
            ctx.bus.subscribe(Events.NOTE_DELETED, self._on_data_changed),
            ctx.bus.subscribe(Events.USER_LOGGED_IN, self._on_login),
            ctx.bus.subscribe(Events.USER_LOGGED_OUT, self._on_logout),
        ]

        header = ttk.Frame(self)
        header.pack(fill="x")
        ttk.Label(header, text="Không gian làm việc", font=("Segoe UI", 11, "bold")).pack(side="left")
        create_menu = tk.Menu(self, tearoff=False)
        create_menu.add_command(label="Sổ tay", command=lambda: self._create_item("notebook"))
        create_menu.add_command(label="Thẻ", command=lambda: self._create_item("tag"))
        ttk.Menubutton(header, text="+", width=3, menu=create_menu).pack(side="right")

        self.tree = ttk.Treeview(self, show="tree", selectmode="extended", height=20)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True, pady=(8, 4))
        scrollbar.pack(side="right", fill="y", pady=(8, 4))
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Button-3>", self._show_context_menu)

        actions = ttk.Frame(self)
        actions.pack(fill="x", side="bottom")
        ttk.Button(actions, text="Tạo", command=self._create_item).pack(side="left", fill="x", expand=True)
        ttk.Button(actions, text="Đổi tên", command=self._rename_item).pack(side="left", fill="x", expand=True)
        ttk.Button(actions, text="Màu", command=self._change_color).pack(side="left", fill="x", expand=True)
        ttk.Button(actions, text="Xóa", command=self._delete_item).pack(side="left", fill="x", expand=True)
        ttk.Button(actions, text="Gộp thẻ", command=self._merge_tags).pack(side="left", fill="x", expand=True)

        self.match_all = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            self,
            text="Khớp tất cả thẻ",
            variable=self.match_all,
            command=self._update_selected_tags,
        ).pack(fill="x", side="bottom", pady=(4, 0))
        self.refresh()

    def refresh(self) -> None:
        """Reload notebooks and tags while preserving the selected filter when possible."""
        selected = self._selected_iids
        self.tree.delete(*self.tree.get_children(""))
        fixed_root = self.tree.insert("", "end", iid="group:fixed", text="GHI CHÚ", open=True)
        for iid, title in self._FIXED:
            self.tree.insert(fixed_root, "end", iid=iid, text=title)

        notebook_root = self.tree.insert("", "end", iid="group:notebooks", text="SỔ TAY", open=True)
        tag_root = self.tree.insert("", "end", iid="group:tags", text="THẺ", open=True)
        try:
            for notebook in self.ctx.services.notebooks.list_notebooks():
                count = notebook.note_count if notebook.note_count is not None else 0
                color_dot = "● " if notebook.color else ""
                text = f"{color_dot}{notebook.name}  ({count})"
                color_tag = f"notebook-color-{notebook.id}"
                if notebook.color:
                    self.tree.tag_configure(color_tag, foreground=notebook.color)
                self.tree.insert(
                    notebook_root,
                    "end",
                    iid=f"notebook:{notebook.id}",
                    text=text,
                    tags=(color_tag,) if notebook.color else (),
                )
            for tag in self.ctx.services.tags.list_tags():
                count = tag.note_count if tag.note_count is not None else 0
                color_dot = "● " if tag.color else ""
                color_tag = f"tag-color-{tag.id}"
                if tag.color:
                    self.tree.tag_configure(color_tag, foreground=tag.color)
                self.tree.insert(
                    tag_root,
                    "end",
                    iid=f"tag:{tag.id}",
                    text=f"{color_dot}#{tag.name}  ({count})",
                    tags=(color_tag,) if tag.color else (),
                )
        except NotesAppError as exc:
            self._show_error(exc)

        available = set(self.tree.get_children(fixed_root))
        available.update(self.tree.get_children(notebook_root))
        available.update(self.tree.get_children(tag_root))
        keep = tuple(iid for iid in selected if iid in available)
        if keep:
            self._selected_iids = keep
        else:
            self._selected_iids = ("fixed:all",)
            self.ctx.filters.update(**self._cleared_changes())
        self.tree.selection_set(self._selected_iids)
        self.match_all.set(self.ctx.filters.query.tag_match_all)

    def _on_select(self, _event=None) -> None:
        selected = tuple(iid for iid in self.tree.selection() if not iid.startswith("group:"))
        if not selected:
            return
        self._selected_iids = selected
        self._apply_selection(selected)

    def _apply_selection(self, selected: tuple[str, ...]) -> None:
        tag_iids = tuple(iid for iid in selected if iid.startswith("tag:"))
        if tag_iids and len(tag_iids) == len(selected):
            self.ctx.filters.update(**filter_changes_for_selection(tag_iids, self.match_all.get()))
            return

        iid = selected[0]
        self._selected_iids = (iid,)
        self.tree.selection_set(iid)
        self.ctx.filters.update(**filter_changes_for_selection((iid,)))

    @staticmethod
    def _cleared_changes() -> dict:
        return {
            "notebook_id": None,
            "uncategorized_only": False,
            "tag_ids": (),
            "tag_match_all": False,
            "only_pinned": False,
            "archived": False,
            "trashed": False,
        }

    def _update_selected_tags(self) -> None:
        selected = tuple(iid for iid in self.tree.selection() if iid.startswith("tag:"))
        if selected:
            self._apply_selection(selected)

    def _on_login(self, **_payload) -> None:
        self._selected_iids = ("fixed:all",)
        self.ctx.filters.reset()
        self.refresh()

    def _on_logout(self, **_payload) -> None:
        self._selected_iids = ("fixed:all",)
        self.ctx.filters.reset()
        self.tree.delete(*self.tree.get_children(""))

    def _on_data_changed(self, **_payload) -> None:
        self.refresh()

    def _selected_item(self) -> tuple[str, int] | None:
        selected = self.tree.selection()
        if not selected:
            return None
        iid = selected[0]
        if iid.startswith("notebook:"):
            return "notebook", int(iid.split(":", 1)[1])
        if iid.startswith("tag:"):
            return "tag", int(iid.split(":", 1)[1])
        return None

    def _show_context_menu(self, event) -> None:
        iid = self.tree.identify_row(event.y)
        if not iid or iid.startswith("group:") or iid.startswith("fixed:"):
            return
        self.tree.selection_set(iid)
        menu = tk.Menu(self, tearoff=False)
        menu.add_command(label="Đổi tên", command=self._rename_item)
        menu.add_command(label="Đổi màu", command=self._change_color)
        menu.add_command(label="Xóa", command=self._delete_item)
        if iid.startswith("tag:"):
            menu.add_command(label="Gộp thẻ đã chọn", command=self._merge_tags)
        menu.tk_popup(event.x_root, event.y_root)

    def _create_item(self, kind: str | None = None) -> None:
        choice = self._selected_item()
        kind = kind or ("tag" if choice and choice[0] == "tag" else "notebook")
        title = "Tạo thẻ" if kind == "tag" else "Tạo sổ tay"
        name = simpledialog.askstring(title, "Tên:", parent=self.winfo_toplevel())
        if name is None:
            return
        color = colorchooser.askcolor(title="Chọn màu", parent=self.winfo_toplevel())[1]
        try:
            if kind == "tag":
                self.ctx.services.tags.create_tag(name, color)
                self.ctx.bus.publish(Events.TAGS_CHANGED)
            else:
                self.ctx.services.notebooks.create_notebook(name, color)
                self.ctx.bus.publish(Events.NOTEBOOKS_CHANGED)
        except NotesAppError as exc:
            self._show_error(exc)

    def _rename_item(self) -> None:
        selected = self._selected_item()
        if selected is None:
            return
        kind, item_id = selected
        service = self.ctx.services.notebooks if kind == "notebook" else self.ctx.services.tags
        try:
            records = service.list_notebooks() if kind == "notebook" else service.list_tags()
        except NotesAppError as exc:
            self._show_error(exc)
            return
        current = next((record for record in records if record.id == item_id), None)
        if current is None:
            self.refresh()
            return
        name = simpledialog.askstring("Đổi tên", "Tên mới:", initialvalue=current.name, parent=self.winfo_toplevel())
        if name is None:
            return
        try:
            if kind == "notebook":
                service.rename_notebook(item_id, name, current.color)
                self.ctx.bus.publish(Events.NOTEBOOKS_CHANGED)
            else:
                service.rename_tag(item_id, name, current.color)
                self.ctx.bus.publish(Events.TAGS_CHANGED)
        except NotesAppError as exc:
            self._show_error(exc)

    def _change_color(self) -> None:
        selected = self._selected_item()
        if selected is None:
            return
        kind, item_id = selected
        service = self.ctx.services.notebooks if kind == "notebook" else self.ctx.services.tags
        try:
            records = service.list_notebooks() if kind == "notebook" else service.list_tags()
        except NotesAppError as exc:
            self._show_error(exc)
            return
        current = next((record for record in records if record.id == item_id), None)
        if current is None:
            self.refresh()
            return
        _, color = colorchooser.askcolor(initialcolor=current.color, title="Đổi màu", parent=self.winfo_toplevel())
        if color is None:
            return
        try:
            if kind == "notebook":
                service.rename_notebook(item_id, current.name, color)
                self.ctx.bus.publish(Events.NOTEBOOKS_CHANGED)
            else:
                service.rename_tag(item_id, current.name, color)
                self.ctx.bus.publish(Events.TAGS_CHANGED)
        except NotesAppError as exc:
            self._show_error(exc)

    def _delete_item(self) -> None:
        selected = self._selected_item()
        if selected is None:
            return
        kind, item_id = selected
        if kind == "notebook":
            confirmed = messagebox.askyesno(
                "Xóa sổ tay",
                "Xóa sổ tay này? Ghi chú bên trong vẫn được giữ và sẽ chuyển về Chưa phân loại (Inbox).",
                parent=self.winfo_toplevel(),
            )
        else:
            confirmed = messagebox.askyesno(
                "Xóa thẻ",
                "Xóa thẻ này khỏi các ghi chú? Các ghi chú vẫn được giữ.",
                parent=self.winfo_toplevel(),
            )
        if not confirmed:
            return
        try:
            if kind == "notebook":
                self.ctx.services.notebooks.delete_notebook(item_id)
                self.ctx.bus.publish(Events.NOTEBOOKS_CHANGED)
            else:
                self.ctx.services.tags.delete_tag(item_id)
                self.ctx.bus.publish(Events.TAGS_CHANGED)
        except NotesAppError as exc:
            self._show_error(exc)

    def _merge_tags(self) -> None:
        selected = [iid for iid in self.tree.selection() if iid.startswith("tag:")]
        if len(selected) != 2:
            messagebox.showinfo("Gộp thẻ", "Hãy chọn đúng hai thẻ nguồn và đích.", parent=self.winfo_toplevel())
            return
        try:
            tags = self.ctx.services.tags.list_tags()
        except NotesAppError as exc:
            self._show_error(exc)
            return
        selected_ids = {int(iid.split(":", 1)[1]) for iid in selected}
        selected_tags = [tag for tag in tags if tag.id in selected_ids]
        if len(selected_tags) != 2:
            self.refresh()
            return
        choices = {tag.name.casefold(): tag for tag in selected_tags}
        target_name = simpledialog.askstring(
            "Gộp thẻ",
            "Nhập tên thẻ đích (thẻ còn lại sẽ được gộp vào đây): " + " / ".join(tag.name for tag in selected_tags),
            parent=self.winfo_toplevel(),
        )
        if target_name is None:
            return
        target = choices.get(target_name.strip().casefold())
        if target is None:
            self._show_error(ValidationError("Thẻ đích phải là một trong hai thẻ đang chọn."))
            return
        source = next(tag for tag in selected_tags if tag.id != target.id)
        source_id, target_id = source.id, target.id
        if not messagebox.askyesno(
            "Gộp thẻ",
            f"Gộp thẻ #{source.name} vào #{target.name}? Các ghi chú sẽ giữ một liên kết duy nhất với thẻ đích.",
            parent=self.winfo_toplevel(),
        ):
            return
        try:
            self.ctx.services.tags.merge_tags(source_id, target_id)
            self._selected_iids = (f"tag:{target_id}",)
            self.ctx.bus.publish(Events.TAGS_CHANGED)
        except NotesAppError as exc:
            self._show_error(exc)

    def _show_error(self, error: NotesAppError) -> None:
        messagebox.showerror("Không thể cập nhật", str(error), parent=self.winfo_toplevel())

    def destroy(self) -> None:
        for unsubscribe in self._unsubscribers:
            unsubscribe()
        self._unsubscribers.clear()
        super().destroy()
