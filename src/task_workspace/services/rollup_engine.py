"""Rollup Calculation Engine"""

from __future__ import annotations

import logging
from typing import Any

from ..exceptions import NotFoundError, ValidationError
from ..models import PropertyDefinition, PropertyType
from ..repositories import PageRepository, PropertyRepository, RelationRepository
from ..utils.event_bus import EventBus
from .hooks import Hooks
from .relation_service import _reverse_property_id

logger = logging.getLogger(__name__)


class RollupEngine:
    """Lắng nghe `Hooks.PROPERTY_EDITED` / `RELATION_CHANGED` / `PAGE_DELETED` và tính lại mọi Rollup bị ảnh hưởng."""

    def __init__(
        self, relations: RelationRepository, properties: PropertyRepository, pages: PageRepository, hooks: EventBus
    ) -> None:
        self._relations, self._properties, self._pages, self._hooks = relations, properties, pages, hooks
        self._attached = False

    def attach(self) -> None:
        """Đăng ký các hook ở trên. Gọi một lần trong `bootstrap.build_container`."""
        if self._attached:
            return
        self._hooks.subscribe(Hooks.PROPERTY_EDITED, self._on_property_edited)
        self._hooks.subscribe(Hooks.RELATION_CHANGED, self._on_relation_changed)
        self._hooks.subscribe(Hooks.PAGE_DELETED, self._on_page_deleted)
        self._attached = True

    def _on_property_edited(
        self, page_id: str, property_id: str, **_kwargs: Any
    ) -> None:
        try:
            self.recompute_dependents(page_id, property_id)
        except Exception:
            logger.exception("Lỗi tính lại Rollup sau PROPERTY_EDITED (%s/%s)", page_id, property_id)

    def _on_relation_changed(
        self, relation_property_id: str, source_page_id: str, target_page_id: str, **_kwargs: Any
    ) -> None:
        try:
            visited: set[tuple[str, str]] = set()
            self._recompute_on_page(source_page_id, relation_property_id, visited)
            self._recompute_on_page(target_page_id, relation_property_id, visited)
            self.recompute_dependents(source_page_id, relation_property_id, _visited=visited)
            self.recompute_dependents(target_page_id, relation_property_id, _visited=visited)
        except Exception:
            logger.exception("Lỗi tính lại Rollup sau RELATION_CHANGED (%s)", relation_property_id)

    def _on_page_deleted(self, page_id: str, **_kwargs: Any) -> None:
        try:
            self.recompute_dependents(page_id, "")
        except Exception:
            logger.exception("Lỗi tính lại Rollup sau PAGE_DELETED (%s)", page_id)

    def _related_page_ids(self, relation_prop: PropertyDefinition, page_id: str) -> list[str]:
        ids: list[str] = []
        for rel in self._relations.list_targets(relation_prop.id, page_id):
            if rel.target_page_id not in ids:
                ids.append(rel.target_page_id)
        rev_id = _reverse_property_id(relation_prop.config)
        if rev_id:
            for rel in self._relations.list_sources(rev_id, page_id):
                if rel.source_page_id not in ids:
                    ids.append(rel.source_page_id)
        return [pid for pid in ids if self._pages.get(pid) is not None]

    def compute(self, rollup_property_id: str, page_id: str) -> dict[str, Any]:
        """Tính giá trị Rollup của một bản ghi (Count, Percent checked, Percent per group, Sum, Date)."""
        rollup_def = self._properties.get_definition(rollup_property_id)
        if rollup_def is None:
            raise NotFoundError(f"Không tìm thấy thuộc tính Rollup: {rollup_property_id}")
        if rollup_def.type != PropertyType.ROLLUP.value:
            raise ValidationError(f"Thuộc tính '{rollup_def.name}' không phải kiểu Rollup.")

        cfg = rollup_def.config or {}
        rel_prop_id = cfg.get("relation_property_id")
        target_prop_id = cfg.get("target_property_id")
        fn = str(cfg.get("function") or cfg.get("aggregation") or "count").lower()
        target_group = str(cfg.get("group") or cfg.get("target_group") or "complete")

        rel_def = self._properties.get_definition(str(rel_prop_id)) if rel_prop_id else None
        if rel_def is None:
            return {"number": 0}

        related_ids = self._related_page_ids(rel_def, page_id)
        total = len(related_ids)
        if fn == "count":
            return {"number": total}
        if total == 0:
            return {} if fn in ("earliest", "latest") else {"number": 0}

        target_values: list[dict[str, Any]] = []
        for child_id in related_ids:
            vals = {pv.property_id: pv.value_json for pv in self._properties.get_values(child_id)}
            if target_prop_id and target_prop_id in vals:
                target_values.append(vals[target_prop_id])

        if fn == "percent_checked":
            checked = sum(1 for v in target_values if bool(v.get("checked")))
            return {"number": round(100.0 * checked / total, 1)}

        if fn == "percent_per_group":
            matched = sum(1 for v in target_values if str(v.get("group") or "") == target_group)
            return {"number": round(100.0 * matched / total, 1)}

        if fn == "sum":
            nums = [float(v["number"]) for v in target_values if v.get("number") is not None]
            return {"number": round(sum(nums), 4) if nums else 0}

        if fn == "average":
            nums = [float(v["number"]) for v in target_values if v.get("number") is not None]
            return {"number": round(sum(nums) / len(nums), 2) if nums else 0}

        if fn in ("earliest", "latest"):
            dates: list[str] = []
            for v in target_values:
                if v.get("start"):
                    dates.append(str(v["start"]))
                if v.get("end"):
                    dates.append(str(v["end"]))
            if not dates:
                return {}
            return {"start": min(dates) if fn == "earliest" else max(dates)}

        return {"number": total}

    def recompute_dependents(
        self,
        page_id: str,
        property_id: str,
        *,
        _visited: set[tuple[str, str]] | None = None,
    ) -> list[str]:
        """Tính lại Rollup của các bản ghi cha khi một bản ghi con đổi; trả danh sách `page_id` đã cập nhật."""
        visited = _visited if _visited is not None else set()
        updated_pages: list[str] = []

        links = self._relations.list_by_page(page_id) if hasattr(self._relations, "list_by_page") else []
        if not links:
            # Fallback khi dùng RelationRepository giả chỉ có list_targets / list_sources
            page = self._pages.get(page_id)
            if page is not None and page.database_id:
                for defn in self._properties.list_definitions(page.database_id):
                    if defn.type == PropertyType.RELATION.value:
                        links.extend(self._relations.list_targets(defn.id, page_id))
                        links.extend(self._relations.list_sources(defn.id, page_id))

        candidate_parents: set[str] = set()
        for rel in links:
            if rel.source_page_id == page_id:
                candidate_parents.add(rel.target_page_id)
            if rel.target_page_id == page_id:
                candidate_parents.add(rel.source_page_id)

        updated_pages: list[str] = []
        for parent_id in candidate_parents:
            for pid in self._recompute_on_page(parent_id, property_id, visited):
                if pid not in updated_pages:
                    updated_pages.append(pid)
        return updated_pages

    def _recompute_on_page(
        self,
        parent_id: str,
        property_id: str,
        visited: set[tuple[str, str]],
    ) -> list[str]:
        updated_pages: list[str] = []
        parent_page = self._pages.get(parent_id)
        if parent_page is None or not parent_page.database_id:
            return updated_pages
        parent_defs = self._properties.list_definitions(parent_page.database_id)
        for defn in parent_defs:
            if defn.type != PropertyType.ROLLUP.value:
                continue
            cfg = defn.config or {}
            if property_id and property_id not in (cfg.get("target_property_id"), cfg.get("relation_property_id")):
                rel_def = self._properties.get_definition(str(cfg.get("relation_property_id") or ""))
                rev_id = _reverse_property_id(rel_def.config) if rel_def else None
                if property_id != rev_id:
                    continue

            visit_key = (parent_id, defn.id)
            if visit_key in visited:
                continue
            visited.add(visit_key)

            result = self.compute(defn.id, parent_id)
            if result:
                self._properties.upsert_value(parent_id, defn.id, result)
            else:
                self._properties.delete_value(parent_id, defn.id)
            if parent_id not in updated_pages:
                updated_pages.append(parent_id)

            for deeper in self.recompute_dependents(parent_id, defn.id, _visited=visited):
                if deeper not in updated_pages:
                    updated_pages.append(deeper)
        return updated_pages
