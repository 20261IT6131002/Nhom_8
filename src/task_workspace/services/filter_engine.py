"""Compile Filter ASTs to parameterized MySQL predicates (API-04).

The allowed operators and relative date semantics are adapted from the existing
``tv04_backend.query_engine`` implementation to the current model contract.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from ..exceptions import FilterError
from ..models import FilterCondition, FilterGroup, PropertyDefinition


@dataclass(frozen=True)
class CompiledFilter:
    sql: str
    params: tuple[Any, ...] = field(default_factory=tuple)


_TEXT_OPS = (
    "equals",
    "not_equals",
    "contains",
    "does_not_contain",
    "starts_with",
    "ends_with",
    "is_empty",
    "is_not_empty",
)
_COMPARE_OPS = (
    "equals",
    "not_equals",
    "gt",
    "gte",
    "lt",
    "lte",
    "greater_than",
    "less_than",
    "is_less_than",
    "is_greater_than",
    "is_at_least",
    "is_at_most",
    "on_or_before",
    "on_or_after",
    "is_empty",
    "is_not_empty",
)
_DATE_OPS = (
    "equals",
    "not_equals",
    "before",
    "after",
    "on_or_before",
    "on_or_after",
    "is_on_or_before",
    "is_on_or_after",
    "today",
    "tomorrow",
    "yesterday",
    "past_week",
    "next_7_days",
    "within",
    "is_empty",
    "is_not_empty",
)
_SELECT_OPS = ("equals", "not_equals", "is", "is_not", "is_empty", "is_not_empty")
_MULTI_OPS = ("contains", "does_not_contain", "contains_any", "contains_all", "is_empty", "is_not_empty")
_PERSON_OPS = (
    "equals",
    "not_equals",
    "is",
    "is_not",
    "contains",
    "does_not_contain",
    "contains_any",
    "is_empty",
    "is_not_empty",
)
_BOOL_OPS = ("equals", "is", "is_empty", "is_not_empty")


class FilterEngine:
    def compile(
        self,
        tree: FilterGroup,
        definitions: dict[str, PropertyDefinition],
        current_user_id: str | None,
        now: datetime | None = None,
    ) -> CompiledFilter:
        if not isinstance(tree, FilterGroup):
            raise FilterError("Filter phải là FilterGroup.")
        instant = now or datetime.now(timezone(timedelta(hours=7))).replace(tzinfo=None)
        sql, params = self._group(tree, definitions, current_user_id, instant)
        return CompiledFilter(sql, tuple(params))

    def supported_ops(self, definition: PropertyDefinition) -> list[str]:
        kind = definition.type
        if kind in {"title", "text", "url"}:
            return list(_TEXT_OPS)
        if kind == "number":
            return list(_COMPARE_OPS)
        if kind == "date":
            return list(_DATE_OPS)
        if kind in {"select", "status"}:
            return list(_SELECT_OPS + (("group_is", "group_is_not") if kind == "status" else ()))
        if kind == "multi_select":
            return list(_MULTI_OPS)
        if kind in {"person", "relation"}:
            return list(_PERSON_OPS)
        if kind == "checkbox":
            return list(_BOOL_OPS)
        if kind in {"id", "created_time", "last_edited_time"}:
            return list(_TEXT_OPS if kind == "id" else _DATE_OPS)
        return []

    def _group(
        self,
        group: FilterGroup,
        definitions: dict[str, PropertyDefinition],
        user_id: str | None,
        now: datetime,
    ) -> tuple[str, list[Any]]:
        op = getattr(group.operator, "value", group.operator)
        op = str(op).upper()
        if op not in {"AND", "OR"}:
            raise FilterError("BoolOp chỉ nhận AND hoặc OR.")
        if not group.conditions:
            return "1=1", []
        parts, params = [], []
        for node in group.conditions:
            if isinstance(node, FilterGroup):
                sql, values = self._group(node, definitions, user_id, now)
            elif isinstance(node, FilterCondition):
                sql, values = self._condition(node, definitions, user_id, now)
            else:
                raise FilterError("Filter AST chứa node không hợp lệ.")
            parts.append(f"({sql})")
            params.extend(values)
        return f" {op} ".join(parts), params

    def _condition(
        self,
        condition: FilterCondition,
        definitions: dict[str, PropertyDefinition],
        user_id: str | None,
        now: datetime,
    ) -> tuple[str, list[Any]]:
        definition = definitions.get(condition.property_id)
        if definition is None:
            raise FilterError(f"Không tìm thấy thuộc tính {condition.property_id}.")
        kind = definition.type
        op = condition.op.lower()
        supported = self.supported_ops(definition)
        if op not in supported:
            raise FilterError(f"Toán tử {op!r} không hỗ trợ cho kiểu {kind!r}.")
        value = self._resolve_user_var(condition.value, user_id)
        if kind in {"title", "id", "created_time", "last_edited_time"}:
            column = {
                "title": "p.title",
                "id": "p.task_code",
                "created_time": "p.created_at",
                "last_edited_time": "p.updated_at",
            }[kind]
            if op in {"is_empty", "is_not_empty"}:
                sql = f"COALESCE({column}, '') = ''" if op == "is_empty" else f"COALESCE({column}, '') <> ''"
                return sql, []
            if kind in {"created_time", "last_edited_time"}:
                return self._date_condition(column, op, value, now)
            return self._text_condition(column, op, value)
        if op in {"is_empty", "is_not_empty"}:
            if kind == "relation":
                exists = (
                    "EXISTS (SELECT 1 FROM page_relations pr "
                    "WHERE pr.source_page_id = p.id AND pr.relation_property_id = %s)"
                )
                return (f"NOT ({exists})" if op == "is_empty" else exists), [condition.property_id]
            extra = ""
            if kind in {"text", "url"}:
                extra = " AND COALESCE(pv.val_text, '') <> ''"
            elif kind == "date":
                extra = " AND pv.val_date_start IS NOT NULL"
            elif kind == "multi_select":
                extra = " AND JSON_LENGTH(pv.value_json->'$.option_ids') > 0"
            elif kind == "person":
                extra = " AND (JSON_LENGTH(pv.value_json->'$.user_ids') > 0 OR COALESCE(pv.val_user_id, '') <> '')"
            exists = (
                "EXISTS (SELECT 1 FROM property_values pv "
                f"WHERE pv.page_id = p.id AND pv.property_id = %s{extra})"
            )
            return (f"NOT ({exists})" if op == "is_empty" else exists), [condition.property_id]
        if kind in {"text", "url"}:
            return self._text_condition("pv.val_text", op, value, property_id=condition.property_id)
        if kind in {"number", "checkbox"}:
            column = "val_number" if kind == "number" else "val_bool"
            comparator = {
                "equals": "=",
                "is": "=",
                "not_equals": "<>",
                "gt": ">",
                "greater_than": ">",
                "is_greater_than": ">",
                "gte": ">=",
                "is_at_least": ">=",
                "lt": "<",
                "less_than": "<",
                "is_less_than": "<",
                "lte": "<=",
                "is_at_most": "<=",
            }.get(op)
            if comparator is None:
                raise FilterError(f"Toán tử {op!r} không hợp lệ.")
            return self._exists(condition.property_id, column, comparator, value)
        if kind in {"select", "status"}:
            if op in {"group_is", "group_is_not"}:
                column, actual = "val_status_group", value
            else:
                column, actual = "val_option_id", self._option_id(definition, value)
            comparator = "<>" if op in {"not_equals", "is_not", "group_is_not"} else "="
            if op == "group_is_not":
                return (
                    "EXISTS (SELECT 1 FROM property_values pv WHERE pv.page_id = p.id "
                    "AND pv.property_id = %s AND COALESCE(pv.val_status_group, '') <> %s)",
                    [condition.property_id, actual],
                )
            return self._exists(condition.property_id, column, comparator, actual)
        if kind == "date":
            return self._date_condition("val_date_start", op, value, now, condition.property_id)
        if kind == "relation":
            items = value if isinstance(value, list) else [value]
            if not items or any(item is None for item in items):
                raise FilterError("relation filter cần page id.")
            joiner = " AND " if op == "contains_all" else " OR "
            inner = joiner.join("pr.target_page_id = %s" for _ in items)
            exists = (
                "EXISTS (SELECT 1 FROM page_relations pr WHERE pr.source_page_id = p.id "
                f"AND pr.relation_property_id = %s AND ({inner}))"
            )
            negate = op in {"does_not_contain", "not_equals", "is_not"}
            return (f"NOT {exists}" if negate else exists), [condition.property_id, *items]
        if kind in {"multi_select", "person"}:
            array_key = "option_ids" if kind == "multi_select" else "user_ids"
            items = value if isinstance(value, list) else [value]
            if not items or any(item is None for item in items):
                raise FilterError(f"{kind} filter cần ít nhất một giá trị.")
            pred = [f"%s MEMBER OF (pv.value_json->'$.{array_key}')" for _ in items]
            joiner = " AND " if op == "contains_all" else " OR "
            exists = (
                "EXISTS (SELECT 1 FROM property_values pv WHERE pv.page_id = p.id "
                f"AND pv.property_id = %s AND ({joiner.join(pred)}))"
            )
            negate = op in {"does_not_contain", "not_equals", "is_not"}
            return (f"NOT {exists}" if negate else exists), [condition.property_id, *items]
        raise FilterError(f"Kiểu thuộc tính {kind!r} chưa hỗ trợ.")

    @staticmethod
    def _resolve_user_var(value: Any, user_id: str | None) -> Any:
        if isinstance(value, str) and value.upper() == "$ME":
            if not user_id:
                raise FilterError("Điều kiện $ME cần người dùng hiện tại.")
            return user_id
        if isinstance(value, list):
            resolved = []
            for item in value:
                if isinstance(item, str) and item.upper() == "$ME":
                    if not user_id:
                        raise FilterError("Điều kiện $ME cần người dùng hiện tại.")
                    resolved.append(user_id)
                else:
                    resolved.append(item)
            return resolved
        return value

    @staticmethod
    def _exists(property_id: str, column: str, comparator: str, value: Any) -> tuple[str, list[Any]]:
        return (
            f"EXISTS (SELECT 1 FROM property_values pv WHERE pv.page_id = p.id "
            f"AND pv.property_id = %s AND pv.{column} {comparator} %s)",
            [property_id, value],
        )

    def _text_condition(
        self, column: str, op: str, value: Any, property_id: str | None = None
    ) -> tuple[str, list[Any]]:
        comparator = {
            "equals": "=",
            "is": "=",
            "not_equals": "<>",
            "is_not": "<>",
            "contains": "LIKE",
            "does_not_contain": "NOT LIKE",
            "starts_with": "LIKE",
            "ends_with": "LIKE",
        }.get(op)
        if comparator is None:
            raise FilterError(f"Toán tử {op!r} không hợp lệ cho văn bản.")
        if op in {"contains", "does_not_contain"}:
            value = f"%{value}%"
        elif op == "starts_with":
            value = f"{value}%"
        elif op == "ends_with":
            value = f"%{value}"
        if property_id:
            return (
                f"EXISTS (SELECT 1 FROM property_values pv WHERE pv.page_id = p.id "
                f"AND pv.property_id = %s AND {column} {comparator} %s)",
                [property_id, value],
            )
        return f"{column} {comparator} %s", [value]

    def _date_condition(
        self, column: str, op: str, value: Any, now: datetime, property_id: str | None = None
    ) -> tuple[str, list[Any]]:
        today = now.date()
        token = value.upper() if isinstance(value, str) else None
        if token == "$NOW":
            comparator = {
                "equals": "=",
                "not_equals": "<>",
                "before": "<",
                "after": ">",
                "on_or_before": "<=",
                "is_on_or_before": "<=",
                "on_or_after": ">=",
                "is_on_or_after": ">=",
            }.get(op, "=")
            if property_id:
                return self._exists(property_id, column, comparator, now)
            return f"{column} {comparator} %s", [now]
        range_ops = {"today", "tomorrow", "yesterday", "past_week", "next_7_days", "within"}
        range_tokens = {"$TODAY", "$TOMORROW", "$NEXT_7_DAYS", "$PAST_WEEK"}
        if op in range_ops or token in range_tokens:
            if token == "$TODAY" or op == "today":
                start, end = today, today
            elif token == "$TOMORROW" or op == "tomorrow":
                start = end = today + timedelta(days=1)
            elif op == "yesterday":
                start = end = today - timedelta(days=1)
            elif token == "$NEXT_7_DAYS" or op == "next_7_days":
                start, end = today, today + timedelta(days=7)
            elif token == "$PAST_WEEK" or op == "past_week":
                start, end = today - timedelta(days=7), today
            elif isinstance(value, (list, tuple)) and len(value) == 2:
                start, end = value
            elif isinstance(value, dict) and value.get("start") and value.get("end"):
                start, end = value["start"], value["end"]
            else:
                raise FilterError("Date range cần khoảng ngày hợp lệ.")
            start_dt, end_dt = self._day(start, end)
            if op == "before":
                if property_id:
                    return self._exists(property_id, column, "<", start_dt)
                return f"{column} < %s", [start_dt]
            if op == "after":
                if property_id:
                    return self._exists(property_id, column, ">", end_dt)
                return f"{column} > %s", [end_dt]
            if op in {"on_or_before", "is_on_or_before"}:
                if property_id:
                    return self._exists(property_id, column, "<=", end_dt)
                return f"{column} <= %s", [end_dt]
            if op in {"on_or_after", "is_on_or_after"}:
                if property_id:
                    return self._exists(property_id, column, ">=", start_dt)
                return f"{column} >= %s", [start_dt]
            if property_id:
                sql, params = self._exists_range(property_id, column, start_dt, end_dt)
            else:
                sql, params = f"{column} BETWEEN %s AND %s", [start_dt, end_dt]
            return (f"NOT ({sql})" if op == "not_equals" else sql), params
        comparator = {
            "equals": "=",
            "not_equals": "<>",
            "before": "<",
            "after": ">",
            "on_or_before": "<=",
            "is_on_or_before": "<=",
            "on_or_after": ">=",
            "is_on_or_after": ">=",
        }.get(op)
        if comparator is None:
            raise FilterError(f"Toán tử Date {op!r} không hợp lệ.")
        is_date_only = (isinstance(value, str) and len(value) == 10) or (
            isinstance(value, date) and not isinstance(value, datetime)
        )
        if is_date_only and op in {"equals", "not_equals"}:
            start_dt, end_dt = self._day(value, value)
            if property_id:
                sql, params = self._exists_range(property_id, column, start_dt, end_dt)
            else:
                sql, params = f"{column} BETWEEN %s AND %s", [start_dt, end_dt]
            return (f"NOT ({sql})" if op == "not_equals" else sql), params
        if isinstance(value, str) and len(value) == 10:
            try:
                parsed = date.fromisoformat(value)
            except ValueError as error:
                raise FilterError("Ngày lọc không hợp lệ.") from error
            value = datetime.combine(
                parsed, time.max if op in {"on_or_before", "is_on_or_before", "after"} else time.min
            )
        elif isinstance(value, str):
            try:
                parsed_dt = datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
            except ValueError as error:
                raise FilterError("Ngày lọc không hợp lệ.") from error
            value = parsed_dt
        if isinstance(value, date) and not isinstance(value, datetime):
            value = datetime.combine(value, time.max if comparator in {"<", "<="} else time.min)
        if property_id:
            return self._exists(property_id, column, comparator, value)
        return f"{column} {comparator} %s", [value]

    @staticmethod
    def _day(start: Any, end: Any) -> tuple[datetime, datetime]:
        def parse(value: Any) -> date:
            if isinstance(value, datetime):
                return value.date()
            if isinstance(value, date):
                return value
            try:
                return date.fromisoformat(str(value)[:10])
            except ValueError as error:
                raise FilterError("Ngày lọc không hợp lệ.") from error

        first, last = parse(start), parse(end)
        if first > last:
            raise FilterError("Ngày bắt đầu phải trước ngày kết thúc.")
        return datetime.combine(first, time.min), datetime.combine(last, time.max)

    def _exists_range(self, property_id: str | None, column: str, start: Any, end: Any) -> tuple[str, list[Any]]:
        if property_id is None:
            raise FilterError("Date filter cần property_id.")
        return (
            f"EXISTS (SELECT 1 FROM property_values pv WHERE pv.page_id = p.id "
            f"AND pv.property_id = %s AND pv.{column} >= %s AND pv.{column} <= %s)",
            [property_id, start, end],
        )

    @staticmethod
    def _option_id(definition: PropertyDefinition, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        config = definition.config or {}
        options = (
            config.get("options", [])
            if definition.type == "select"
            else [option for items in (config.get("groups") or {}).values() for option in items]
        )
        match = next(
            (
                option
                for option in options
                if option.get("id") == value or str(option.get("label", "")).casefold() == value.casefold()
            ),
            None,
        )
        return match.get("id") if match else value
