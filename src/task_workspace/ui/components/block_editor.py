"""Trình soạn thảo Block tối giản — chủ sở hữu: TV-03 (CMP-02, US-01.2).

Hỗ trợ Text, Heading 1–3, To-do list (gõ `[]` để tạo), Bulleted list, Toggle;
lưu từng thao tác qua `ctx.services.blocks`.
"""

from __future__ import annotations

import contextlib
import queue
import threading
import tkinter as tk
from collections.abc import Callable
from tkinter import ttk
from typing import Any

from ...exceptions import TaskWorkspaceError
from ...models import BlockType, PageBlock
from ...utils.ids import new_id
from ..context import UIContext

SUPPORTED_BLOCK_TYPES: tuple[tuple[str, str], ...] = (
    (BlockType.PARAGRAPH.value, "Text"),
    (BlockType.HEADING_1.value, "Heading 1"),
    (BlockType.HEADING_2.value, "Heading 2"),
    (BlockType.HEADING_3.value, "Heading 3"),
    (BlockType.TO_DO.value, "To-do list"),
    (BlockType.BULLETED_LIST.value, "Bulleted list"),
    (BlockType.TOGGLE.value, "Toggle"),
)

_BLOCK_LABELS: dict[str, str] = dict(SUPPORTED_BLOCK_TYPES)

_BLOCK_FONTS: dict[str, tuple[str, int, str] | tuple[str, int]] = {
    BlockType.HEADING_1.value: ("Segoe UI", 14, "bold"),
    BlockType.HEADING_2.value: ("Segoe UI", 12, "bold"),
    BlockType.HEADING_3.value: ("Segoe UI", 10, "bold"),
    BlockType.TOGGLE.value: ("Segoe UI", 9, "bold"),
}


def detect_block_shortcut(text: str, current_type: str) -> tuple[str, str] | None:
    """Nhận diện cú pháp gõ nhanh ở đầu khối: `[]`/`[] ` → To-do, `- ` → Bullet, `# `..`### ` → Heading."""
    if current_type != BlockType.PARAGRAPH.value:
        return None
    if text == "[]" or text.startswith("[] "):
        rest = text[2:].lstrip(" ")
        return BlockType.TO_DO.value, rest
    if text.startswith("- "):
        return BlockType.BULLETED_LIST.value, text[2:]
    if text.startswith("### "):
        return BlockType.HEADING_3.value, text[4:]
    if text.startswith("## "):
        return BlockType.HEADING_2.value, text[3:]
    if text.startswith("# "):
        return BlockType.HEADING_1.value, text[2:]
    if text.startswith("> "):
        return BlockType.TOGGLE.value, text[2:]
    return None


class _BlockRow:
    """Trạng thái và widget cho một dòng Block trong `BlockEditor`."""

    def __init__(self, block: PageBlock) -> None:
        self.block = block
        self.collapsed = False
        self.frame: ttk.Frame | None = None
        self.entry: tk.Entry | None = None
        self.text_var: tk.StringVar | None = None
        self.check_var: tk.BooleanVar | None = None


class BlockEditor(ttk.Frame):
    task_code = "CMP-02"

    def __init__(
        self,
        parent: tk.Misc,
        ctx: UIContext | None,
        page_id: str | None,
        on_status_change: Callable[[str], None] | None = None,
        local_only: bool = False,
        initial_blocks: list[dict[str, Any]] | None = None,
        on_blocks_change: Callable[[list[dict[str, Any]]], None] | None = None,
        debounce_ms: int = 250,
    ) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.page_id = page_id
        self.on_status_change = on_status_change
        self.local_only = local_only or ctx is None or not page_id
        self.on_blocks_change = on_blocks_change
        self.debounce_ms = debounce_ms

        self._rows: list[_BlockRow] = []
        self._pending_timers: dict[str, str] = {}
        self._inflight_threads: list[threading.Thread] = []
        self._lock = threading.Lock()
        self._ui_queue: queue.SimpleQueue[Callable[[], None]] = queue.SimpleQueue()
        self._poll_timer: str | None = None
        self._destroyed = False

        toolbar = ttk.Frame(self)
        toolbar.pack(fill="x", pady=(0, 6))
        ttk.Label(toolbar, text="Nội dung", font=("Segoe UI", 10, "bold")).pack(side="left")
        for btype, label in SUPPORTED_BLOCK_TYPES:
            ttk.Button(
                toolbar,
                text=f"+ {label}",
                command=lambda bt=btype: self.add_block(bt),
            ).pack(side="right", padx=(2, 0))

        self._list_frame = ttk.Frame(self)
        self._list_frame.pack(fill="both", expand=True)

        self.bind("<Destroy>", self._on_destroy)
        self._schedule_queue_poll()
        if initial_blocks is not None:
            self.load_template_blocks(initial_blocks)
        else:
            self.reload()

    def _on_destroy(self, event: tk.Event) -> None:
        if event.widget is self:
            self._destroyed = True
            if self._poll_timer:
                with contextlib.suppress(tk.TclError):
                    self.after_cancel(self._poll_timer)
                self._poll_timer = None

    def _schedule_queue_poll(self) -> None:
        if self._destroyed:
            return
        self._drain_ui_queue()
        with contextlib.suppress(tk.TclError):
            self._poll_timer = self.after(30, self._schedule_queue_poll)

    def _drain_ui_queue(self) -> None:
        while not self._ui_queue.empty():
            try:
                fn = self._ui_queue.get_nowait()
            except queue.Empty:
                break
            if not self._destroyed:
                fn()

    def _report_status(self, message: str) -> None:
        if self._destroyed:
            return
        if self.on_status_change is not None:
            self.on_status_change(message)

    def _safe_after(self, fn: Callable[[], None]) -> None:
        if not self._destroyed:
            self._ui_queue.put(fn)

    def _run_async(self, work: Callable[[], Any], on_done: Callable[[Any], None] | None = None) -> None:
        """Chạy lưu DB ngoài luồng UI; cập nhật widget qua `widget.after(0, ...)`."""
        self._report_status("Đang lưu…")

        def runner() -> None:
            try:
                result = work()
            except TaskWorkspaceError as exc:
                self._safe_after(lambda msg=f"Lỗi lưu: {exc}": self._report_status(msg))
                return
            except NotImplementedError as exc:
                self._safe_after(lambda msg=f"Chưa hỗ trợ lưu block ({exc})": self._report_status(msg))
                return
            except Exception:
                self._safe_after(lambda: self._report_status("Lỗi lưu nội dung."))
                return

            def finish() -> None:
                self._report_status("Đã lưu")
                if on_done is not None:
                    on_done(result)

            self._safe_after(finish)

        t = threading.Thread(target=runner, daemon=True)
        with self._lock:
            self._inflight_threads = [th for th in self._inflight_threads if th.is_alive()]
            self._inflight_threads.append(t)
        t.start()

    def flush_saves(self, timeout: float = 2.0) -> None:
        """Đẩy các debounce timer đang chờ và đợi luồng lưu hoàn tất (phục vụ test/đóng cửa sổ)."""
        pending_ids = list(self._pending_timers.keys())
        for bid in pending_ids:
            timer_id = self._pending_timers.pop(bid, None)
            if timer_id:
                with contextlib.suppress(tk.TclError):
                    self.after_cancel(timer_id)
            row = self._find_row(bid)
            if row is not None:
                self._persist_block_content(row)
        with self._lock:
            threads = list(self._inflight_threads)
        for th in threads:
            th.join(timeout=timeout)
        self._drain_ui_queue()

    def reload(self) -> None:
        """Nạp danh sách block từ `ctx.services.blocks` hoặc tạo một block trống mặc định."""
        blocks: list[PageBlock] = []
        if not self.local_only and self.ctx is not None and self.page_id:
            try:
                blocks = list(self.ctx.services.blocks.list_blocks(self.page_id))
            except (NotImplementedError, TaskWorkspaceError):
                blocks = []
        if not blocks:
            blocks = [
                PageBlock(
                    id=new_id(),
                    page_id=self.page_id or "",
                    block_type=BlockType.PARAGRAPH.value,
                    content={"text": ""},
                    position=1000.0,
                )
            ]
        self._rows = [_BlockRow(b) for b in blocks]
        self._render_rows()

    def load_template_blocks(self, raw_blocks: list[dict[str, Any]]) -> None:
        """Nạp cấu trúc `template_blocks` dạng JSON (`docs/data-contract.md` §4)."""
        flat: list[PageBlock] = []
        pos = 100.0

        def walk(items: list[dict[str, Any]], parent_id: str | None) -> None:
            nonlocal pos
            for item in items:
                bid = str(item.get("id") or new_id())
                block = PageBlock(
                    id=bid,
                    page_id=self.page_id or "",
                    block_type=str(item.get("block_type") or BlockType.PARAGRAPH.value),
                    content=dict(item.get("content") or {"text": ""}),
                    position=pos,
                    parent_block_id=parent_id,
                )
                pos += 100.0
                flat.append(block)
                children = item.get("children") or []
                if isinstance(children, list) and children:
                    walk(children, bid)

        walk(raw_blocks, None)
        if not flat:
            flat = [
                PageBlock(
                    id=new_id(),
                    page_id=self.page_id or "",
                    block_type=BlockType.PARAGRAPH.value,
                    content={"text": ""},
                    position=100.0,
                )
            ]
        self._rows = [_BlockRow(b) for b in flat]
        self._render_rows()

    def get_template_blocks(self) -> list[dict[str, Any]]:
        """Xuất cây block theo định dạng `database_templates.template_blocks`."""
        nodes: dict[str, dict[str, Any]] = {}
        roots: list[dict[str, Any]] = []
        for row in self._rows:
            b = row.block
            node: dict[str, Any] = {
                "block_type": b.block_type,
                "content": dict(b.content),
            }
            if b.block_type == BlockType.TOGGLE.value:
                node["children"] = []
            nodes[b.id] = node
        for row in self._rows:
            b = row.block
            node = nodes[b.id]
            parent = nodes.get(b.parent_block_id) if b.parent_block_id else None
            if parent is not None:
                parent.setdefault("children", []).append(node)
            else:
                roots.append(node)
        return roots

    def get_blocks(self) -> list[PageBlock]:
        """Trả về bản sao danh sách `PageBlock` hiện có trong editor."""
        return [row.block for row in self._rows]

    def _find_row(self, block_id: str) -> _BlockRow | None:
        return next((r for r in self._rows if r.block.id == block_id), None)

    def _find_index(self, block_id: str) -> int:
        for idx, row in enumerate(self._rows):
            if row.block.id == block_id:
                return idx
        return -1

    def _is_hidden_by_toggle(self, index: int) -> bool:
        parent_id = self._rows[index].block.parent_block_id
        if not parent_id:
            return False
        parent_row = self._find_row(parent_id)
        return bool(parent_row and parent_row.collapsed)

    def _render_rows(self, focus_block_id: str | None = None) -> None:
        for child in self._list_frame.winfo_children():
            child.destroy()

        for idx, row in enumerate(self._rows):
            if self._is_hidden_by_toggle(idx):
                continue
            b = row.block
            indent = 24 if b.parent_block_id else 0
            container = ttk.Frame(self._list_frame)
            container.pack(fill="x", padx=(indent, 0), pady=2)
            row.frame = container

            # Tiền tố theo loại block
            if b.block_type == BlockType.TO_DO.value:
                cvar = tk.BooleanVar(value=bool(b.content.get("checked", False)))
                row.check_var = cvar
                ttk.Checkbutton(
                    container,
                    variable=cvar,
                    command=lambda bid=b.id: self._on_todo_checkbox_clicked(bid),
                ).pack(side="left")
            elif b.block_type == BlockType.BULLETED_LIST.value:
                ttk.Label(container, text="•", width=2).pack(side="left")
            elif b.block_type == BlockType.TOGGLE.value:
                arrow = "▸" if row.collapsed else "▾"
                ttk.Button(
                    container,
                    text=arrow,
                    width=2,
                    command=lambda bid=b.id: self._toggle_collapse(bid),
                ).pack(side="left")
            else:
                tag = {
                    BlockType.HEADING_1.value: "H1",
                    BlockType.HEADING_2.value: "H2",
                    BlockType.HEADING_3.value: "H3",
                }.get(b.block_type, "¶")
                ttk.Label(container, text=tag, style="Muted.TLabel", width=3).pack(side="left")

            tvar = tk.StringVar(value=str(b.content.get("text", "")))
            row.text_var = tvar
            font = _BLOCK_FONTS.get(b.block_type, ("Segoe UI", 10))
            entry = tk.Entry(
                container,
                textvariable=tvar,
                font=font,
                relief="flat",
                bg="#FFFFFF",
                fg="#6E7781" if (b.block_type == BlockType.TO_DO.value and b.content.get("checked")) else "#1F2328",
                highlightthickness=1,
                highlightbackground="#E3E2E0",
                highlightcolor="#0969DA",
            )
            entry.pack(side="left", fill="x", expand=True, padx=(4, 4))
            row.entry = entry

            type_combo = ttk.Combobox(
                container,
                values=[lbl for _, lbl in SUPPORTED_BLOCK_TYPES],
                state="readonly",
                width=11,
            )
            type_combo.set(_BLOCK_LABELS.get(b.block_type, "Text"))
            type_combo.pack(side="right")
            type_combo.bind(
                "<<ComboboxSelected>>",
                lambda _e, bid=b.id, cb=type_combo: self._on_type_selected(bid, cb.get()),
            )

            entry.bind("<KeyRelease>", lambda _e, bid=b.id: self._on_text_edited(bid))
            entry.bind("<Return>", lambda e, bid=b.id: self._on_enter(bid, e))
            entry.bind("<BackSpace>", lambda e, bid=b.id: self._on_backspace(bid, e))
            entry.bind("<Tab>", lambda e, bid=b.id: self._on_tab(bid, e))
            entry.bind("<Shift-Tab>", lambda e, bid=b.id: self._on_shift_tab(bid, e))

            if focus_block_id == b.id:
                entry.focus_set()
                entry.icursor("end")

    def _notify_local_change(self) -> None:
        if self.on_blocks_change is not None:
            self.on_blocks_change(self.get_template_blocks())

    def _on_type_selected(self, block_id: str, label: str) -> None:
        btype = next((k for k, lbl in SUPPORTED_BLOCK_TYPES if lbl == label), BlockType.PARAGRAPH.value)
        self.convert_block_type(block_id, btype)

    def convert_block_type(self, block_id: str, new_type: str, new_text: str | None = None) -> None:
        """Đổi loại khối và lưu thay đổi."""
        row = self._find_row(block_id)
        if row is None:
            return
        row.block.block_type = new_type
        content = dict(row.block.content)
        if new_text is not None:
            content["text"] = new_text
        if new_type == BlockType.TO_DO.value:
            content.setdefault("checked", False)
        row.block.content = content
        self._render_rows(focus_block_id=block_id)
        self._notify_local_change()
        if not self.local_only and self.ctx is not None and self.page_id:
            # Nếu đổi loại khối, cập nhật nội dung hoặc tạo lại nếu backend yêu cầu
            self._persist_block_content(row)

    def _on_text_edited(self, block_id: str) -> None:
        row = self._find_row(block_id)
        if row is None or row.text_var is None:
            return
        text = row.text_var.get()
        shortcut = detect_block_shortcut(text, row.block.block_type)
        if shortcut is not None:
            new_type, rest = shortcut
            self.convert_block_type(block_id, new_type, rest)
            return

        if text == row.block.content.get("text", ""):
            return
        row.block.content = {**row.block.content, "text": text}
        self._notify_local_change()
        self._schedule_save(block_id)

    def _schedule_save(self, block_id: str) -> None:
        if self.local_only:
            return
        old_timer = self._pending_timers.pop(block_id, None)
        if old_timer:
            with contextlib.suppress(tk.TclError):
                self.after_cancel(old_timer)
        self._pending_timers[block_id] = self.after(
            self.debounce_ms,
            lambda bid=block_id: self._flush_single_block(bid),
        )

    def _flush_single_block(self, block_id: str) -> None:
        self._pending_timers.pop(block_id, None)
        row = self._find_row(block_id)
        if row is not None:
            self._persist_block_content(row)

    def _persist_block_content(self, row: _BlockRow) -> None:
        if self.local_only or self.ctx is None:
            return
        bid = row.block.id
        content = dict(row.block.content)
        blocks_svc = self.ctx.services.blocks
        self._run_async(lambda: blocks_svc.update_block(bid, content))

    def _on_todo_checkbox_clicked(self, block_id: str) -> None:
        row = self._find_row(block_id)
        if row is None or row.block.block_type != BlockType.TO_DO.value or row.check_var is None:
            return
        checked = bool(row.check_var.get())
        row.block.content = {**row.block.content, "checked": checked}
        self._render_rows()
        self._notify_local_change()
        self._persist_block_content(row)

    def toggle_todo(self, block_id: str) -> None:
        """Đảo trạng thái tick/untick của To-do block và lưu ngay."""
        row = self._find_row(block_id)
        if row is None or row.block.block_type != BlockType.TO_DO.value:
            return
        checked = not bool(row.block.content.get("checked"))
        row.block.content = {**row.block.content, "checked": checked}
        self._render_rows()
        self._notify_local_change()
        self._persist_block_content(row)

    def _toggle_collapse(self, block_id: str) -> None:
        row = self._find_row(block_id)
        if row is None:
            return
        row.collapsed = not row.collapsed
        self._render_rows()

    def _on_enter(self, block_id: str, _event: object = None) -> str:
        idx = self._find_index(block_id)
        if idx < 0:
            return "break"
        current = self._rows[idx].block
        next_type = (
            current.block_type
            if current.block_type in (BlockType.TO_DO.value, BlockType.BULLETED_LIST.value)
            else BlockType.PARAGRAPH.value
        )
        self.add_block(next_type, after_block_id=block_id, parent_block_id=current.parent_block_id)
        return "break"

    def add_block(
        self,
        block_type: str = BlockType.PARAGRAPH.value,
        text: str = "",
        after_block_id: str | None = None,
        parent_block_id: str | None = None,
    ) -> PageBlock:
        """Thêm một khối mới sau `after_block_id` (hoặc cuối danh sách) và focus vào khối đó."""
        content: dict[str, Any] = {"text": text}
        if block_type == BlockType.TO_DO.value:
            content["checked"] = False
        new_block = PageBlock(
            id=new_id(),
            page_id=self.page_id or "",
            block_type=block_type,
            content=content,
            position=(len(self._rows) + 1) * 100.0,
            parent_block_id=parent_block_id,
        )
        row = _BlockRow(new_block)
        if after_block_id:
            idx = self._find_index(after_block_id)
            if idx >= 0:
                self._rows.insert(idx + 1, row)
            else:
                self._rows.append(row)
        else:
            self._rows.append(row)

        self._render_rows(focus_block_id=new_block.id)
        self._notify_local_change()

        if not self.local_only and self.ctx is not None and self.page_id:
            blocks_svc = self.ctx.services.blocks
            pid = self.page_id

            def create_remote() -> PageBlock:
                return blocks_svc.add_block(
                    pid, block_type, dict(content), parent_block_id=parent_block_id, after_block_id=after_block_id
                )

            def sync_id(created: PageBlock) -> None:
                if created is not None and getattr(created, "id", None):
                    row.block.id = created.id

            self._run_async(create_remote, on_done=sync_id)
        return new_block

    def _on_backspace(self, block_id: str, _event: object = None) -> str | None:
        row = self._find_row(block_id)
        if row is None or row.text_var is None:
            return None
        if row.text_var.get() != "":
            return None
        self.delete_block(block_id)
        return "break"

    def delete_block(self, block_id: str) -> bool:
        """Xoá khối (nếu chỉ còn 1 khối thì xoá trắng thành Paragraph)."""
        idx = self._find_index(block_id)
        if idx < 0:
            return False
        if len(self._rows) == 1:
            row = self._rows[0]
            row.block.block_type = BlockType.PARAGRAPH.value
            row.block.content = {"text": ""}
            row.block.parent_block_id = None
            self._render_rows(focus_block_id=row.block.id)
            self._notify_local_change()
            self._persist_block_content(row)
            return True

        self._pending_timers.pop(block_id, None)
        removed = self._rows.pop(idx)
        # Bỏ liên kết con nếu xoá toggle
        for child_row in self._rows:
            if child_row.block.parent_block_id == removed.block.id:
                child_row.block.parent_block_id = None

        focus_idx = max(0, idx - 1)
        self._render_rows(focus_block_id=self._rows[focus_idx].block.id)
        self._notify_local_change()
        if not self.local_only and self.ctx is not None:
            blocks_svc = self.ctx.services.blocks
            self._run_async(lambda bid=removed.block.id: blocks_svc.delete_block(bid))
        return True

    def _on_tab(self, block_id: str, _event: object = None) -> str:
        self.indent_into_toggle(block_id)
        return "break"

    def _on_shift_tab(self, block_id: str, _event: object = None) -> str:
        self.outdent_block(block_id)
        return "break"

    def indent_into_toggle(self, block_id: str) -> bool:
        """Thụt lề khối hiện tại vào khối Toggle đứng gần nhất phía trên."""
        idx = self._find_index(block_id)
        if idx <= 0:
            return False
        target_toggle: PageBlock | None = None
        for i in range(idx - 1, -1, -1):
            candidate = self._rows[i].block
            if candidate.block_type == BlockType.TOGGLE.value:
                target_toggle = candidate
                break
        if target_toggle is None or target_toggle.id == block_id:
            return False
        self._rows[idx].block.parent_block_id = target_toggle.id
        self._render_rows(focus_block_id=block_id)
        self._notify_local_change()
        return True

    def outdent_block(self, block_id: str) -> bool:
        """Đưa khối con ra khỏi Toggle."""
        row = self._find_row(block_id)
        if row is None or not row.block.parent_block_id:
            return False
        row.block.parent_block_id = None
        self._render_rows(focus_block_id=block_id)
        self._notify_local_change()
        return True
