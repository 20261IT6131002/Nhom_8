"""Cấu hình góc nhìn (EP-02) và bộ máy truy vấn (EP-03): `database_views` + Filter AST / Sort / Group / Aggregate.

JSON lưu trong các cột `filter_config`, `sort_config`, `group_config`, `aggregate_config` của `database_views`
khớp với `to_json()/from_json()` ở đây (xem seed `database/02_seed_data_mysql.sql`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from ._base import RowModel, json_field
from .enums import LayoutType

# ----- biến động trong giá trị lọc (UC-03.1, UC-02.2) -----
VAR_ME = "$ME"
VAR_TODAY = "$TODAY"
VAR_NOW = "$NOW"
VAR_NEXT_7_DAYS = "$NEXT_7_DAYS"
VARIABLES = (VAR_ME, VAR_TODAY, VAR_NOW, VAR_NEXT_7_DAYS)


class BoolOp(str, Enum):
    AND = "AND"
    OR = "OR"


@dataclass(frozen=True)
class FilterCondition:
    """Một điều kiện lá: `property_id` + toán tử (`op`) + giá trị.

    `op` theo kiểu thuộc tính, vd. `equals`, `not_equals`, `contains`, `is_empty`, `group_is_set_to`, `group_is_not`
    (Status), `before`, `on_or_before`, `after`, `within` (Date, kèm `$TODAY`/`$NEXT_7_DAYS`), `gt`, `lt` (Number).
    Danh sách đầy đủ do TV-04 chốt ở API-04 và ghi vào `docs/data-contract.md`.
    """

    property_id: str
    op: str
    value: Any = None

    def to_json(self) -> dict[str, Any]:
        return {"property_id": self.property_id, "op": self.op, "value": self.value}


@dataclass(frozen=True)
class FilterGroup:
    """Nhóm điều kiện lồng nhau nối bằng AND/OR (Filter group)."""

    operator: BoolOp = BoolOp.AND
    conditions: tuple[FilterCondition | FilterGroup, ...] = ()

    def to_json(self) -> dict[str, Any]:
        return {"operator": self.operator.value, "conditions": [c.to_json() for c in self.conditions]}

    @classmethod
    def from_json(cls, data: dict[str, Any] | None) -> FilterGroup:
        """Giải mã `filter_config`; None/rỗng → nhóm rỗng (không lọc). Sai cấu trúc → `ValueError`."""
        if not data:
            return cls()
        operator = BoolOp(str(data.get("operator", "AND")).upper())
        children: list[FilterCondition | FilterGroup] = []
        for item in data.get("conditions", []):
            if "conditions" in item:
                children.append(cls.from_json(item))
            elif "property_id" in item and "op" in item:
                children.append(FilterCondition(item["property_id"], item["op"], item.get("value")))
            else:
                raise ValueError(f"Điều kiện lọc sai cấu trúc: {item!r}")
        return cls(operator, tuple(children))


@dataclass(frozen=True)
class SortRule:
    property_id: str
    direction: str = "asc"  # "asc" | "desc"

    def to_json(self) -> dict[str, Any]:
        return {"property_id": self.property_id, "direction": self.direction}


@dataclass(frozen=True)
class GroupConfig:
    property_id: str
    hide_empty_groups: bool = False


class AggregateFn(str, Enum):
    """Hàm dòng Calculate chân cột (US-03.2)."""

    COUNT_ALL = "count_all"
    COUNT_VALUES = "count_values"
    PERCENT_EMPTY = "percent_empty"
    PERCENT_NOT_EMPTY = "percent_not_empty"
    SUM = "sum"
    AVERAGE = "average"
    MIN = "min"
    MAX = "max"
    DATE_RANGE = "date_range"


@dataclass(frozen=True)
class ViewQuery:
    """Yêu cầu truy vấn đầy đủ của một View — đầu vào của Filter/Sort/Group Engine (TV-04)."""

    database_id: str
    filter: FilterGroup = field(default_factory=FilterGroup)
    sorts: tuple[SortRule, ...] = ()
    group: GroupConfig | None = None
    aggregates: dict[str, AggregateFn] = field(default_factory=dict)  # property_id -> hàm
    current_user_id: str | None = None  # giá trị của `$ME`


@dataclass
class DatabaseView(RowModel):
    id: str
    database_id: str
    name: str
    created_by: str
    layout_type: str = LayoutType.TABLE.value
    host_page_id: str | None = None
    is_linked_view: bool = False
    position: int = 0
    is_default: bool = False
    view_config: dict[str, Any] = json_field()
    filter_config: dict[str, Any] | None = json_field(default_factory=lambda: None)
    sort_config: list[dict[str, Any]] | None = json_field(default_factory=lambda: None)
    group_config: dict[str, Any] | None = json_field(default_factory=lambda: None)
    aggregate_config: dict[str, str] | None = json_field(default_factory=lambda: None)

    def to_query(self, current_user_id: str | None = None) -> ViewQuery:
        """Dựng `ViewQuery` từ các cột JSON của View."""
        group = self.group_config
        return ViewQuery(
            database_id=self.database_id,
            filter=FilterGroup.from_json(self.filter_config),
            sorts=tuple(SortRule(s["property_id"], s.get("direction", "asc")) for s in (self.sort_config or [])),
            group=GroupConfig(group["property_id"], bool(group.get("hide_empty_groups"))) if group else None,
            aggregates={pid: AggregateFn(fn) for pid, fn in (self.aggregate_config or {}).items()},
            current_user_id=current_user_id,
        )
