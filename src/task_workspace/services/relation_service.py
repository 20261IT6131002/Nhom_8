"""Relation Service — chủ sở hữu: TV-05 (ENG-01, UC-04.1)."""

from __future__ import annotations

from ..repositories import PropertyRepository, RelationRepository
from ..utils.event_bus import EventBus


class RelationService:
    def __init__(self, relations: RelationRepository, properties: PropertyRepository, hooks: EventBus) -> None:
        self._relations, self._properties, self._hooks = relations, properties, hooks

    def link(self, relation_property_id: str, source_page_id: str, target_page_id: str) -> None:
        """Liên kết hai bản ghi; nếu quan hệ là Two-way thì tự ghi cả cột đối ứng. Phát `Hooks.RELATION_CHANGED`."""
        raise NotImplementedError("ENG-01")

    def unlink(self, relation_property_id: str, source_page_id: str, target_page_id: str) -> None:
        """Hủy liên kết và đồng bộ cột đối ứng ở chiều ngược lại."""
        raise NotImplementedError("ENG-01")

    def list_related(self, relation_property_id: str, page_id: str) -> list[str]:
        """ID các bản ghi liên kết với `page_id` (cả hai chiều nếu Two-way)."""
        raise NotImplementedError("ENG-01")
