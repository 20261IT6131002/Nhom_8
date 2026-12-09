"""Bảng `page_blocks` (nội dung thân trang) — chủ sở hữu: TV-04 (API-01)."""

from __future__ import annotations

from ..models import PageBlock
from .base import BaseRepository


class BlockRepository(BaseRepository):
    def list_by_page(self, page_id: str) -> list[PageBlock]:
        """Trả về mọi khối của trang, sắp theo (parent_block_id, position)."""
        raise NotImplementedError("API-01")

    def insert(self, block: PageBlock) -> PageBlock:
        raise NotImplementedError("API-01")

    def update(self, block_id: str, **changes) -> PageBlock:
        raise NotImplementedError("API-01")

    def delete(self, block_id: str) -> None:
        raise NotImplementedError("API-01")
