"""Trình soạn thảo Block tối giản"""

from __future__ import annotations

import logging
import os
import tkinter as tk
from collections.abc import Callable
from tkinter import filedialog, ttk
from typing import Any

from ...exceptions import TaskWorkspaceError
from ...models import BlockType, PageBlock
from ...utils.ids import new_id
from ..context import UIContext
from ..events import Events

logger = logging.getLogger(__name__)

BLOCK_TYPE_LABELS: list[tuple[str, str]] = [
    (BlockType.PARAGRAPH.value, "Văn bản"),
    (BlockType.HEADING_1.value, "Tiêu đề 1"),
    (BlockType.HEADING_2.value, "Tiêu đề 2"),
    (BlockType.HEADING_3.value, "Tiêu đề 3"),
    (BlockType.TO_DO.value, "To-do"),
    (BlockType.BULLETED_LIST.value, "Danh sách"),
    (BlockType.TOGGLE.value, "Toggle"),
]

_FONT_BY_TYPE: dict[str, tuple[str, int, str]] = {
    BlockType.HEADING_1.value: ("Segoe UI", 14, "bold"),
    BlockType.HEADING_2.value: ("Segoe UI", 12, "bold"),
    BlockType.HEADING_3.value: ("Segoe UI", 10, "bold"),
}


class BlockEditor(ttk.Frame):
    task_code = "CMP-02"

    def __init__(
        self,
        parent: tk.Misc,
        ctx: UIContext | None,
        page_id: str,
        *,
        initial_blocks: list[dict[str, Any]] | None = None,
        on_change: Callable[[list[dict[str, Any]]], None] | None = None,
        persist: bool = True,
    ) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.page_id = page_id
        self.on_change = on_change
        self._persist = persist
        self._blocks: list[PageBlock] = []
        self._collapsed_toggles: set[str] = set()
        self._save_jobs: dict[str, str] = {}
        self._image_refs: list[Any] = []

        toolbar_wrap = ttk.Frame(self)
        toolbar_wrap.pack(fill="x", pady=(0, 6))
        row1 = ttk.Frame(toolbar_wrap)
        row1.pack(fill="x", pady=(0, 3))
        row2 = ttk.Frame(toolbar_wrap)
        row2.pack(fill="x")

        all_buttons = [*BLOCK_TYPE_LABELS, (BlockType.IMAGE.value, "Ảnh")]
        for idx, (btype, label) in enumerate(all_buttons):
            target_row = row1 if idx < 4 else row2
            cmd = self.add_image_block if btype == BlockType.IMAGE.value else (lambda bt=btype: self.add_block(bt))
            ttk.Button(target_row, text=f"+ {label}", style="Toolbar.TButton", command=cmd).pack(
                side="left", padx=(0, 4)
            )
        self.status_label = ttk.Label(row1, text="Đã lưu", style="Muted.TLabel")
        self.status_label.pack(side="right")

        self.rows_frame = ttk.Frame(self)
        self.rows_frame.pack(fill="both", expand=True)

        self._load_initial_blocks(initial_blocks)
        self._render_blocks()

    def _load_initial_blocks(self, initial_blocks: list[dict[str, Any]] | None) -> None:
        if initial_blocks is not None:
            for idx, spec in enumerate(initial_blocks, start=1):
                bid = str(spec.get("id") or new_id())
                self._blocks.append(
                    PageBlock(
                        id=bid,
                        page_id=self.page_id,
                        parent_block_id=spec.get("parent_block_id"),
                        block_type=str(spec.get("block_type") or BlockType.PARAGRAPH.value),
                        content=dict(spec.get("content") or {"text": ""}),
                        position=float(spec.get("position") or idx * 100),
                    )
                )
            return

        if self._persist and self.ctx is not None and self.page_id:
            try:
                self._blocks = list(self.ctx.services.blocks.list_blocks(self.page_id))
            except (TaskWorkspaceError, Exception) as exc:
                logger.debug("Không nạp được blocks từ DB cho %s (chế độ cục bộ): %s", self.page_id, exc)
                self._blocks = []

    def add_block(
        self,
        block_type: str = BlockType.PARAGRAPH.value,
        text: str = "",
        *,
        parent_block_id: str | None = None,
        after_block_id: str | None = None,
    ) -> PageBlock:
        content: dict[str, Any] = {"text": text}
        if block_type == BlockType.TO_DO.value:
            content["checked"] = False

        created: PageBlock | None = None
        if self._persist and self.ctx is not None and self.page_id:
            try:
                self._set_status("Đang lưu…")
                created = self.ctx.services.blocks.add_block(
                    self.page_id,
                    block_type,
                    content,
                    parent_block_id=parent_block_id,
                    after_block_id=after_block_id,
                )
                self._set_status("Đã lưu")
            except TaskWorkspaceError as exc:
                self._set_status(f"Lỗi lưu: {exc}")
            except Exception:
                self._set_status("Đã lưu (cục bộ)")

        if created is None:
            created = PageBlock(
                id=new_id(),
                page_id=self.page_id,
                parent_block_id=parent_block_id,
                block_type=block_type,
                content=content,
                position=float((len(self._blocks) + 1) * 100),
            )

        if after_block_id:
            idx = next((i for i, b in enumerate(self._blocks) if b.id == after_block_id), len(self._blocks) - 1)
            self._blocks.insert(idx + 1, created)
        else:
            self._blocks.append(created)

        self._render_blocks()
        self._notify_change()
        return created

    def add_image_block(self, image_path: str | None = None, caption: str = "") -> PageBlock | None:
        """Đính kèm hình ảnh vào ghi chú dưới dạng khối `BlockType.IMAGE`."""
        path = image_path
        if not path:
            path = filedialog.askopenfilename(
                title="Chọn hình ảnh đính kèm",
                filetypes=[
                    ("Hình ảnh", "*.png *.jpg *.jpeg *.gif *.bmp *.webp"),
                    ("Tất cả tệp", "*.*"),
                ],
                parent=self.winfo_toplevel(),
            )
        if not path:
            return None
        label = caption or os.path.basename(path)
        blk = self.add_block(BlockType.IMAGE.value, text=label)
        self.update_block_content(blk.id, {"path": path, "text": label}, immediate=True)
        self._render_blocks()
        return blk

    def update_block_content(self, block_id: str, content: dict[str, Any], *, immediate: bool = False) -> None:
        block = next((b for b in self._blocks if b.id == block_id), None)
        if block is None:
            return
        block.content = dict(content)

        if block.block_type == BlockType.PARAGRAPH.value:
            raw_text = str(block.content.get("text") or "")
            if raw_text.startswith("[] ") or raw_text == "[]":
                block.block_type = BlockType.TO_DO.value
                block.content = {"text": raw_text[2:].lstrip(), "checked": False}
                self._persist_block_now(block)
                self._render_blocks()
                self._notify_change()
                return

        if immediate:
            self._persist_block_now(block)
        else:
            self._set_status("Đang lưu…")
            prev_job = self._save_jobs.pop(block_id, None)
            if prev_job:
                self.after_cancel(prev_job)
            self._save_jobs[block_id] = self.after(300, lambda b=block: self._persist_block_now(b))

        self._notify_change()

    def _persist_block_now(self, block: PageBlock) -> None:
        self._save_jobs.pop(block.id, None)
        if self._persist and self.ctx is not None and self.page_id:
            try:
                self.ctx.services.blocks.update_block(block.id, block.content)
                self._set_status("Đã lưu")
                self.ctx.bus.publish(Events.PAGE_UPDATED, page_id=self.page_id)
            except TaskWorkspaceError as exc:
                self._set_status(f"Lỗi lưu: {exc}")
            except Exception:
                self._set_status("Đã lưu (cục bộ)")
        else:
            self._set_status("Đã lưu")

    def delete_block(self, block_id: str) -> None:
        self._blocks = [b for b in self._blocks if b.id != block_id and b.parent_block_id != block_id]
        if self._persist and self.ctx is not None and self.page_id:
            try:
                self.ctx.services.blocks.delete_block(block_id)
                self._set_status("Đã lưu")
            except TaskWorkspaceError as exc:
                self._set_status(f"Lỗi xoá: {exc}")
            except Exception:
                self._set_status("Đã lưu (cục bộ)")
        self._render_blocks()
        self._notify_change()

    def indent_block_into_previous_toggle(self, block_id: str) -> bool:
        """Nhấn Tab để thụt khối vào bên trong khối Toggle liền trước."""
        idx = next((i for i, b in enumerate(self._blocks) if b.id == block_id), -1)
        if idx <= 0:
            return False
        prev_toggle = next(
            (b for b in reversed(self._blocks[:idx]) if b.block_type == BlockType.TOGGLE.value),
            None,
        )
        if prev_toggle is None:
            return False
        self._blocks[idx].parent_block_id = prev_toggle.id
        self._render_blocks()
        self._notify_change()
        return True

    def export_blocks(self) -> list[dict[str, Any]]:
        """Xuất danh sách block theo định dạng `database_templates.template_blocks`."""
        by_parent: dict[str | None, list[PageBlock]] = {}
        for b in self._blocks:
            by_parent.setdefault(b.parent_block_id, []).append(b)

        def build(parent_id: str | None) -> list[dict[str, Any]]:
            out: list[dict[str, Any]] = []
            for blk in by_parent.get(parent_id, []):
                entry: dict[str, Any] = {"block_type": blk.block_type, "content": dict(blk.content)}
                children = build(blk.id)
                if children:
                    entry["children"] = children
                out.append(entry)
            return out

        return build(None)

    def _notify_change(self) -> None:
        if self.on_change is not None:
            self.on_change(self.export_blocks())

    def _set_status(self, text: str) -> None:
        self.status_label.configure(text=text)

    def _toggle_expand(self, toggle_id: str) -> None:
        if toggle_id in self._collapsed_toggles:
            self._collapsed_toggles.remove(toggle_id)
        else:
            self._collapsed_toggles.add(toggle_id)
        self._render_blocks()

    def _load_thumbnail(self, path: str) -> Any | None:
        if not path or not os.path.isfile(path):
            return None
        try:
            from PIL import Image, ImageTk  # type: ignore[import-not-found]

            img = Image.open(path)
            img.thumbnail((320, 200))
            photo = ImageTk.PhotoImage(img)
            self._image_refs.append(photo)
            return photo
        except Exception:
            pass
        try:
            photo = tk.PhotoImage(file=path)
            if photo.width() > 320:
                factor = max(1, photo.width() // 320)
                photo = photo.subsample(factor, factor)
            self._image_refs.append(photo)
            return photo
        except Exception:
            return None

    def _render_blocks(self) -> None:
        for child in self.rows_frame.winfo_children():
            child.destroy()
        self._image_refs.clear()

        if not self._blocks:
            ttk.Label(
                self.rows_frame,
                text="Chưa có nội dung. Bấm '+ Văn bản', '+ To-do' hoặc '+ Ảnh' để thêm khối.",
                style="Muted.TLabel",
            ).pack(anchor="w", pady=8)
            return

        for blk in self._blocks:
            if blk.parent_block_id and blk.parent_block_id in self._collapsed_toggles:
                continue
            row = ttk.Frame(self.rows_frame)
            indent = 24 if blk.parent_block_id else 0
            row.pack(fill="x", pady=2, padx=(indent, 0))

            if blk.block_type == BlockType.IMAGE.value:
                img_box = ttk.Frame(row, padding=(4, 4))
                img_box.pack(side="left", fill="x", expand=True)
                img_path = str(blk.content.get("path") or "")
                photo = self._load_thumbnail(img_path)
                if photo is not None:
                    ttk.Label(img_box, image=photo).pack(anchor="w", pady=(0, 4))
                else:
                    fname = os.path.basename(img_path) if img_path else "(chưa chọn ảnh)"
                    ttk.Label(img_box, text=f"🖼 Ảnh đính kèm: {fname}", style="Muted.TLabel").pack(
                        anchor="w", pady=(0, 4)
                    )
                cap_var = tk.StringVar(value=str(blk.content.get("text") or ""))
                cap_entry = ttk.Entry(img_box, textvariable=cap_var)
                cap_entry.pack(fill="x")
                cap_entry.bind(
                    "<KeyRelease>",
                    lambda _e, b=blk, v=cap_var: self.update_block_content(b.id, {**b.content, "text": v.get()}),
                )
                ttk.Button(row, text="×", width=2, command=lambda bid=blk.id: self.delete_block(bid)).pack(
                    side="right", padx=(4, 0), anchor="n"
                )
                continue

            if blk.block_type == BlockType.TO_DO.value:
                chk_var = tk.BooleanVar(value=bool(blk.content.get("checked", False)))
                ttk.Checkbutton(
                    row,
                    variable=chk_var,
                    command=lambda b=blk, v=chk_var: self.update_block_content(
                        b.id, {**b.content, "checked": bool(v.get())}, immediate=True
                    ),
                ).pack(side="left", padx=(0, 4))
            elif blk.block_type == BlockType.BULLETED_LIST.value:
                ttk.Label(row, text="•").pack(side="left", padx=(4, 6))
            elif blk.block_type == BlockType.TOGGLE.value:
                arrow = "▶" if blk.id in self._collapsed_toggles else "▼"
                ttk.Button(row, text=arrow, width=2, command=lambda bid=blk.id: self._toggle_expand(bid)).pack(
                    side="left", padx=(0, 4)
                )

            if blk.block_type == BlockType.PARAGRAPH.value:
                raw_text = str(blk.content.get("text") or "")
                line_count = max(2, min(10, raw_text.count("\n") + 1 + len(raw_text) // 48))
                txt = tk.Text(
                    row,
                    wrap="word",
                    height=line_count,
                    font=("Segoe UI", 10),
                    relief="solid",
                    borderwidth=1,
                    padx=6,
                    pady=4,
                    undo=True,
                )
                txt.insert("1.0", raw_text)
                txt.pack(side="left", fill="x", expand=True)

                def _on_text_key(_event: tk.Event, b: PageBlock = blk, w: tk.Text = txt) -> None:
                    content_str = w.get("1.0", "end-1c")
                    lines_needed = max(2, min(10, content_str.count("\n") + 1 + len(content_str) // 48))
                    if int(w.cget("height")) != lines_needed:
                        w.configure(height=lines_needed)
                    self.update_block_content(b.id, {**b.content, "text": content_str})

                def _on_ctrl_return(_event: tk.Event, b: PageBlock = blk) -> str:
                    self.add_block(BlockType.PARAGRAPH.value, after_block_id=b.id, parent_block_id=b.parent_block_id)
                    return "break"

                def _on_text_backspace(_event: tk.Event, b: PageBlock = blk, w: tk.Text = txt) -> str | None:
                    if w.get("1.0", "end-1c") == "":
                        self.delete_block(b.id)
                        return "break"
                    return None

                def _on_text_tab(_event: tk.Event, b: PageBlock = blk) -> str:
                    if self.indent_block_into_previous_toggle(b.id):
                        return "break"
                    return "break"

                txt.bind("<KeyRelease>", _on_text_key)
                txt.bind("<Control-Return>", _on_ctrl_return)
                txt.bind("<BackSpace>", _on_text_backspace)
                txt.bind("<Tab>", _on_text_tab)

                ttk.Button(row, text="×", width=2, command=lambda bid=blk.id: self.delete_block(bid)).pack(
                    side="right", padx=(4, 0), anchor="n"
                )
                continue

            text_var = tk.StringVar(value=str(blk.content.get("text") or ""))
            entry = ttk.Entry(row, textvariable=text_var)
            font = _FONT_BY_TYPE.get(blk.block_type)
            if font:
                entry.configure(font=font)
            entry.pack(side="left", fill="x", expand=True)

            def _on_key_release(_event: tk.Event, b: PageBlock = blk, v: tk.StringVar = text_var) -> None:
                self.update_block_content(b.id, {**b.content, "text": v.get()})

            def _on_return(_event: tk.Event, b: PageBlock = blk) -> str:
                self.add_block(BlockType.PARAGRAPH.value, after_block_id=b.id, parent_block_id=b.parent_block_id)
                return "break"

            def _on_backspace(_event: tk.Event, b: PageBlock = blk, v: tk.StringVar = text_var) -> str | None:
                if v.get() == "":
                    self.delete_block(b.id)
                    return "break"
                return None

            def _on_tab(_event: tk.Event, b: PageBlock = blk) -> str:
                self.indent_block_into_previous_toggle(b.id)
                return "break"

            entry.bind("<KeyRelease>", _on_key_release)
            entry.bind("<Return>", _on_return)
            entry.bind("<BackSpace>", _on_backspace)
            entry.bind("<Tab>", _on_tab)

            ttk.Button(row, text="×", width=2, command=lambda bid=blk.id: self.delete_block(bid)).pack(
                side="right", padx=(4, 0)
            )
