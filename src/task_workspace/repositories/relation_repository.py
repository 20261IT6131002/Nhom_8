"""Bảng `page_relations`"""

from __future__ import annotations

from ..models import PageRelation
from ..utils.ids import new_id
from .base import BaseRepository


class RelationRepository(BaseRepository):
    def link(self, relation_property_id: str, source_page_id: str, target_page_id: str) -> PageRelation:
        """Idempotent: liên kết đã có thì trả lại bản ghi cũ (UNIQUE `uq_page_rel_unique`)."""
        existing = self._db.fetch_one(
            """
            SELECT * FROM `page_relations`
             WHERE `relation_property_id` = %s AND `source_page_id` = %s AND `target_page_id` = %s
            """,
            (relation_property_id, source_page_id, target_page_id),
        )
        if existing is not None:
            return PageRelation.from_row(existing)

        rel_id = new_id()
        self._db.execute(
            """
            INSERT IGNORE INTO `page_relations`
              (`id`, `relation_property_id`, `source_page_id`, `target_page_id`, `position`)
            VALUES (%s, %s, %s, %s, 0)
            """,
            (rel_id, relation_property_id, source_page_id, target_page_id),
        )
        row = self._db.fetch_one(
            """
            SELECT * FROM `page_relations`
             WHERE `relation_property_id` = %s AND `source_page_id` = %s AND `target_page_id` = %s
            """,
            (relation_property_id, source_page_id, target_page_id),
        )
        if row is not None:
            return PageRelation.from_row(row)
        return PageRelation(
            id=rel_id,
            relation_property_id=relation_property_id,
            source_page_id=source_page_id,
            target_page_id=target_page_id,
        )

    def unlink(self, relation_property_id: str, source_page_id: str, target_page_id: str) -> None:
        self._db.execute(
            """
            DELETE FROM `page_relations`
             WHERE `relation_property_id` = %s AND `source_page_id` = %s AND `target_page_id` = %s
            """,
            (relation_property_id, source_page_id, target_page_id),
        )

    def list_targets(self, relation_property_id: str, source_page_id: str) -> list[PageRelation]:
        rows = self._db.fetch_all(
            """
            SELECT * FROM `page_relations`
             WHERE `relation_property_id` = %s AND `source_page_id` = %s
             ORDER BY `position` ASC, `created_at` ASC
            """,
            (relation_property_id, source_page_id),
        )
        return [PageRelation.from_row(row) for row in rows]

    def list_sources(self, relation_property_id: str, target_page_id: str) -> list[PageRelation]:
        rows = self._db.fetch_all(
            """
            SELECT * FROM `page_relations`
             WHERE `relation_property_id` = %s AND `target_page_id` = %s
             ORDER BY `position` ASC, `created_at` ASC
            """,
            (relation_property_id, target_page_id),
        )
        return [PageRelation.from_row(row) for row in rows]

    def list_by_page(self, page_id: str) -> list[PageRelation]:
        """Tất cả liên kết có `page_id` là nguồn hoặc đích (dùng cho Rollup recompute)."""
        rows = self._db.fetch_all(
            "SELECT * FROM `page_relations` WHERE `source_page_id` = %s OR `target_page_id` = %s",
            (page_id, page_id),
        )
        return [PageRelation.from_row(row) for row in rows]
