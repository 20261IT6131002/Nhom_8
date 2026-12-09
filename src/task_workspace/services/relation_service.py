"""Relation Service — chủ sở hữu: TV-05 (ENG-01, UC-04.1)."""

from __future__ import annotations

from ..exceptions import NotFoundError, ValidationError
from ..repositories import PropertyRepository, RelationRepository
from ..utils.event_bus import EventBus
from .hooks import Hooks


class RelationService:
    def __init__(self, relations: RelationRepository, properties: PropertyRepository, hooks: EventBus) -> None:
        self._relations, self._properties, self._hooks = relations, properties, hooks

    def _get_relation_prop(self, relation_property_id: str):
        prop = self._properties.get_definition(relation_property_id)
        if prop is None:
            raise NotFoundError(f"Không tìm thấy thuộc tính Relation: {relation_property_id}")
        if prop.type != "relation":
            raise ValidationError(f"Thuộc tính {relation_property_id} không phải kiểu relation")
        return prop

    @staticmethod
    def _paired_property_id(config: dict) -> str | None:
        is_two_way = config.get("is_two_way", config.get("two_way", False))
        if not is_two_way:
            return None
        return config.get("paired_property_id") or config.get("reverse_property_id")

    def link(self, relation_property_id: str, source_page_id: str, target_page_id: str) -> None:
        """Liên kết hai bản ghi; nếu quan hệ là Two-way thì tự ghi cả cột đối ứng. Phát `Hooks.RELATION_CHANGED`."""
        if source_page_id == target_page_id:
            raise ValidationError("Không thể liên kết trang với chính nó.")

        prop = self._get_relation_prop(relation_property_id)
        cardinality = (prop.config or {}).get("cardinality")
        if cardinality in ("one_to_one", "many_to_one"):
            existing = self._relations.list_targets(relation_property_id, source_page_id)
            if any(r.target_page_id != target_page_id for r in existing):
                raise ValidationError("Thuộc tính Relation cấu hình 1-nhiều/1-1 chỉ cho phép tối đa 1 liên kết.")

        self._relations.link(relation_property_id, source_page_id, target_page_id)

        paired_id = self._paired_property_id(prop.config or {})
        if paired_id:
            self._relations.link(paired_id, target_page_id, source_page_id)

        self._hooks.publish(
            Hooks.RELATION_CHANGED,
            relation_property_id=relation_property_id,
            source_page_id=source_page_id,
            target_page_id=target_page_id,
            linked=True,
        )

    def unlink(self, relation_property_id: str, source_page_id: str, target_page_id: str) -> None:
        """Hủy liên kết và đồng bộ cột đối ứng ở chiều ngược lại."""
        prop = self._get_relation_prop(relation_property_id)
        self._relations.unlink(relation_property_id, source_page_id, target_page_id)

        paired_id = self._paired_property_id(prop.config or {})
        if paired_id:
            self._relations.unlink(paired_id, target_page_id, source_page_id)

        self._hooks.publish(
            Hooks.RELATION_CHANGED,
            relation_property_id=relation_property_id,
            source_page_id=source_page_id,
            target_page_id=target_page_id,
            linked=False,
        )

    def list_related(self, relation_property_id: str, page_id: str) -> list[str]:
        """ID các bản ghi liên kết với `page_id` (cả hai chiều nếu Two-way)."""
        prop = self._get_relation_prop(relation_property_id)
        seen: dict[str, None] = {}
        for rel in self._relations.list_targets(relation_property_id, page_id):
            seen.setdefault(rel.target_page_id, None)
        if self._paired_property_id(prop.config or {}) or not seen:
            for rel in self._relations.list_sources(relation_property_id, page_id):
                seen.setdefault(rel.source_page_id, None)
        return list(seen.keys())
