"""Rollup Calculation Engine — chủ sở hữu: TV-05 (ENG-02, UC-04.1)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from ..exceptions import NotFoundError, ValidationError
from ..repositories import PageRepository, PropertyRepository, RelationRepository
from ..utils.event_bus import EventBus
from .hooks import Hooks


def _parse_date_str(val_json: dict[str, Any]) -> tuple[datetime, str] | None:
    raw = val_json.get("start") or val_json.get("date")
    if not raw:
        return None
    if isinstance(raw, datetime):
        return raw.replace(tzinfo=None), raw.isoformat()
    if isinstance(raw, date):
        return datetime(raw.year, raw.month, raw.day), raw.isoformat()
    text = str(raw).strip()
    if not text:
        return None
    dt = datetime.fromisoformat(text[:-1] + "+00:00" if text.endswith("Z") else text)
    return dt.replace(tzinfo=None), text


class RollupEngine:
    """Lắng nghe `Hooks.PROPERTY_EDITED` / `RELATION_CHANGED` / `PAGE_DELETED` và tính lại mọi Rollup bị ảnh hưởng."""

    def __init__(
        self, relations: RelationRepository, properties: PropertyRepository, pages: PageRepository, hooks: EventBus
    ) -> None:
        self._relations, self._properties, self._pages, self._hooks = relations, properties, pages, hooks

    def attach(self) -> None:
        """Đăng ký các hook ở trên. Gọi một lần trong `bootstrap.build_container()`."""
        self._hooks.subscribe(Hooks.PROPERTY_EDITED, self._on_property_edited)
        self._hooks.subscribe(Hooks.RELATION_CHANGED, self._on_relation_changed)
        self._hooks.subscribe(Hooks.PAGE_DELETED, self._on_page_deleted)

    def _on_property_edited(self, page_id: str, property_id: str, **_kw) -> None:
        self.recompute_dependents(page_id, property_id)

    def _on_relation_changed(
        self, relation_property_id: str, source_page_id: str, target_page_id: str, **_kw
    ) -> None:
        self.recompute_dependents(source_page_id, relation_property_id)
        self.recompute_dependents(target_page_id, relation_property_id)

    def _on_page_deleted(self, page_id: str, **_kw) -> None:
        self.recompute_dependents(page_id, "")

    def _get_linked_active_ids(self, relation_property_id: str, page_id: str) -> list[str]:
        seen: dict[str, None] = {}
        for rel in self._relations.list_targets(relation_property_id, page_id):
            seen.setdefault(rel.target_page_id, None)
        for rel in self._relations.list_sources(relation_property_id, page_id):
            seen.setdefault(rel.source_page_id, None)
        active = []
        for pid in seen:
            p = self._pages.get(pid)
            if p is not None and not p.is_deleted:
                active.append(pid)
        return active

    def compute(self, rollup_property_id: str, page_id: str) -> dict[str, Any]:
        """Giá trị Rollup của một bản ghi theo cấu hình của cột: Count, Percent checked, Percent per group
        (vd. 3/5 Task Complete = 60%), Sum, Earliest/Latest date.
        Không có bản ghi liên kết → 0%/rỗng, không chia cho 0."""
        prop = self._properties.get_definition(rollup_property_id)
        if prop is None or prop.type != "rollup":
            raise NotFoundError(f"Không tìm thấy thuộc tính Rollup: {rollup_property_id}")

        cfg = prop.config or {}
        rel_prop_id = str(cfg["relation_property_id"])
        target_prop_id = str(cfg["target_property_id"])
        agg = str(cfg.get("function") or cfg.get("aggregation") or "count")
        target_group = cfg.get("group") or cfg.get("target_group")

        linked_ids = self._get_linked_active_ids(rel_prop_id, page_id)
        if agg == "count":
            return {"number": len(linked_ids)}

        target_values: list[dict[str, Any]] = []
        for pid in linked_ids:
            vals = {pv.property_id: pv.value_json for pv in self._properties.get_values(pid)}
            if target_prop_id in vals and vals[target_prop_id] is not None:
                target_values.append(vals[target_prop_id])

        if agg == "percent_checked":
            if not linked_ids:
                return {"number": 0.0}
            checked = sum(1 for v in target_values if v.get("checked") is True)
            return {"number": round((checked / len(linked_ids)) * 100.0, 2)}

        if agg == "percent_per_group":
            if not linked_ids:
                return {"number": 0.0}
            matched = sum(
                1
                for v in target_values
                if v.get("group") == target_group
                or v.get("label") == target_group
                or v.get("value") == target_group
            )
            return {"number": round((matched / len(linked_ids)) * 100.0, 2)}

        if agg == "sum":
            nums = [float(v["number"]) for v in target_values if isinstance(v.get("number"), (int, float))]
            return {"number": sum(nums) if nums else 0}

        if agg == "average":
            nums = [float(v["number"]) for v in target_values if isinstance(v.get("number"), (int, float))]
            return {"number": round(sum(nums) / len(nums), 2) if nums else 0.0}

        if agg in ("earliest", "earliest_date", "latest", "latest_date"):
            parsed = [p for p in (_parse_date_str(v) for v in target_values) if p is not None]
            if not parsed:
                return {"date": None}
            chosen = min(parsed, key=lambda x: x[0]) if agg.startswith("earliest") else max(parsed, key=lambda x: x[0])
            return {"date": chosen[1]}

        raise ValidationError(f"Hàm Rollup không hỗ trợ: {agg}")

    def recompute_dependents(
        self, page_id: str, property_id: str, _visited: set[tuple[str, str]] | None = None
    ) -> list[str]:
        """Tính lại Rollup của các bản ghi cha khi một bản ghi con đổi; trả danh sách `page_id` đã cập nhật."""
        visited = _visited if _visited is not None else set()
        page = self._pages.get(page_id)
        if page is None or not page.database_id:
            return []

        updated_parents: list[str] = []
        child_props = self._properties.list_definitions(page.database_id)
        for rel_prop in child_props:
            if rel_prop.type != "relation":
                continue
            target_db_id = (rel_prop.config or {}).get("target_database_id")
            if not target_db_id:
                continue

            parent_rels = self._relations.list_targets(rel_prop.id, page_id)
            parent_ids = [r.target_page_id for r in parent_rels]
            if not parent_ids:
                parent_ids = [r.source_page_id for r in self._relations.list_sources(rel_prop.id, page_id)]

            parent_props = self._properties.list_definitions(target_db_id)
            paired_id = (rel_prop.config or {}).get("paired_property_id") or (rel_prop.config or {}).get("reverse_property_id")
            rollup_props = [
                p
                for p in parent_props
                if p.type == "rollup"
                and (
                    (p.config or {}).get("relation_property_id") in (rel_prop.id, paired_id)
                )
            ]

            for parent_id in parent_ids:
                for rollup_prop in rollup_props:
                    key = (rollup_prop.id, parent_id)
                    if key in visited:
                        continue
                    visited.add(key)
                    result = self.compute(rollup_prop.id, parent_id)
                    self._properties.upsert_value(parent_id, rollup_prop.id, result)
                    if parent_id not in updated_parents:
                        updated_parents.append(parent_id)

        return updated_parents
