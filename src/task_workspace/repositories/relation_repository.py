"""Bảng `page_relations` — chủ sở hữu: TV-05 (ENG-01, ENG-02)."""

from __future__ import annotations

from ..models import PageRelation
from ..utils.ids import new_id
from .base import BaseRepository


class RelationRepository(BaseRepository):
    def link(self, relation_property_id: str, source_page_id: str, target_page_id: str) -> PageRelation:
        """Idempotent: liên kết đã có thì trả lại bản ghi cũ (UNIQUE `uq_page_rel_unique`)."""
        self._db.execute(
            """
            INSERT IGNORE INTO page_relations (id, relation_property_id, source_page_id, target_page_id)
            VALUES (%s, %s, %s, %s)
            """,
            (new_id(), relation_property_id, source_page_id, target_page_id),
        )
        row = self._db.fetch_one(
            """
            SELECT id, relation_property_id, source_page_id, target_page_id, position
            FROM page_relations
            WHERE relation_property_id = %s AND source_page_id = %s AND target_page_id = %s
            """,
            (relation_property_id, source_page_id, target_page_id),
        )
        return PageRelation.from_row(row)

    def unlink(self, relation_property_id: str, source_page_id: str, target_page_id: str) -> None:
        self._db.execute(
            """
            DELETE FROM page_relations
            WHERE relation_property_id = %s AND source_page_id = %s AND target_page_id = %s
            """,
            (relation_property_id, source_page_id, target_page_id),
        )

    def list_targets(self, relation_property_id: str, source_page_id: str) -> list[PageRelation]:
        rows = self._db.fetch_all(
            """
            SELECT id, relation_property_id, source_page_id, target_page_id, position
            FROM page_relations
            WHERE relation_property_id = %s AND source_page_id = %s
            ORDER BY position ASC, created_at ASC
            """,
            (relation_property_id, source_page_id),
        )
        return [PageRelation.from_row(r) for r in rows]

    def list_sources(self, relation_property_id: str, target_page_id: str) -> list[PageRelation]:
        rows = self._db.fetch_all(
            """
            SELECT id, relation_property_id, source_page_id, target_page_id, position
            FROM page_relations
            WHERE relation_property_id = %s AND target_page_id = %s
            ORDER BY position ASC, created_at ASC
            """,
            (relation_property_id, target_page_id),
        )
        return [PageRelation.from_row(r) for r in rows]
