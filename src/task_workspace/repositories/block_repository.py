"""Bảng `page_blocks` (nội dung thân trang)"""

from __future__ import annotations

import json
from typing import Any

from ..exceptions import NotFoundError, ValidationError
from ..models import PageBlock
from .base import BaseRepository

_UPDATABLE_COLUMNS = frozenset({"block_type", "content", "position", "parent_block_id"})


class BlockRepository(BaseRepository):
    def list_by_page(self, page_id: str) -> list[PageBlock]:
        """Trả về mọi khối của trang, sắp theo (parent_block_id, position)."""
        rows = self._db.fetch_all(
            """
            SELECT * FROM `page_blocks`
             WHERE `page_id` = %s
             ORDER BY `parent_block_id` IS NOT NULL ASC, `parent_block_id` ASC, `position` ASC
            """,
            (page_id,),
        )
        return [PageBlock.from_row(row) for row in rows]

    def get(self, block_id: str) -> PageBlock | None:
        row = self._db.fetch_one("SELECT * FROM `page_blocks` WHERE `id` = %s", (block_id,))
        return PageBlock.from_row(row) if row is not None else None

    def insert(self, block: PageBlock) -> PageBlock:
        self._db.execute(
            """
            INSERT INTO `page_blocks`
              (`id`, `page_id`, `parent_block_id`, `block_type`, `content`, `position`)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                block.id,
                block.page_id,
                block.parent_block_id,
                block.block_type,
                json.dumps(block.content, ensure_ascii=False),
                block.position,
            ),
        )
        return self.get(block.id) or block

    def update(self, block_id: str, **changes: Any) -> PageBlock:
        invalid = set(changes) - _UPDATABLE_COLUMNS
        if invalid:
            raise ValidationError(f"Cột không hợp lệ khi cập nhật Block: {', '.join(sorted(invalid))}")
        if not changes:
            existing = self.get(block_id)
            if existing is None:
                raise NotFoundError(f"Không tìm thấy Block: {block_id}")
            return existing

        clauses: list[str] = []
        params: list[Any] = []
        for col, val in changes.items():
            clauses.append(f"`{col}` = %s")
            params.append(json.dumps(val, ensure_ascii=False) if col == "content" else val)
        params.append(block_id)

        self._db.execute(f"UPDATE `page_blocks` SET {', '.join(clauses)} WHERE `id` = %s", tuple(params))
        updated = self.get(block_id)
        if updated is None:
            raise NotFoundError(f"Không tìm thấy Block: {block_id}")
        return updated

    def delete(self, block_id: str) -> None:
        self._db.execute("DELETE FROM `page_blocks` WHERE `id` = %s", (block_id,))
