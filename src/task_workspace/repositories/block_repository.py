"""Bảng `page_blocks` (nội dung thân trang) — chủ sở hữu: TV-04 (API-01)."""

from __future__ import annotations

import json
from typing import Any

from ..exceptions import NotFoundError, ValidationError
from ..models import Page, PageBlock
from .base import BaseRepository


class BlockRepository(BaseRepository):
    def get(self, block_id: str) -> PageBlock | None:
        row = self._run(lambda: self._db.fetch_one("SELECT * FROM page_blocks WHERE id = %s", (block_id,)))
        return PageBlock.from_row(row) if row else None

    def require_active_page(self, page_id: str) -> Page:
        row = self._run(lambda: self._db.fetch_one(
            "SELECT * FROM pages WHERE id = %s AND is_deleted = 0", (page_id,)
        ))
        if not row:
            raise NotFoundError("Không tìm thấy Task.")
        return Page.from_row(row)

    def list_siblings(self, page_id: str, parent_block_id: str | None) -> list[PageBlock]:
        rows = self._run(lambda: self._db.fetch_all(
            "SELECT * FROM page_blocks WHERE page_id = %s AND parent_block_id <=> %s "
            "ORDER BY position, id",
            (page_id, parent_block_id),
        ))
        return [PageBlock.from_row(row) for row in rows]

    def list_by_page(self, page_id: str) -> list[PageBlock]:
        """Trả về mọi khối của trang, sắp theo (parent_block_id, position)."""
        page = self._run(lambda: self._db.fetch_one(
            "SELECT id FROM pages WHERE id = %s AND is_deleted = 0", (page_id,)
        ))
        if not page:
            raise NotFoundError("Không tìm thấy Task.")
        rows = self._run(lambda: self._db.fetch_all(
            "SELECT * FROM page_blocks WHERE page_id = %s ORDER BY parent_block_id, position, id",
            (page_id,),
        ))
        return [PageBlock.from_row(row) for row in rows]

    def insert(self, block: PageBlock) -> PageBlock:
        def operation() -> PageBlock:
            if block.block_type not in {"paragraph", "heading_1", "heading_2", "heading_3", "to_do",
                                         "bulleted_list", "numbered_list", "toggle", "callout", "divider",
                                         "image", "file", "linked_database"}:
                raise ValidationError("Loại Block không hợp lệ.", "block_type")
            if not isinstance(block.content, dict):
                raise ValidationError("Nội dung Block phải là object JSON.", "content")
            with self._db.transaction() as cursor:
                cursor.execute("SELECT id FROM pages WHERE id = %s AND is_deleted = 0", (block.page_id,))
                if not cursor.fetchone():
                    raise NotFoundError("Không tìm thấy Task.")
                if block.parent_block_id:
                    cursor.execute(
                        "SELECT id FROM page_blocks WHERE id = %s AND page_id = %s",
                        (block.parent_block_id, block.page_id),
                    )
                    if not cursor.fetchone():
                        raise ValidationError("Khối cha phải thuộc cùng Task.", "parent_block_id")
                cursor.execute(
                    "INSERT INTO page_blocks (id, page_id, parent_block_id, block_type, content, position) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (block.id, block.page_id, block.parent_block_id, block.block_type,
                     json.dumps(block.content, ensure_ascii=False, separators=(",", ":")), block.position),
                )
            row = self._db.fetch_one("SELECT * FROM page_blocks WHERE id = %s", (block.id,))
            if not row:
                raise NotFoundError("Không thể đọc lại Block vừa tạo.")
            return PageBlock.from_row(row)

        return self._run(operation)

    def update(self, block_id: str, **changes: Any) -> PageBlock:
        allowed = {"content", "block_type", "position", "parent_block_id"}
        updates = {key: value for key, value in changes.items() if key in allowed}
        if not updates:
            row = self._run(lambda: self._db.fetch_one("SELECT * FROM page_blocks WHERE id = %s", (block_id,)))
            if not row:
                raise NotFoundError("Không tìm thấy Block.")
            return PageBlock.from_row(row)
        if "content" in updates:
            if not isinstance(updates["content"], dict):
                raise ValidationError("Nội dung Block phải là object JSON.", "content")
            updates["content"] = json.dumps(updates["content"], ensure_ascii=False, separators=(",", ":"))
        if "block_type" in updates and updates["block_type"] not in {
            "paragraph", "heading_1", "heading_2", "heading_3", "to_do", "bulleted_list", "numbered_list",
            "toggle", "callout", "divider", "image", "file", "linked_database",
        }:
            raise ValidationError("Loại Block không hợp lệ.", "block_type")
        assignments = ", ".join(f"{key} = %s" for key in updates)

        def operation() -> PageBlock:
            with self._db.transaction() as cursor:
                cursor.execute("SELECT page_id FROM page_blocks WHERE id = %s", (block_id,))
                current = cursor.fetchone()
                if not current:
                    raise NotFoundError("Không tìm thấy Block.")
                if "parent_block_id" in updates and updates["parent_block_id"]:
                    cursor.execute(
                        "SELECT id FROM page_blocks WHERE id = %s AND page_id = %s AND id <> %s",
                        (updates["parent_block_id"], current["page_id"], block_id),
                    )
                    if not cursor.fetchone():
                        raise ValidationError("Khối cha phải thuộc cùng Task.", "parent_block_id")
                cursor.execute(f"UPDATE page_blocks SET {assignments} WHERE id = %s", (*updates.values(), block_id))
            row = self._db.fetch_one("SELECT * FROM page_blocks WHERE id = %s", (block_id,))
            if not row:
                raise NotFoundError("Không tìm thấy Block.")
            return PageBlock.from_row(row)

        return self._run(operation)

    def move_after(self, block_id: str, after_block_id: str | None) -> PageBlock:
        """Reorder a Block among its siblings using fractional positions."""
        block = self.get(block_id)
        if block is None:
            raise NotFoundError("Không tìm thấy Block.")
        siblings = [item for item in self.list_siblings(block.page_id, block.parent_block_id) if item.id != block_id]
        if after_block_id is None:
            index = 0
        else:
            after_index = next((i for i, item in enumerate(siblings) if item.id == after_block_id), -1)
            if after_index < 0:
                raise ValidationError("Block đích phải cùng Task và cùng nhánh.", "after_block_id")
            index = after_index + 1
        left = siblings[index - 1].position if index > 0 else None
        right = siblings[index].position if index < len(siblings) else None
        if left is None and right is None:
            position = 1000.0
        elif left is None:
            position = right - 1000.0
        elif right is None:
            position = left + 1000.0
        elif right - left >= 0.00001:
            position = (left + right) / 2
        else:
            siblings.insert(index, block)
            for order, sibling in enumerate(siblings, 1):
                self.update(sibling.id, position=order * 1000.0)
            updated = self.get(block_id)
            if updated is None:
                raise NotFoundError("Không tìm thấy Block.")
            return updated
        return self.update(block_id, position=position)

    def delete(self, block_id: str) -> None:
        def operation() -> None:
            count = self._db.execute("DELETE FROM page_blocks WHERE id = %s", (block_id,))
            if count == 0:
                raise NotFoundError("Không tìm thấy Block.")

        self._run(operation)
