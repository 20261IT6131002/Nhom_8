"""Relation Service"""

from __future__ import annotations

from ..exceptions import NotFoundError, ValidationError
from ..models import PropertyType
from ..repositories import PropertyRepository, RelationRepository
from ..utils.event_bus import EventBus
from .hooks import Hooks


def _reverse_property_id(config: dict) -> str | None:
    is_two_way = bool(config.get("two_way", config.get("is_two_way", False)))
    if not is_two_way:
        return None
    rev = config.get("reverse_property_id") or config.get("paired_property_id")
    return str(rev) if rev else None


class RelationService:
    def __init__(self, relations: RelationRepository, properties: PropertyRepository, hooks: EventBus) -> None:
        self._relations, self._properties, self._hooks = relations, properties, hooks

    def link(self, relation_property_id: str, source_page_id: str, target_page_id: str) -> None:
        """Liên kết hai bản ghi; nếu quan hệ là Two-way thì tự ghi cả cột đối ứng. Phát `Hooks.RELATION_CHANGED`."""
        if source_page_id == target_page_id:
            raise ValidationError("Một bản ghi không thể tự liên kết với chính nó.")

        prop = self._properties.get_definition(relation_property_id)
        if prop is None:
            raise NotFoundError(f"Không tìm thấy thuộc tính Relation: {relation_property_id}")
        if prop.type != PropertyType.RELATION.value:
            raise ValidationError(f"Thuộc tính '{prop.name}' không phải kiểu Relation.")

        self._relations.link(relation_property_id, source_page_id, target_page_id)

        rev_id = _reverse_property_id(prop.config)
        if rev_id:
            self._relations.link(rev_id, target_page_id, source_page_id)

        self._hooks.publish(
            Hooks.RELATION_CHANGED,
            relation_property_id=relation_property_id,
            source_page_id=source_page_id,
            target_page_id=target_page_id,
            linked=True,
        )
        if rev_id:
            self._hooks.publish(
                Hooks.RELATION_CHANGED,
                relation_property_id=rev_id,
                source_page_id=target_page_id,
                target_page_id=source_page_id,
                linked=True,
            )

    def unlink(self, relation_property_id: str, source_page_id: str, target_page_id: str) -> None:
        """Hủy liên kết và đồng bộ cột đối ứng ở chiều ngược lại."""
        prop = self._properties.get_definition(relation_property_id)
        if prop is None:
            raise NotFoundError(f"Không tìm thấy thuộc tính Relation: {relation_property_id}")

        self._relations.unlink(relation_property_id, source_page_id, target_page_id)

        rev_id = _reverse_property_id(prop.config)
        if rev_id:
            self._relations.unlink(rev_id, target_page_id, source_page_id)

        self._hooks.publish(
            Hooks.RELATION_CHANGED,
            relation_property_id=relation_property_id,
            source_page_id=source_page_id,
            target_page_id=target_page_id,
            linked=False,
        )
        if rev_id:
            self._hooks.publish(
                Hooks.RELATION_CHANGED,
                relation_property_id=rev_id,
                source_page_id=target_page_id,
                target_page_id=source_page_id,
                linked=False,
            )

    def list_related(self, relation_property_id: str, page_id: str) -> list[str]:
        """ID các bản ghi liên kết với `page_id` (cả hai chiều nếu Two-way)."""
        seen: list[str] = []
        for rel in self._relations.list_targets(relation_property_id, page_id):
            if rel.target_page_id not in seen:
                seen.append(rel.target_page_id)

        prop = self._properties.get_definition(relation_property_id)
        if prop is not None:
            rev_id = _reverse_property_id(prop.config)
            if rev_id:
                for rel in self._relations.list_sources(rev_id, page_id):
                    if rel.source_page_id not in seen:
                        seen.append(rel.source_page_id)
        return seen
