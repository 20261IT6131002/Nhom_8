"""CRUD Database / Page / Page Blocks — chủ sở hữu: TV-04 (API-01, UC-01.2).

Sau mỗi thao tác ghi thành công, service phát hook (`services/hooks.py`) để TV-05 xử lý Rollup/Automation.
"""

from __future__ import annotations

from ..models import DatabaseDef, Page, PageBlock, PageWithValues
from ..repositories import BlockRepository, DatabaseRepository, PageRepository, PropertyRepository
from ..utils.event_bus import EventBus
from .session import SessionManager


class DatabaseService:
    def __init__(self, databases: DatabaseRepository, properties: PropertyRepository, session: SessionManager) -> None:
        self._databases, self._properties, self._session = databases, properties, session

    def list_databases(self, workspace_id: str) -> list[DatabaseDef]:
        raise NotImplementedError("API-01")

    def create_database(self, workspace_id: str, name: str, id_prefix: str = "TASK") -> DatabaseDef:
        """Tạo Database + thuộc tính Title gốc (không xoá được) + vài cột mặc định trong một transaction."""
        raise NotImplementedError("API-01")

    def rename_database(self, database_id: str, name: str) -> DatabaseDef:
        raise NotImplementedError("API-01")

    def delete_database(self, database_id: str) -> None:
        """Xoá mềm (đưa vào thùng rác)."""
        raise NotImplementedError("API-01")

    def restore_database(self, database_id: str) -> DatabaseDef:
        raise NotImplementedError("API-01")


class PageService:
    def __init__(self, pages: PageRepository, hooks: EventBus, session: SessionManager) -> None:
        self._pages, self._hooks, self._session = pages, hooks, session

    def get_page(self, page_id: str) -> PageWithValues:
        raise NotImplementedError("API-01")

    def create_page(
        self,
        database_id: str,
        title: str = "",
        values: dict[str, dict] | None = None,
        parent_page_id: str | None = None,
        template_id: str | None = None,
    ) -> Page:
        """Tạo Task. Phát `Hooks.PAGE_ADDED`. `template_id` do TV-05 (ENG-04) cung cấp phần sao chép mẫu."""
        raise NotImplementedError("API-01")

    def update_title(self, page_id: str, title: str) -> Page:
        raise NotImplementedError("API-01")

    def set_property_value(self, page_id: str, property_id: str, value: dict) -> PageWithValues:
        """Ghi giá trị một thuộc tính. Phát `Hooks.PROPERTY_EDITED` (kèm giá trị cũ);
        nếu là Date thì phát thêm `Hooks.DATES_CHANGED`."""
        raise NotImplementedError("API-01")

    def move_page(self, page_id: str, before_page_id: str | None) -> None:
        raise NotImplementedError("API-01")

    def delete_page(self, page_id: str) -> None:
        raise NotImplementedError("API-01")


class BlockService:
    def __init__(self, blocks: BlockRepository) -> None:
        self._blocks = blocks

    def list_blocks(self, page_id: str) -> list[PageBlock]:
        raise NotImplementedError("API-01")

    def add_block(
        self, page_id: str, block_type: str, content: dict, parent_block_id: str | None = None, after_block_id=None
    ) -> PageBlock:
        raise NotImplementedError("API-01")

    def update_block(self, block_id: str, content: dict) -> PageBlock:
        """Auto-save từng thao tác (US-01.2)."""
        raise NotImplementedError("API-01")

    def delete_block(self, block_id: str) -> None:
        raise NotImplementedError("API-01")
