"""Sort, group and aggregate view results, reusing TV-04's query semantics (API-05)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from statistics import mean
from typing import Any

from ..exceptions import FilterError, NotFoundError, ValidationError
from ..models import AggregateFn, FilterCondition, FilterGroup, PageWithValues, PropertyDefinition, ViewQuery
from ..repositories import DatabaseRepository, PageRepository, PropertyRepository, ViewRepository
from .filter_engine import FilterEngine
from .session import SessionManager


@dataclass
class PageGroup:
    key: Any
    label: str
    pages: list[PageWithValues]
    aggregates: dict[str, Any]


@dataclass
class QueryResult:
    groups: list[PageGroup]
    total_aggregates: dict[str, Any]


class QueryEngine:
    """Apply a compiled filter, multi-sort, grouping and footer aggregations."""

    def __init__(
        self,
        pages: PageRepository,
        properties: PropertyRepository,
        views: ViewRepository,
        filters: FilterEngine,
        session: SessionManager,
        databases: DatabaseRepository | None = None,
    ) -> None:
        self._pages, self._properties, self._views, self._filters, self._session = (
            pages, properties, views, filters, session,
        )
        self._databases = databases

    def run(self, query: ViewQuery) -> QueryResult:
        definitions = {prop.id: prop for prop in self._properties.list_definitions(query.database_id)}
        user = self._session.current_user
        current_user_id = query.current_user_id or (user.id if user else None)
        compiled = self._filters.compile(query.filter, definitions, current_user_id)
        pages = self._pages.query(query, compiled)
        groups: dict[Any, list[PageWithValues]] = {}
        if query.group is None:
            groups[None] = pages
        else:
            definition = definitions.get(query.group.property_id)
            if definition is None:
                raise FilterError(f"Không tìm thấy thuộc tính nhóm {query.group.property_id}.")
            for page in pages:
                value = page.values.get(definition.id)
                key = self._group_key(definition, value)
                groups.setdefault(key, []).append(page)
            if not query.group.hide_empty_groups:
                for key, _label in self._configured_groups(definition):
                    groups.setdefault(key, [])
        result_groups = []
        for key, members in groups.items():
            label = (
                self._group_label(definitions.get(query.group.property_id), key, members)
                if query.group else "Tất cả"
            )
            result_groups.append(
                PageGroup(key, label, members, self._aggregate(members, query.aggregates, definitions))
            )
        return QueryResult(result_groups, self._aggregate(pages, query.aggregates, definitions))

    def run_view(self, view_id: str) -> dict[str, Any]:
        view = self._views.get(view_id)
        if view is None:
            raise NotFoundError("Không tìm thấy View.")
        user_id = self._session.current_user.id if self._session.current_user else None
        query_result = self.run(view.to_query(user_id))
        if self._databases is None:
            raise ValidationError("QueryEngine cần DatabaseRepository để dựng ViewProps.")
        database = self._databases.get(view.database_id, include_deleted=True)
        if database is None:
            raise NotFoundError("Không tìm thấy Database của View.")
        definitions = self._properties.list_definitions(view.database_id)
        view_rows = self._views.list_by_database(view.database_id)
        pages: dict[str, dict[str, Any]] = {}
        groups = []
        for group in query_result.groups:
            page_ids = []
            for item in group.pages:
                page = item.page
                pages[page.id] = {
                    "id": page.id, "title": page.title, "task_code": page.task_code,
                    "parent_page_id": page.parent_page_id, "values": item.values,
                }
                page_ids.append(page.id)
            groups.append({
                "key": group.key,
                "label": group.label,
                "page_ids": page_ids,
                "aggregates": group.aggregates,
            })
        return {
            "database": {
                "id": database.id, "name": database.name, "id_prefix": database.id_prefix,
                "sub_items_enabled": database.sub_items_enabled,
                "dependencies_enabled": database.dependencies_enabled,
                "dependency_shift_mode": database.dependency_shift_mode,
            },
            "properties": [
                {
                    "id": prop.id,
                    "name": prop.name,
                    "type": prop.type,
                    "config": prop.config,
                    "position": prop.position,
                }
                for prop in definitions
            ],
            "view": {
                "id": view.id, "name": view.name, "layout_type": view.layout_type,
                "view_config": view.view_config, "filter_config": view.filter_config,
                "sort_config": view.sort_config, "group_config": view.group_config,
                "aggregate_config": view.aggregate_config,
            },
            "views": [
                {
                    "id": row.id,
                    "name": row.name,
                    "layout_type": row.layout_type,
                    "view_config": row.view_config,
                }
                for row in view_rows
            ],
            "groups": groups if view.group_config else [],
            "pages": list(pages.values()),
            "dependencies": [],
            "totals": query_result.total_aggregates,
            "current_user_id": user_id,
        }

    def defaults_for_new_page(
        self, filter_tree: FilterGroup, definitions: dict[str, PropertyDefinition]
    ) -> dict[str, dict]:
        """Infer safe equality defaults from AND groups; only shared equalities survive OR."""
        def solve(node: FilterGroup) -> dict[str, Any] | None:
            children = node.conditions
            if not children:
                return {}
            candidates = []
            for child in children:
                if isinstance(child, FilterGroup):
                    result = solve(child)
                elif isinstance(child, FilterCondition):
                    bad_op = child.op.lower() not in {"equals", "is"}
                    if bad_op or child.property_id not in definitions or child.value is None:
                        result = {}
                    else:
                        result = {child.property_id: child.value}
                else:
                    result = {}
                candidates.append(result or {})
            operator = str(getattr(node.operator, "value", node.operator)).upper()
            if operator == "OR":
                if not candidates:
                    return {}
                shared = dict(candidates[0])
                for candidate in candidates[1:]:
                    shared = {key: value for key, value in shared.items() if candidate.get(key) == value}
                return shared
            merged: dict[str, Any] = {}
            conflicts: set[str] = set()
            for candidate in candidates:
                for property_id, value in candidate.items():
                    if property_id in conflicts:
                        continue
                    if property_id in merged and merged[property_id] != value:
                        merged.pop(property_id, None)
                        conflicts.add(property_id)
                    else:
                        merged[property_id] = value
            return merged

        inferred = solve(filter_tree) or {}
        values: dict[str, dict] = {}
        for property_id, raw in inferred.items():
            definition = definitions[property_id]
            if isinstance(raw, str) and raw.upper() == "$ME":
                raw = self._session.current_user.id if self._session.current_user else None
            if isinstance(raw, str) and raw.upper() in {"$NEXT_7_DAYS", "$PAST_WEEK", "$TOMORROW"}:
                continue  # A date range or relative day is not a fixed equality default.
            if definition.type in {"select", "status"}:
                option = self._find_option(definition, str(raw))
                if option:
                    payload = {"option_id": option["id"], "label": option.get("label", "")}
                    if definition.type == "status":
                        payload["group"] = option["group"]
                    values[property_id] = payload
                elif isinstance(raw, dict) and raw.get("option_id"):
                    values[property_id] = raw
            elif definition.type == "number" and isinstance(raw, (int, float)) and not isinstance(raw, bool):
                values[property_id] = {"number": raw}
            elif definition.type == "checkbox" and isinstance(raw, bool):
                values[property_id] = {"checked": raw}
            elif definition.type in {"title", "text", "url"} and isinstance(raw, str):
                values[property_id] = {"text": raw}
            elif definition.type == "date" and isinstance(raw, str) and raw.upper() == "$TODAY":
                today_iso = datetime.now(timezone(timedelta(hours=7))).date().isoformat()
                values[property_id] = {"start": today_iso, "end": None}
            elif definition.type == "date" and isinstance(raw, str) and raw.upper() == "$NOW":
                now_iso = datetime.now(timezone(timedelta(hours=7))).replace(tzinfo=None).isoformat()
                values[property_id] = {"start": now_iso, "end": None, "include_time": True}
            elif definition.type == "date" and isinstance(raw, (str, date, datetime)):
                date_val = raw.isoformat() if isinstance(raw, (date, datetime)) else raw
                values[property_id] = {"start": date_val, "end": None}
            elif definition.type == "person":
                user_ids = raw if isinstance(raw, list) else [raw]
                if all(isinstance(item, str) for item in user_ids):
                    values[property_id] = {"user_ids": user_ids}
            elif definition.type == "multi_select":
                ids = raw if isinstance(raw, list) else [raw]
                if all(isinstance(item, str) for item in ids):
                    values[property_id] = {"option_ids": ids}
        return values

    @staticmethod
    def _group_key(definition: PropertyDefinition, value: dict[str, Any] | None) -> Any:
        if not value:
            return None
        if definition.type in {"status", "select"}:
            return value.get("option_id")
        if definition.type == "person":
            return value.get("user_id") or next(iter(value.get("user_ids", [])), None)
        if definition.type == "multi_select":
            return tuple(sorted(value.get("option_ids", []))) or None
        if definition.type in {"title", "text", "url"}:
            return value.get("text") or None
        if definition.type == "number":
            return value.get("number")
        if definition.type == "checkbox":
            return value.get("checked")
        if definition.type == "date":
            return value.get("start")
        return value.get("id", value.get("value"))

    @staticmethod
    def _configured_groups(definition: PropertyDefinition) -> list[tuple[Any, str]]:
        config = definition.config or {}
        options = config.get("options", []) if definition.type == "select" else [
            {**option, "group": group}
            for group, items in (config.get("groups") or {}).items() for option in items
        ] if definition.type == "status" else []
        if definition.type == "person":
            return [(user.get("id"), user.get("label", user.get("name", ""))) for user in config.get("people", [])]
        return [(option.get("id"), option.get("label", "")) for option in options]

    @staticmethod
    def _group_label(definition: PropertyDefinition | None, key: Any, pages: list[PageWithValues]) -> str:
        if key is None:
            return "Không có giá trị"
        if definition:
            for group_key, label in QueryEngine._configured_groups(definition):
                if group_key == key:
                    return str(label)
            if definition.type == "status" and key in {"todo", "in_progress", "complete"}:
                return {"todo": "To-do", "in_progress": "In Progress", "complete": "Complete"}[key]
        return str(key)

    @classmethod
    def _aggregate(
        cls,
        pages: list[PageWithValues],
        aggregates: dict[str, AggregateFn],
        definitions: dict[str, PropertyDefinition],
    ) -> dict[str, Any]:
        result = {}
        for property_id, function in aggregates.items():
            definition = definitions.get(property_id)
            if definition is None:
                raise ValidationError(f"Aggregate tham chiếu thuộc tính không tồn tại: {property_id}.")
            fn = function.value if isinstance(function, AggregateFn) else str(function)
            raw = [page.values.get(property_id) for page in pages]
            present = [value for value in raw if cls._nonempty(definition.type, value)]
            scalar = [cls._scalar(definition.type, value) for value in present]
            scalar = [value for value in scalar if value is not None]
            if fn == AggregateFn.COUNT_ALL.value:
                value: Any = len(pages)
            elif fn == AggregateFn.COUNT_VALUES.value:
                value = len(present)
            elif fn == AggregateFn.PERCENT_EMPTY.value:
                value = 100 * (len(pages) - len(present)) / len(pages) if pages else 0.0
            elif fn == AggregateFn.PERCENT_NOT_EMPTY.value:
                value = 100 * len(present) / len(pages) if pages else 0.0
            elif fn in {AggregateFn.SUM.value, AggregateFn.AVERAGE.value} and definition.type != "number":
                raise ValidationError(f"{fn} chỉ áp dụng cho thuộc tính Number.")
            elif fn in {AggregateFn.SUM.value, AggregateFn.AVERAGE.value}:
                numeric = [float(item) for item in scalar]
                value = sum(numeric) if fn == AggregateFn.SUM.value else (mean(numeric) if numeric else None)
            elif fn in {AggregateFn.MIN.value, AggregateFn.MAX.value}:
                if definition.type not in {"number", "date", "created_time", "last_edited_time"}:
                    raise ValidationError(f"{fn} chỉ áp dụng cho Number hoặc Date.")
                value = (min(scalar) if fn == AggregateFn.MIN.value else max(scalar)) if scalar else None
            elif fn == AggregateFn.DATE_RANGE.value:
                if definition.type != "date":
                    raise ValidationError("date_range chỉ áp dụng cho Date.")
                starts = [item.get("start") for item in present if item.get("start")]
                ends = [
                    item.get("end") or item.get("start")
                    for item in present
                    if item.get("end") or item.get("start")
                ]
                value = {"earliest": min(starts) if starts else None, "latest": max(ends) if ends else None}
            else:
                raise ValidationError(f"Aggregate function không hỗ trợ: {fn}.")
            result[property_id] = value
        return result

    @staticmethod
    def _nonempty(kind: str, value: dict[str, Any] | None) -> bool:
        if value is None:
            return False
        if kind in {"text", "title", "url"}:
            return bool(value.get("text"))
        if kind == "date":
            return bool(value.get("start"))
        if kind == "multi_select":
            return bool(value.get("option_ids"))
        if kind == "person":
            return bool(value.get("user_ids") or value.get("user_id"))
        return True

    @staticmethod
    def _scalar(kind: str, value: dict[str, Any] | None) -> Any:
        if not value:
            return None
        if kind == "number":
            return value.get("number")
        if kind == "date":
            return value.get("start")
        if kind == "checkbox":
            return int(bool(value.get("checked")))
        return value.get("text", value.get("label", value.get("option_id")))

    @staticmethod
    def _find_option(definition: PropertyDefinition, value: str) -> dict[str, Any] | None:
        config = definition.config or {}
        if definition.type == "select":
            options = config.get("options", [])
            return next(
                (option for option in options if option.get("id") == value or option.get("label") == value),
                None,
            )
        for group, options in (config.get("groups") or {}).items():
            for option in options:
                if option.get("id") == value or option.get("label") == value:
                    return {**option, "group": group}
        return None
