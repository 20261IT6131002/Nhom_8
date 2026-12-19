"""Filter AST Engine"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from typing import Any

from ..exceptions import FilterError
from ..models import (
    VAR_ME,
    VAR_NEXT_7_DAYS,
    VAR_NOW,
    VAR_TODAY,
    BoolOp,
    FilterCondition,
    FilterGroup,
    PageWithValues,
    PropertyDefinition,
    PropertyType,
)

VAR_TOMORROW = "$TOMORROW"
VAR_YESTERDAY = "$YESTERDAY"
VAR_PAST_WEEK = "$PAST_WEEK"

_OPS_BY_TYPE: dict[str, list[str]] = {
    PropertyType.TITLE.value: ["equals", "not_equals", "contains", "not_contains", "is_empty", "is_not_empty"],
    PropertyType.TEXT.value: ["equals", "not_equals", "contains", "not_contains", "is_empty", "is_not_empty"],
    PropertyType.URL.value: ["equals", "not_equals", "contains", "not_contains", "is_empty", "is_not_empty"],
    PropertyType.ID.value: ["equals", "not_equals", "contains", "is_empty", "is_not_empty"],
    PropertyType.NUMBER.value: ["equals", "not_equals", "gt", "gte", "lt", "lte", "is_empty", "is_not_empty"],
    PropertyType.ROLLUP.value: ["equals", "not_equals", "gt", "gte", "lt", "lte", "is_empty", "is_not_empty"],
    PropertyType.CHECKBOX.value: ["equals", "is_empty", "is_not_empty"],
    PropertyType.STATUS.value: ["equals", "not_equals", "group_is_set_to", "group_is_not", "is_empty", "is_not_empty"],
    PropertyType.SELECT.value: ["equals", "not_equals", "is_empty", "is_not_empty"],
    PropertyType.MULTI_SELECT.value: ["contains", "not_contains", "is_empty", "is_not_empty"],
    PropertyType.PERSON.value: ["equals", "not_equals", "contains", "is_empty", "is_not_empty"],
    PropertyType.DATE.value: [
        "equals",
        "before",
        "on_or_before",
        "after",
        "on_or_after",
        "within",
        "is_empty",
        "is_not_empty",
    ],
    PropertyType.CREATED_TIME.value: ["before", "on_or_before", "after", "on_or_after", "within"],
    PropertyType.LAST_EDITED_TIME.value: ["before", "on_or_before", "after", "on_or_after", "within"],
    PropertyType.RELATION.value: ["contains", "not_contains", "is_empty", "is_not_empty"],
}


@dataclass(frozen=True)
class CompiledFilter:
    """Kết quả biên dịch: `sql` chỉ chứa placeholder `%s`; `params` theo đúng thứ tự."""

    sql: str
    params: tuple[Any, ...] = field(default_factory=tuple)


def _start_of_day(dt: datetime) -> datetime:
    return datetime.combine(dt.date(), time(0, 0, 0))


def _end_of_day(dt: datetime) -> datetime:
    return datetime.combine(dt.date(), time(23, 59, 59, 999000))


def _resolve_date_bounds(raw: Any, now: datetime) -> tuple[datetime, datetime]:
    """Quy đổi giá trị ngày (tĩnh hoặc biến tương đối) sang khoảng `(start_dt, end_dt)`."""
    if isinstance(raw, datetime):
        return _start_of_day(raw), _end_of_day(raw)
    if not isinstance(raw, str) or not raw.strip():
        raise FilterError(f"Giá trị ngày lọc không hợp lệ: {raw!r}")
    token = raw.strip()
    upper = token.upper()
    if upper == VAR_TODAY:
        return _start_of_day(now), _end_of_day(now)
    if upper == VAR_NOW:
        return now, now
    if upper == VAR_TOMORROW:
        tmr = now + timedelta(days=1)
        return _start_of_day(tmr), _end_of_day(tmr)
    if upper == VAR_YESTERDAY:
        yd = now - timedelta(days=1)
        return _start_of_day(yd), _end_of_day(yd)
    if upper == VAR_NEXT_7_DAYS:
        return _start_of_day(now), _end_of_day(now + timedelta(days=7))
    if upper == VAR_PAST_WEEK:
        return _start_of_day(now - timedelta(days=7)), _end_of_day(now)

    text = token[:-1] if token.endswith("Z") else token
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise FilterError(f"Định dạng ngày lọc không hợp lệ: {raw!r}") from exc
    if "T" in text or " " in text:
        return parsed, parsed
    return _start_of_day(parsed), _end_of_day(parsed)


def _resolve_user(value: Any, current_user_id: str | None) -> str:
    if isinstance(value, str) and value.strip().upper() == VAR_ME:
        if not current_user_id:
            raise FilterError("Bộ lọc dùng biến $ME nhưng chưa có current_user_id.")
        return current_user_id
    if not value:
        raise FilterError("Thiếu mã người dùng cho bộ lọc Person.")
    return str(value)


class FilterEngine:
    def supported_ops(self, definition: PropertyDefinition) -> list[str]:
        """Danh sách `op` cho kiểu thuộc tính — UI dùng để dựng ô chọn toán tử."""
        if definition is None:
            raise FilterError("Thiếu định nghĩa thuộc tính để lấy danh sách toán tử.")
        ptype = definition.type if isinstance(definition.type, str) else definition.type.value
        ops = _OPS_BY_TYPE.get(ptype)
        if ops is None:
            raise FilterError(f"Không hỗ trợ lọc trên kiểu thuộc tính: {ptype!r}")
        return list(ops)

    def compile(
        self,
        tree: FilterGroup,
        definitions: dict[str, PropertyDefinition],
        current_user_id: str | None,
        now: datetime | None = None,
    ) -> CompiledFilter:
        """Biên dịch cây điều kiện. Quy tắc"""
        if not tree or not tree.conditions:
            return CompiledFilter("", ())
        ref_now = now or datetime.now()
        sql, params = self._compile_group(tree, definitions, current_user_id, ref_now, is_root=True)
        return CompiledFilter(sql, tuple(params))

    def _compile_group(
        self,
        group: FilterGroup,
        definitions: dict[str, PropertyDefinition],
        current_user_id: str | None,
        now: datetime,
        *,
        is_root: bool,
    ) -> tuple[str, list[Any]]:
        parts: list[str] = []
        params: list[Any] = []
        for child in group.conditions:
            if isinstance(child, FilterGroup):
                sub_sql, sub_params = self._compile_group(child, definitions, current_user_id, now, is_root=False)
                if sub_sql:
                    parts.append(sub_sql)
                    params.extend(sub_params)
            else:
                c_sql, c_params = self._compile_condition(child, definitions, current_user_id, now)
                parts.append(c_sql)
                params.extend(c_params)

        if not parts:
            return "", []
        joined = f" {group.operator.value} ".join(parts)
        if not is_root and len(parts) > 1:
            return f"({joined})", params
        return joined, params

    def _compile_condition(
        self,
        cond: FilterCondition,
        definitions: dict[str, PropertyDefinition],
        current_user_id: str | None,
        now: datetime,
    ) -> tuple[str, list[Any]]:
        defn = definitions.get(cond.property_id)
        if defn is None:
            raise FilterError(f"Thuộc tính không tồn tại trong bộ lọc: {cond.property_id!r}")
        if cond.op not in self.supported_ops(defn):
            raise FilterError(f"Toán tử {cond.op!r} không hỗ trợ cho kiểu {defn.type!r}.")

        ptype = defn.type
        op = cond.op
        val = cond.value
        pid = cond.property_id

        if ptype == PropertyType.TITLE.value:
            return self._compile_direct_text("p.`title`", op, val)
        if ptype == PropertyType.ID.value:
            return self._compile_direct_text("p.`task_code`", op, val)
        if ptype == PropertyType.CREATED_TIME.value:
            return self._compile_direct_date("p.`created_at`", op, val, now)
        if ptype == PropertyType.LAST_EDITED_TIME.value:
            return self._compile_direct_date("p.`updated_at`", op, val, now)

        if ptype == PropertyType.RELATION.value:
            if op == "is_empty":
                return (
                    "NOT EXISTS (SELECT 1 FROM `page_relations` pr "
                    "WHERE pr.`relation_property_id` = %s AND pr.`source_page_id` = p.`id`)",
                    [pid],
                )
            if op == "is_not_empty":
                return (
                    "EXISTS (SELECT 1 FROM `page_relations` pr "
                    "WHERE pr.`relation_property_id` = %s AND pr.`source_page_id` = p.`id`)",
                    [pid],
                )
            clause = (
                "EXISTS (SELECT 1 FROM `page_relations` pr "
                "WHERE pr.`relation_property_id` = %s AND pr.`source_page_id` = p.`id` AND pr.`target_page_id` = %s)"
            )
            return (clause if op == "contains" else f"NOT {clause}"), [pid, str(val)]

        if op == "is_empty":
            return (
                "NOT EXISTS (SELECT 1 FROM `property_values` pv "
                "WHERE pv.`page_id` = p.`id` AND pv.`property_id` = %s)",
                [pid],
            )
        if op == "is_not_empty":
            return (
                "EXISTS (SELECT 1 FROM `property_values` pv "
                "WHERE pv.`page_id` = p.`id` AND pv.`property_id` = %s)",
                [pid],
            )

        if ptype == PropertyType.STATUS.value:
            if op == "equals":
                return (
                    "EXISTS (SELECT 1 FROM `property_values` pv "
                    "WHERE pv.`page_id` = p.`id` AND pv.`property_id` = %s AND pv.`val_option_id` = %s)",
                    [pid, str(val)],
                )
            if op == "not_equals":
                return (
                    "NOT EXISTS (SELECT 1 FROM `property_values` pv "
                    "WHERE pv.`page_id` = p.`id` AND pv.`property_id` = %s AND pv.`val_option_id` = %s)",
                    [pid, str(val)],
                )
            if op == "group_is_set_to":
                return (
                    "EXISTS (SELECT 1 FROM `property_values` pv "
                    "WHERE pv.`page_id` = p.`id` AND pv.`property_id` = %s AND pv.`val_status_group` = %s)",
                    [pid, str(val)],
                )
            if op == "group_is_not":
                return (
                    "NOT EXISTS (SELECT 1 FROM `property_values` pv "
                    "WHERE pv.`page_id` = p.`id` AND pv.`property_id` = %s AND pv.`val_status_group` = %s)",
                    [pid, str(val)],
                )

        if ptype == PropertyType.SELECT.value:
            sql = (
                "EXISTS (SELECT 1 FROM `property_values` pv "
                "WHERE pv.`page_id` = p.`id` AND pv.`property_id` = %s AND pv.`val_option_id` = %s)"
            )
            return (sql if op == "equals" else f"NOT {sql}"), [pid, str(val)]

        if ptype == PropertyType.MULTI_SELECT.value:
            sql = (
                "EXISTS (SELECT 1 FROM `property_values` pv "
                "WHERE pv.`page_id` = p.`id` AND pv.`property_id` = %s "
                "AND %s MEMBER OF (pv.`value_json`->'$.option_ids'))"
            )
            return (sql if op == "contains" else f"NOT {sql}"), [pid, str(val)]

        if ptype == PropertyType.PERSON.value:
            uid = _resolve_user(val, current_user_id)
            sql = (
                "EXISTS (SELECT 1 FROM `property_values` pv "
                "WHERE pv.`page_id` = p.`id` AND pv.`property_id` = %s "
                "AND (pv.`val_user_id` = %s OR %s MEMBER OF (pv.`value_json`->'$.user_ids')))"
            )
            return (f"NOT {sql}" if op == "not_equals" else sql), [pid, uid, uid]

        if ptype in (PropertyType.NUMBER.value, PropertyType.ROLLUP.value):
            try:
                num = float(val)
            except (TypeError, ValueError) as exc:
                raise FilterError(f"Giá trị số lọc không hợp lệ: {val!r}") from exc
            cmp_map = {"equals": "=", "not_equals": "<>", "gt": ">", "gte": ">=", "lt": "<", "lte": "<="}
            return (
                f"EXISTS (SELECT 1 FROM `property_values` pv "
                f"WHERE pv.`page_id` = p.`id` AND pv.`property_id` = %s AND pv.`val_number` {cmp_map[op]} %s)",
                [pid, num],
            )

        if ptype == PropertyType.CHECKBOX.value:
            return (
                "EXISTS (SELECT 1 FROM `property_values` pv "
                "WHERE pv.`page_id` = p.`id` AND pv.`property_id` = %s AND pv.`val_bool` = %s)",
                [pid, 1 if bool(val) else 0],
            )

        if ptype in (PropertyType.TEXT.value, PropertyType.URL.value):
            if op == "equals":
                return (
                    "EXISTS (SELECT 1 FROM `property_values` pv "
                    "WHERE pv.`page_id` = p.`id` AND pv.`property_id` = %s AND pv.`val_text` = %s)",
                    [pid, str(val)],
                )
            if op == "not_equals":
                return (
                    "NOT EXISTS (SELECT 1 FROM `property_values` pv "
                    "WHERE pv.`page_id` = p.`id` AND pv.`property_id` = %s AND pv.`val_text` = %s)",
                    [pid, str(val)],
                )
            like_val = f"%{val}%"
            sql = (
                "EXISTS (SELECT 1 FROM `property_values` pv "
                "WHERE pv.`page_id` = p.`id` AND pv.`property_id` = %s AND pv.`val_text` LIKE %s)"
            )
            return (sql if op == "contains" else f"NOT {sql}"), [pid, like_val]

        if ptype == PropertyType.DATE.value:
            start_dt, end_dt = _resolve_date_bounds(val, now)
            if op in ("equals", "within"):
                return (
                    "EXISTS (SELECT 1 FROM `property_values` pv "
                    "WHERE pv.`page_id` = p.`id` AND pv.`property_id` = %s "
                    "AND pv.`val_date_start` >= %s AND pv.`val_date_start` <= %s)",
                    [pid, start_dt, end_dt],
                )
            if op == "before":
                return (
                    "EXISTS (SELECT 1 FROM `property_values` pv "
                    "WHERE pv.`page_id` = p.`id` AND pv.`property_id` = %s AND pv.`val_date_start` < %s)",
                    [pid, start_dt],
                )
            if op == "on_or_before":
                return (
                    "EXISTS (SELECT 1 FROM `property_values` pv "
                    "WHERE pv.`page_id` = p.`id` AND pv.`property_id` = %s AND pv.`val_date_start` <= %s)",
                    [pid, end_dt],
                )
            if op == "after":
                return (
                    "EXISTS (SELECT 1 FROM `property_values` pv "
                    "WHERE pv.`page_id` = p.`id` AND pv.`property_id` = %s AND pv.`val_date_start` > %s)",
                    [pid, end_dt],
                )
            if op == "on_or_after":
                return (
                    "EXISTS (SELECT 1 FROM `property_values` pv "
                    "WHERE pv.`page_id` = p.`id` AND pv.`property_id` = %s AND pv.`val_date_start` >= %s)",
                    [pid, start_dt],
                )

        raise FilterError(f"Không biên dịch được điều kiện: {cond!r}")

    @staticmethod
    def _compile_direct_text(column: str, op: str, val: Any) -> tuple[str, list[Any]]:
        if op == "is_empty":
            return f"({column} IS NULL OR {column} = '')", []
        if op == "is_not_empty":
            return f"({column} IS NOT NULL AND {column} <> '')", []
        if op == "equals":
            return f"{column} = %s", [str(val)]
        if op == "not_equals":
            return f"({column} IS NULL OR {column} <> %s)", [str(val)]
        if op == "contains":
            return f"{column} LIKE %s", [f"%{val}%"]
        if op == "not_contains":
            return f"({column} IS NULL OR {column} NOT LIKE %s)", [f"%{val}%"]
        raise FilterError(f"Toán tử text không hợp lệ: {op!r}")

    @staticmethod
    def _compile_direct_date(column: str, op: str, val: Any, now: datetime) -> tuple[str, list[Any]]:
        start_dt, end_dt = _resolve_date_bounds(val, now)
        if op in ("equals", "within"):
            return f"({column} >= %s AND {column} <= %s)", [start_dt, end_dt]
        if op == "before":
            return f"{column} < %s", [start_dt]
        if op == "on_or_before":
            return f"{column} <= %s", [end_dt]
        if op == "after":
            return f"{column} > %s", [end_dt]
        if op == "on_or_after":
            return f"{column} >= %s", [start_dt]
        raise FilterError(f"Toán tử date không hợp lệ: {op!r}")

    def matches_page(
        self,
        tree: FilterGroup,
        item: PageWithValues,
        definitions: dict[str, PropertyDefinition],
        current_user_id: str | None,
        now: datetime | None = None,
    ) -> bool:
        """Đánh giá cây Filter trực tiếp trên bộ nhớ (dùng cho preview/mock hoặc hậu kiểm)."""
        if not tree or not tree.conditions:
            return True
        ref_now = now or datetime.now()
        results = [
            self.matches_page(child, item, definitions, current_user_id, ref_now)
            if isinstance(child, FilterGroup)
            else self._match_condition(child, item, definitions, current_user_id, ref_now)
            for child in tree.conditions
        ]
        return all(results) if tree.operator is BoolOp.AND else any(results)

    def _match_condition(
        self,
        cond: FilterCondition,
        item: PageWithValues,
        definitions: dict[str, PropertyDefinition],
        current_user_id: str | None,
        now: datetime,
    ) -> bool:
        defn = definitions.get(cond.property_id)
        if defn is None:
            raise FilterError(f"Thuộc tính không tồn tại trong bộ lọc: {cond.property_id!r}")
        ptype, op, val = defn.type, cond.op, cond.value
        raw = item.values.get(cond.property_id) or {}

        if ptype == PropertyType.TITLE.value:
            txt = item.page.title or ""
            return _match_text(txt, op, val)
        if ptype == PropertyType.ID.value:
            return _match_text(item.page.task_code or "", op, val)
        if op == "is_empty":
            return not bool(raw)
        if op == "is_not_empty":
            return bool(raw)

        if ptype == PropertyType.STATUS.value:
            if op == "equals":
                return raw.get("option_id") == val
            if op == "not_equals":
                return raw.get("option_id") != val
            if op == "group_is_set_to":
                return raw.get("group") == val
            if op == "group_is_not":
                return raw.get("group") != val
        if ptype == PropertyType.SELECT.value:
            return (raw.get("option_id") == val) if op == "equals" else (raw.get("option_id") != val)
        if ptype == PropertyType.MULTI_SELECT.value:
            opts = set(raw.get("option_ids") or [])
            return (str(val) in opts) if op == "contains" else (str(val) not in opts)
        if ptype == PropertyType.PERSON.value:
            uid = _resolve_user(val, current_user_id)
            uids = set(raw.get("user_ids") or [])
            if raw.get("user_id"):
                uids.add(str(raw["user_id"]))
            return (uid not in uids) if op == "not_equals" else (uid in uids)
        if ptype in (PropertyType.NUMBER.value, PropertyType.ROLLUP.value):
            if "number" not in raw or raw["number"] is None:
                return False
            actual, target = float(raw["number"]), float(val)
            return {
                "equals": actual == target,
                "not_equals": actual != target,
                "gt": actual > target,
                "gte": actual >= target,
                "lt": actual < target,
                "lte": actual <= target,
            }[op]
        if ptype == PropertyType.CHECKBOX.value:
            return bool(raw.get("checked")) == bool(val)
        if ptype in (PropertyType.TEXT.value, PropertyType.URL.value):
            return _match_text(str(raw.get("text") or ""), op, val)
        if ptype == PropertyType.DATE.value:
            start_str = raw.get("start")
            if not start_str:
                return False
            actual_dt = _resolve_date_bounds(str(start_str), now)[0]
            start_dt, end_dt = _resolve_date_bounds(val, now)
            return {
                "equals": start_dt <= actual_dt <= end_dt,
                "within": start_dt <= actual_dt <= end_dt,
                "before": actual_dt < start_dt,
                "on_or_before": actual_dt <= end_dt,
                "after": actual_dt > end_dt,
                "on_or_after": actual_dt >= start_dt,
            }[op]
        return True


def _match_text(actual: str, op: str, val: Any) -> bool:
    if op == "is_empty":
        return actual == ""
    if op == "is_not_empty":
        return actual != ""
    target = str(val or "")
    if op == "equals":
        return actual == target
    if op == "not_equals":
        return actual != target
    if op == "contains":
        return target.lower() in actual.lower()
    if op == "not_contains":
        return target.lower() not in actual.lower()
    return False
