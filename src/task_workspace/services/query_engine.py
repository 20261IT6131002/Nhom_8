"""Sort, Group & Aggregate Engine"""

from __future__ import annotations

import inspect
from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from ..exceptions import NotFoundError
from ..models import (
    VAR_ME,
    VAR_NOW,
    VAR_TODAY,
    AggregateFn,
    BoolOp,
    FilterCondition,
    FilterGroup,
    GroupConfig,
    PageWithValues,
    PropertyDefinition,
    PropertyType,
    SortRule,
    ViewQuery,
)
from ..repositories import PageRepository, PropertyRepository, ViewRepository
from .filter_engine import FilterEngine
from .session import SessionManager

_STATUS_GROUP_ORDER = {"todo": 0, "in_progress": 1, "complete": 2}
_UNGROUPED_LABEL = "Không có giá trị"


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
    """Dùng `FilterEngine` để lọc, rồi sắp xếp đa tầng, gom nhóm và tính chân cột."""

    def __init__(
        self,
        pages: PageRepository,
        properties: PropertyRepository,
        views: ViewRepository,
        filters: FilterEngine,
        session: SessionManager,
    ) -> None:
        self._pages, self._properties, self._views, self._filters, self._session = (
            pages,
            properties,
            views,
            filters,
            session,
        )

    def run(self, query: ViewQuery) -> QueryResult:
        """Trả dữ liệu đã lọc → sắp xếp → gom nhóm → tính hàm chân cột."""
        defs_list = self._properties.list_definitions(query.database_id)
        defs = {d.id: d for d in defs_list}

        compiled = self._filters.compile(query.filter, defs, query.current_user_id)
        sig = inspect.signature(self._pages.query)
        if "compiled_sql" in sig.parameters:
            items = self._pages.query(query, compiled_sql=compiled.sql, compiled_params=compiled.params)
        else:
            items = self._pages.query(query)
            if query.filter.conditions:
                items = [
                    it
                    for it in items
                    if self._filters.matches_page(query.filter, it, defs, query.current_user_id)
                ]

        sorted_items = _apply_sorts(items, query.sorts, defs)
        total_aggregates = _compute_aggregates(sorted_items, query.aggregates, defs)

        if query.group is None:
            groups = [PageGroup(key=None, label="", pages=sorted_items, aggregates=dict(total_aggregates))]
        else:
            groups = _build_groups(sorted_items, query.group, defs, query.aggregates)

        return QueryResult(groups=groups, total_aggregates=total_aggregates)

    def run_view(self, view_id: str) -> QueryResult:
        view = self._views.get(view_id)
        if view is None:
            raise NotFoundError(f"Không tìm thấy View: {view_id}")
        current_user_id = self._session.current_user.id if self._session.current_user else None
        return self.run(view.to_query(current_user_id=current_user_id))

    def defaults_for_new_page(
        self,
        filter_tree: FilterGroup,
        definitions: dict[str, PropertyDefinition],
        *,
        current_user_id: str | None = None,
        now: datetime | None = None,
    ) -> dict[str, dict[str, Any]]:
        """Giá trị điền sẵn để Task mới tạo trong View đang lọc KHÔNG biến mất ngay ( AC, A1)."""
        if not filter_tree or not filter_tree.conditions:
            return {}
        if filter_tree.operator is not BoolOp.AND:
            return {}

        ref_now = now or datetime.now()
        uid = current_user_id or (self._session.current_user.id if self._session.current_user else None)
        defaults: dict[str, dict[str, Any]] = {}

        for child in filter_tree.conditions:
            if isinstance(child, FilterGroup):
                if child.operator is BoolOp.AND:
                    defaults.update(
                        self.defaults_for_new_page(child, definitions, current_user_id=uid, now=ref_now)
                    )
                continue
            self._apply_condition_default(child, definitions, defaults, uid, ref_now)
        return defaults

    @staticmethod
    def _apply_condition_default(
        cond: FilterCondition,
        definitions: dict[str, PropertyDefinition],
        defaults: dict[str, dict[str, Any]],
        current_user_id: str | None,
        now: datetime,
    ) -> None:
        defn = definitions.get(cond.property_id)
        if defn is None:
            return
        ptype, op, val = defn.type, cond.op, cond.value

        if ptype == PropertyType.SELECT.value and op == "equals" and val:
            opt = next((o for o in (defn.config.get("options") or []) if o.get("id") == val), None)
            defaults[defn.id] = {"option_id": str(val), "label": opt["label"] if opt else str(val)}
        elif ptype == PropertyType.STATUS.value and op == "equals" and val:
            for grp_name, opts in (defn.config.get("groups") or {}).items():
                opt = next((o for o in opts if o.get("id") == val), None)
                if opt is not None:
                    defaults[defn.id] = {"option_id": opt["id"], "label": opt["label"], "group": grp_name}
                    break
        elif ptype == PropertyType.STATUS.value and op == "group_is_set_to" and val:
            opts = (defn.config.get("groups") or {}).get(str(val)) or []
            if opts:
                first = opts[0]
                defaults[defn.id] = {"option_id": first["id"], "label": first["label"], "group": str(val)}
        elif ptype == PropertyType.MULTI_SELECT.value and op == "contains" and val:
            existing = list((defaults.get(defn.id) or {}).get("option_ids") or [])
            if str(val) not in existing:
                existing.append(str(val))
            defaults[defn.id] = {"option_ids": existing}
        elif ptype == PropertyType.PERSON.value and op in ("equals", "contains") and val:
            resolved = current_user_id if str(val).upper() == VAR_ME else str(val)
            if resolved:
                defaults[defn.id] = {"user_id": resolved, "user_ids": [resolved]}
        elif ptype == PropertyType.CHECKBOX.value and op == "equals":
            defaults[defn.id] = {"checked": bool(val)}
        elif ptype == PropertyType.NUMBER.value and op == "equals" and val is not None:
            defaults[defn.id] = {"number": float(val)}
        elif ptype == PropertyType.TEXT.value and op == "equals" and val is not None:
            defaults[defn.id] = {"text": str(val)}
        elif ptype == PropertyType.DATE.value and op in ("equals", "on_or_before", "on_or_after", "within") and val:
            token = str(val).upper()
            if token == VAR_TODAY:
                iso = now.date().isoformat()
            elif token == VAR_NOW:
                iso = now.replace(microsecond=0).isoformat()
            elif token == "$TOMORROW":
                iso = (now + timedelta(days=1)).date().isoformat()
            elif token in ("$NEXT_7_DAYS", "$PAST_WEEK"):
                iso = now.date().isoformat()
            else:
                iso = str(val)
            defaults[defn.id] = {"start": iso, "include_time": False}


def _apply_sorts(
    items: list[PageWithValues],
    sorts: tuple[SortRule, ...],
    defs: dict[str, PropertyDefinition],
) -> list[PageWithValues]:
    if not sorts:
        return list(items)
    result = list(items)
    for rule in reversed(sorts):
        defn = defs.get(rule.property_id)
        reverse = rule.direction.lower() == "desc"
        non_empty = [it for it in result if _sort_key(it, rule.property_id, defn) is not None]
        empty = [it for it in result if _sort_key(it, rule.property_id, defn) is None]
        non_empty.sort(key=lambda it: _sort_key(it, rule.property_id, defn), reverse=reverse)
        result = non_empty + empty
    return result


def _sort_key(item: PageWithValues, prop_id: str, defn: PropertyDefinition | None) -> Any:
    if defn is not None and defn.type == PropertyType.TITLE.value:
        return item.page.title.lower() if item.page.title else None
    if defn is not None and defn.type == PropertyType.ID.value:
        if item.page.task_seq is not None:
            return item.page.task_seq
        return item.page.task_code.lower() if item.page.task_code else None

    val = item.values.get(prop_id)
    if not val:
        return None
    ptype = defn.type if defn else ""

    if ptype == PropertyType.STATUS.value:
        grp = str(val.get("group") or "")
        grp_rank = _STATUS_GROUP_ORDER.get(grp, 99)
        label = str(val.get("label") or val.get("option_id") or "").lower()
        return (grp_rank, label)
    if ptype == PropertyType.SELECT.value:
        opt_id = val.get("option_id")
        if defn is not None:
            for idx, opt in enumerate(defn.config.get("options") or []):
                if opt.get("id") == opt_id:
                    return (opt.get("rank", idx), str(opt.get("label", "")).lower())
        return (0, str(val.get("label") or opt_id or "").lower())
    if ptype in (PropertyType.NUMBER.value, PropertyType.ROLLUP.value):
        num = val.get("number")
        return float(num) if num is not None else None
    if ptype == PropertyType.DATE.value:
        return str(val.get("start")) if val.get("start") else None
    if ptype == PropertyType.CHECKBOX.value:
        return 1 if val.get("checked") else 0
    if ptype == PropertyType.PERSON.value:
        return str(val.get("user_id") or "") or None
    return str(val.get("text") or val.get("label") or val.get("option_id") or "").lower() or None


def _build_groups(
    items: list[PageWithValues],
    group_cfg: GroupConfig,
    defs: dict[str, PropertyDefinition],
    aggregates_cfg: dict[str, AggregateFn],
) -> list[PageGroup]:
    defn = defs.get(group_cfg.property_id)
    buckets: OrderedDict[Any, tuple[str, list[PageWithValues]]] = OrderedDict()

    if defn is not None and defn.type == PropertyType.STATUS.value:
        for grp_name in ("todo", "in_progress", "complete"):
            for opt in (defn.config.get("groups") or {}).get(grp_name) or []:
                buckets[opt["id"]] = (opt["label"], [])
    elif defn is not None and defn.type == PropertyType.SELECT.value:
        for opt in defn.config.get("options") or []:
            buckets[opt["id"]] = (opt["label"], [])

    ungrouped: list[PageWithValues] = []
    for item in items:
        key, label = _group_key_and_label(item, group_cfg.property_id, defn)
        if key is None:
            ungrouped.append(item)
            continue
        if key not in buckets:
            buckets[key] = (label, [])
        buckets[key][1].append(item)

    result: list[PageGroup] = []
    for key, (label, bucket_pages) in buckets.items():
        if group_cfg.hide_empty_groups and not bucket_pages:
            continue
        result.append(
            PageGroup(
                key=key,
                label=label,
                pages=bucket_pages,
                aggregates=_compute_aggregates(bucket_pages, aggregates_cfg, defs),
            )
        )

    if ungrouped or (not group_cfg.hide_empty_groups and not result):
        result.append(
            PageGroup(
                key=None,
                label=_UNGROUPED_LABEL,
                pages=ungrouped,
                aggregates=_compute_aggregates(ungrouped, aggregates_cfg, defs),
            )
        )
    return result


def _group_key_and_label(
    item: PageWithValues, prop_id: str, defn: PropertyDefinition | None
) -> tuple[Any, str]:
    val = item.values.get(prop_id)
    if not val:
        return None, _UNGROUPED_LABEL
    ptype = defn.type if defn else ""
    if ptype in (PropertyType.STATUS.value, PropertyType.SELECT.value):
        oid = val.get("option_id")
        return (oid, str(val.get("label") or oid)) if oid else (None, _UNGROUPED_LABEL)
    if ptype == PropertyType.PERSON.value:
        uid = val.get("user_id") or ((val.get("user_ids") or [None])[0])
        return (uid, str(val.get("label") or uid)) if uid else (None, _UNGROUPED_LABEL)
    if ptype == PropertyType.CHECKBOX.value:
        checked = bool(val.get("checked"))
        return checked, ("Đã chọn" if checked else "Chưa chọn")
    if ptype == PropertyType.DATE.value:
        start = val.get("start")
        day = str(start)[:10] if start else None
        return (day, day) if day else (None, _UNGROUPED_LABEL)
    raw = val.get("text") or val.get("label") or val.get("number")
    return (raw, str(raw)) if raw not in (None, "") else (None, _UNGROUPED_LABEL)


def _compute_aggregates(
    items: list[PageWithValues],
    aggregates_cfg: dict[str, AggregateFn],
    defs: dict[str, PropertyDefinition],
) -> dict[str, Any]:
    out: dict[str, Any] = {}
    total = len(items)
    for prop_id, fn in aggregates_cfg.items():
        if isinstance(fn, str):
            fn = AggregateFn(fn)
        defn = defs.get(prop_id)
        if fn is AggregateFn.COUNT_ALL:
            out[prop_id] = total
            continue

        non_empty = [it for it in items if _has_value(it, prop_id, defn)]
        if fn is AggregateFn.COUNT_VALUES:
            out[prop_id] = len(non_empty)
        elif fn is AggregateFn.PERCENT_NOT_EMPTY:
            out[prop_id] = round(100.0 * len(non_empty) / total, 1) if total else 0.0
        elif fn is AggregateFn.PERCENT_EMPTY:
            out[prop_id] = round(100.0 * (total - len(non_empty)) / total, 1) if total else 0.0
        elif fn in (AggregateFn.SUM, AggregateFn.AVERAGE, AggregateFn.MIN, AggregateFn.MAX):
            nums = _extract_numbers(items, prop_id)
            if fn is AggregateFn.SUM:
                out[prop_id] = round(sum(nums), 4) if nums else 0
            elif fn is AggregateFn.AVERAGE:
                out[prop_id] = round(sum(nums) / len(nums), 2) if nums else None
            elif fn is AggregateFn.MIN:
                if nums:
                    out[prop_id] = min(nums)
                else:
                    dates = _extract_dates(items, prop_id)
                    out[prop_id] = min(dates) if dates else None
            elif fn is AggregateFn.MAX:
                if nums:
                    out[prop_id] = max(nums)
                else:
                    dates = _extract_dates(items, prop_id)
                    out[prop_id] = max(dates) if dates else None
        elif fn is AggregateFn.DATE_RANGE:
            dates = _extract_dates(items, prop_id)
            out[prop_id] = f"{min(dates)} → {max(dates)}" if dates else None
    return out


def _has_value(item: PageWithValues, prop_id: str, defn: PropertyDefinition | None) -> bool:
    if defn is not None and defn.type == PropertyType.TITLE.value:
        return bool(item.page.title.strip())
    if defn is not None and defn.type == PropertyType.ID.value:
        return bool(item.page.task_code)
    val = item.values.get(prop_id)
    if not val:
        return False
    if "number" in val:
        return val["number"] is not None
    if "checked" in val:
        return bool(val["checked"])
    if "option_ids" in val:
        return bool(val["option_ids"])
    if "user_ids" in val:
        return bool(val["user_ids"])
    return any(v not in (None, "", []) for v in val.values())


def _extract_numbers(items: list[PageWithValues], prop_id: str) -> list[float]:
    nums: list[float] = []
    for it in items:
        val = it.values.get(prop_id) or {}
        if "number" in val and val["number"] is not None:
            nums.append(float(val["number"]))
    return nums


def _extract_dates(items: list[PageWithValues], prop_id: str) -> list[str]:
    dates: list[str] = []
    for it in items:
        val = it.values.get(prop_id) or {}
        if val.get("start"):
            dates.append(str(val["start"])[:10])
        if val.get("end"):
            dates.append(str(val["end"])[:10])
    return dates
