"""Bảng `page_relations` — chủ sở hữu: TV-05 (ENG-01, ENG-02)."""

from __future__ import annotations

from ..models import PageRelation
from .base import BaseRepository


class RelationRepository(BaseRepository):
    def link(self, relation_property_id: str, source_page_id: str, target_page_id: str) -> PageRelation:
        """Idempotent: liên kết đã có thì trả lại bản ghi cũ (UNIQUE `uq_page_rel_unique`)."""
        raise NotImplementedError("ENG-01")

    def unlink(self, relation_property_id: str, source_page_id: str, target_page_id: str) -> None:
        raise NotImplementedError("ENG-01")

    def list_targets(self, relation_property_id: str, source_page_id: str) -> list[PageRelation]:
        raise NotImplementedError("ENG-01")

    def list_sources(self, relation_property_id: str, target_page_id: str) -> list[PageRelation]:
        raise NotImplementedError("ENG-01")
