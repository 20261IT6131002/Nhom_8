"""Unit & GUI tests cho CMP-02 (PeekWindow 3 chế độ & BlockEditor)."""

from __future__ import annotations

import os
import tkinter as tk
from types import SimpleNamespace
from typing import Any

import pytest

from task_workspace.bootstrap import build_container
from task_workspace.config import load_config
from task_workspace.exceptions import ValidationError
from task_workspace.models import OpenMode, Page, PageBlock, PageWithValues, PropertyDefinition
from task_workspace.ui.context import UIContext
from task_workspace.ui.events import EventBus, Events


def _new_tk_root() -> tk.Tk:
    if os.name != "nt" and not os.environ.get("DISPLAY"):
        pytest.skip("Không có màn hình để chạy Tk")
    try:
        root = tk.Tk()
        root.withdraw()
        return root
    except tk.TclError as exc:  # pragma: no cover
        pytest.skip(f"Tk không khả dụng: {exc}")


class _FakePageService:
    def __init__(self, page: Page, values: dict[str, dict[str, Any]]) -> None:
        self.page = page
        self.values = dict(values)
        self.saved_properties: list[tuple[str, str, dict[str, Any]]] = []
        self.saved_titles: list[tuple[str, str]] = []

    def get_page(self, page_id: str) -> PageWithValues:
        assert page_id == self.page.id
        return PageWithValues(page=self.page, values=dict(self.values))

    def update_title(self, page_id: str, title: str) -> Page:
        self.page.title = title
        self.saved_titles.append((page_id, title))
        return self.page

    def set_property_value(self, page_id: str, property_id: str, value: dict[str, Any]) -> PageWithValues:
        if property_id == "p-invalid":
            raise ValidationError("Lỗi giả lập khi lưu thuộc tính.", property_id)
        self.values[property_id] = dict(value)
        self.saved_properties.append((page_id, property_id, dict(value)))
        return PageWithValues(page=self.page, values=dict(self.values))


class _FakeBlockService:
    def __init__(self, blocks: list[PageBlock] | None = None) -> None:
        self.blocks: list[PageBlock] = list(blocks or [])
        self.updated: list[tuple[str, dict[str, Any]]] = []
        self.deleted: list[str] = []

    def list_blocks(self, page_id: str) -> list[PageBlock]:
        return [b for b in self.blocks if b.page_id == page_id]

    def add_block(
        self,
        page_id: str,
        block_type: str,
        content: dict[str, Any],
        parent_block_id: str | None = None,
        after_block_id: str | None = None,
    ) -> PageBlock:
        blk = PageBlock(
            id=f"blk-{len(self.blocks) + 1}",
            page_id=page_id,
            block_type=block_type,
            content=dict(content),
            position=(len(self.blocks) + 1) * 100.0,
            parent_block_id=parent_block_id,
        )
        self.blocks.append(blk)
        return blk

    def update_block(self, block_id: str, content: dict[str, Any]) -> PageBlock:
        self.updated.append((block_id, dict(content)))
        for b in self.blocks:
            if b.id == block_id:
                b.content = dict(content)
                return b
        return PageBlock(id=block_id, page_id="", block_type="paragraph", content=dict(content))

    def delete_block(self, block_id: str) -> None:
        self.deleted.append(block_id)
        self.blocks = [b for b in self.blocks if b.id != block_id]


class _FakeSchemaService:
    def __init__(self, props: list[PropertyDefinition]) -> None:
        self.props = list(props)

    def list_properties(self, database_id: str) -> list[PropertyDefinition]:
        return [p for p in self.props if p.database_id == database_id]


def test_cmp02_block_shortcuts():
    from task_workspace.ui.components.block_editor import detect_block_shortcut

    assert detect_block_shortcut("[] ", "paragraph") == ("to_do", "")
    assert detect_block_shortcut("[] Việc cần làm", "paragraph") == ("to_do", "Việc cần làm")
    assert detect_block_shortcut("- Mục 1", "paragraph") == ("bulleted_list", "Mục 1")
    assert detect_block_shortcut("## Tiêu đề 2", "paragraph") == ("heading_2", "Tiêu đề 2")
    assert detect_block_shortcut("> Toggle", "paragraph") == ("toggle", "Toggle")
    assert detect_block_shortcut("[] ", "to_do") is None


@pytest.mark.gui
def test_cmp02_peek_window_modes_autosave_and_block_editor():
    from task_workspace.ui.components.peek_window import PeekWindow

    root = _new_tk_root()
    try:
        page = Page(
            id="pg-1",
            workspace_id="ws-1",
            created_by="u-me",
            database_id="db-tasks",
            title="Task ban đầu",
            task_code="TASK-7",
        )
        props = [
            PropertyDefinition("p-title", "db-tasks", "Tên", "title", "title", is_system=True, position=0),
            PropertyDefinition("p-person", "db-tasks", "Assignee", "assignee", "person", position=1),
            PropertyDefinition("p-due", "db-tasks", "Due Date", "due_date", "date", position=2),
        ]
        fake_pages = _FakePageService(page, {})
        fake_blocks = _FakeBlockService(
            [PageBlock(id="b1", page_id="pg-1", block_type="paragraph", content={"text": ""}, position=100.0)]
        )
        fake_schema = _FakeSchemaService(props)

        base_container = build_container(load_config(env_file=None, environ={}))
        fake_services = SimpleNamespace(
            pages=fake_pages,
            blocks=fake_blocks,
            schema=fake_schema,
            session=base_container.session,
            filters=base_container.filters,
        )
        bus = EventBus()
        updated_pages: list[str] = []
        bus.subscribe(Events.PAGE_UPDATED, lambda page_id: updated_pages.append(page_id))

        ctx = UIContext(services=fake_services, bus=bus)  # type: ignore[arg-type]
        peek = PeekWindow(root, ctx, "pg-1", mode=OpenMode.SIDE_PEEK, debounce_ms=10)
        peek.pack(fill="both", expand=True)

        assert peek.mode is OpenMode.SIDE_PEEK
        peek.set_mode(OpenMode.CENTER_PEEK)
        assert peek.mode is OpenMode.CENTER_PEEK
        peek.set_mode(OpenMode.FULL_PAGE)
        assert peek.mode is OpenMode.FULL_PAGE

        peek._cells["p-person"].select_user("u-me")
        peek.flush_saves()
        root.update()
        assert fake_pages.saved_properties[-1] == ("pg-1", "p-person", {"user_id": "u-me"})
        assert "pg-1" in updated_pages

        ed = peek.block_editor
        ed._rows[0].text_var.set("[] Kiểm tra auto-save")  # type: ignore[union-attr]
        ed._on_text_edited("b1")
        assert ed._rows[0].block.block_type == "to_do"
        ed.toggle_todo("b1")
        ed.flush_saves()
        root.update()
        assert any(c.get("checked") is True for _, c in fake_blocks.updated)

        tg = ed.add_block("toggle", "Nhóm chi tiết")
        sub = ed.add_block("paragraph", "Nội dung con", after_block_id=tg.id)
        assert ed.indent_into_toggle(sub.id) is True
        assert sub.parent_block_id == tg.id
        ed.flush_saves()
        root.update()
    finally:
        root.destroy()
