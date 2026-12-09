"""CRUD Database / Page / Page Blocks — chủ sở hữu: TV-04 (API-01, UC-01.2).

Sau mỗi thao tác ghi thành công, service phát hook (`services/hooks.py`) để TV-05 xử lý Rollup/Automation.
"""

from __future__ import annotations

import re

from ..exceptions import NotFoundError, ValidationError
from ..models import (
    BlockType,
    DatabaseDef,
    Page,
    PageBlock,
    PageWithValues,
    PropertyDefinition,
)
from ..repositories import BlockRepository, DatabaseRepository, PageRepository, PropertyRepository
from ..utils.event_bus import EventBus
from ..utils.ids import new_id
from .hooks import Hooks
from .session import SessionManager


class DatabaseService:
    def __init__(self, databases: DatabaseRepository, properties: PropertyRepository, session: SessionManager) -> None:
        self._databases, self._properties, self._session = databases, properties, session

    def list_databases(self, workspace_id: str) -> list[DatabaseDef]:
        if not workspace_id:
            raise ValidationError("Workspace ID không được để trống.", "workspace_id")
        return self._databases.list_by_workspace(workspace_id)

    def create_database(self, workspace_id: str, name: str, id_prefix: str = "TASK") -> DatabaseDef:
        """Tạo Database + thuộc tính Title gốc (không xoá được) + vài cột mặc định trong một transaction."""
        name = " ".join(name.split()) if isinstance(name, str) else ""
        prefix = id_prefix.strip().upper() if isinstance(id_prefix, str) else ""
        if not name or len(name) > 200:
            raise ValidationError("Tên Database phải có từ 1 đến 200 ký tự.", "name")
        if not re.fullmatch(r"[A-Z0-9_-]{1,20}", prefix):
            raise ValidationError("Tiền tố ID chỉ nhận chữ in hoa, số, _ hoặc - (tối đa 20 ký tự).", "id_prefix")
        user = self._session.require_user()
        database_id = new_id()
        database = DatabaseDef(
            id=database_id, workspace_id=workspace_id, name=name, created_by=user.id, id_prefix=prefix
        )
        initial = [
            ("Name", "name", "title", {"title": True}, True),
            ("Status", "status", "status", {
                "groups": {
                    "todo": [{"id": "st_todo", "label": "Chưa làm", "color": "default"}],
                    "in_progress": [{"id": "st_doing", "label": "Đang làm", "color": "blue"}],
                    "complete": [{"id": "st_done", "label": "Hoàn thành", "color": "green"}],
                }
            }, False),
            ("Priority", "priority", "select", {
                "options": [
                    {"id": "pri_high", "label": "High", "color": "red"},
                    {"id": "pri_medium", "label": "Medium", "color": "yellow"},
                    {"id": "pri_low", "label": "Low", "color": "gray"},
                ]
            }, False),
            ("Assignee", "assignee", "person", {}, False),
            ("Due Date", "due_date", "date", {"include_time": False, "allow_end_date": True}, False),
        ]
        properties = [
            PropertyDefinition(
                id=new_id(), database_id=database_id, name=label, slug=slug, type=kind,
                is_system=kind == "title", is_required=required, position=position, config=config,
            )
            for position, (label, slug, kind, config, required) in enumerate(initial)
        ]
        return self._databases.insert(database, properties)

    def rename_database(self, database_id: str, name: str) -> DatabaseDef:
        name = " ".join(name.split()) if isinstance(name, str) else ""
        if not name or len(name) > 200:
            raise ValidationError("Tên Database phải có từ 1 đến 200 ký tự.", "name")
        return self._databases.update(database_id, name=name)

    def delete_database(self, database_id: str) -> None:
        """Xoá mềm (đưa vào thùng rác)."""
        self._databases.set_deleted(database_id, True)

    def restore_database(self, database_id: str) -> DatabaseDef:
        self._databases.set_deleted(database_id, False)
        database = self._databases.get(database_id)
        if database is None:
            raise NotFoundError("Không tìm thấy Database.")
        return database


class PageService:
    def __init__(self, pages: PageRepository, hooks: EventBus, session: SessionManager) -> None:
        self._pages, self._hooks, self._session = pages, hooks, session

    def get_page(self, page_id: str) -> PageWithValues:
        return self._pages.get_with_values(page_id)

    def list_pages(self, database_id: str) -> list[Page]:
        """List active Tasks in fractional-index display order."""
        return self._pages.list_by_database(database_id)

    def list_sub_items(self, parent_page_id: str) -> list[Page]:
        """List active direct children of a Task."""
        return self._pages.list_children(parent_page_id)

    def create_page(
        self,
        database_id: str,
        title: str = "",
        values: dict[str, dict] | None = None,
        parent_page_id: str | None = None,
        template_id: str | None = None,
    ) -> Page:
        """Tạo Task. Phát `Hooks.PAGE_ADDED`. `template_id` do TV-05 (ENG-04) cung cấp phần sao chép mẫu."""
        user = self._session.require_user()
        if not isinstance(title, str) or len(title) > 500:
            raise ValidationError("Tiêu đề phải là văn bản tối đa 500 ký tự.", "title")
        context = self._pages.database_context(database_id)
        if parent_page_id:
            parent = self._pages.get(parent_page_id)
            if parent is None:
                raise NotFoundError("Không tìm thấy Task cha.")
            if parent.database_id != database_id:
                raise ValidationError("Task cha phải thuộc cùng Database.", "parent_page_id")
        page = Page(
            id=new_id(), workspace_id=context["workspace_id"], database_id=database_id,
            parent_page_id=parent_page_id, page_kind="record", title=title, created_by=user.id,
        )
        saved = self._pages.insert(page, values or {})
        self._hooks.publish(Hooks.PAGE_ADDED, page=saved, depth=0, template_id=template_id)
        return saved

    def update_title(self, page_id: str, title: str) -> Page:
        if not isinstance(title, str) or len(title) > 500:
            raise ValidationError("Tiêu đề phải là văn bản tối đa 500 ký tự.", "title")
        self._session.require_user()
        return self._pages.update(page_id, title=title)

    def set_property_value(self, page_id: str, property_id: str, value: dict) -> PageWithValues:
        """Ghi giá trị một thuộc tính. Phát `Hooks.PROPERTY_EDITED` (kèm giá trị cũ);
        nếu là Date thì phát thêm `Hooks.DATES_CHANGED`."""
        self._session.require_user()
        old, new, kind, database_id = self._pages.set_property_value(page_id, property_id, value)
        self._hooks.publish(
            Hooks.PROPERTY_EDITED, page_id=page_id, database_id=database_id,
            property_id=property_id, old=old, new=new, depth=0,
        )
        if kind == "date":
            self._hooks.publish(Hooks.DATES_CHANGED, page_id=page_id, database_id=database_id, old=old, new=new)
        return self._pages.get_with_values(page_id)

    def move_page(self, page_id: str, before_page_id: str | None) -> None:
        siblings = self._pages.siblings(page_id)
        current = next((item for item in siblings if item.id == page_id), None)
        if current is None:
            raise NotFoundError("Không tìm thấy Task.")
        ordered = [item for item in siblings if item.id != page_id]
        if before_page_id is None:
            index = len(ordered)
        else:
            index = next((i for i, item in enumerate(ordered) if item.id == before_page_id), -1)
            if index < 0:
                raise ValidationError("Task đích phải là một Task cùng cấp.", "before_page_id")
        previous = ordered[index - 1].sort_order if index > 0 else None
        following = ordered[index].sort_order if index < len(ordered) else None
        if previous is None:
            position = (following if following is not None else 1000.0) - 1000.0
        elif following is None:
            position = previous + 1000.0
        else:
            position = (previous + following) / 2
        if previous is not None and following is not None and following - previous < 0.00001:
            ordered.insert(index, current)
            for ordinal, sibling in enumerate(ordered, 1):
                self._pages.move(sibling.id, ordinal * 1000.0)
            return
        self._pages.move(page_id, position)

    def delete_page(self, page_id: str) -> None:
        page = self._pages.get(page_id)
        if page is None:
            raise NotFoundError("Không tìm thấy Task.")
        self._pages.set_deleted(page_id, True)
        self._hooks.publish(Hooks.PAGE_DELETED, page_id=page_id, database_id=page.database_id)


class BlockService:
    def __init__(self, blocks: BlockRepository) -> None:
        self._blocks = blocks

    def list_blocks(self, page_id: str) -> list[PageBlock]:
        return self._blocks.list_by_page(page_id)

    def add_block(
        self,
        page_id: str,
        block_type: str,
        content: dict,
        parent_block_id: str | None = None,
        after_block_id: str | None = None,
    ) -> PageBlock:
        self._blocks.require_active_page(page_id)
        if block_type not in {item.value for item in BlockType}:
            raise ValidationError("Loại Block không hợp lệ.", "block_type")
        if not isinstance(content, dict):
            raise ValidationError("Nội dung Block phải là object JSON.", "content")
        siblings = self._blocks.list_siblings(page_id, parent_block_id)
        if after_block_id is not None:
            index = next((i for i, block in enumerate(siblings) if block.id == after_block_id), -1)
            if index < 0:
                raise ValidationError("Block trước phải thuộc cùng Task và cùng nhánh.", "after_block_id")
            left = siblings[index].position
            right = siblings[index + 1].position if index + 1 < len(siblings) else None
        else:
            left = siblings[-1].position if siblings else None
            right = None
        if left is None and right is None:
            position = 1000.0
        elif left is None:
            position = right - 1000.0
        elif right is None:
            position = left + 1000.0
        else:
            position = (left + right) / 2
        return self._blocks.insert(PageBlock(
            id=new_id(), page_id=page_id, block_type=block_type, content=content,
            position=position, parent_block_id=parent_block_id,
        ))

    def update_block(self, block_id: str, content: dict) -> PageBlock:
        """Auto-save từng thao tác (US-01.2)."""
        if not isinstance(content, dict):
            raise ValidationError("Nội dung Block phải là object JSON.", "content")
        return self._blocks.update(block_id, content=content)

    def delete_block(self, block_id: str) -> None:
        self._blocks.delete(block_id)

    def move_block(self, block_id: str, after_block_id: str | None) -> PageBlock:
        """Reorder a Block among siblings without rewriting its content."""
        return self._blocks.move_after(block_id, after_block_id)
