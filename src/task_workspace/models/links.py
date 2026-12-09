"""Bảng quan hệ (EP-04) và tự động hoá (EP-05)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from ._base import RowModel, json_field


@dataclass
class PageRelation(RowModel):
    id: str
    relation_property_id: str
    source_page_id: str
    target_page_id: str
    position: int = 0


@dataclass
class TaskDependency(RowModel):
    """`blocking_page_id` chặn `blocked_page_id` (Blocking / Blocked by)."""

    id: str
    database_id: str
    blocking_page_id: str
    blocked_page_id: str
    dependency_type: str = "finish_to_start"
    lag_days: int = 0


@dataclass
class DatabaseTemplate(RowModel):
    id: str
    database_id: str
    name: str
    created_by: str
    icon: str | None = None
    is_default: bool = False
    default_properties: dict[str, Any] = json_field()  # {property_id: value_json}
    template_blocks: list[dict[str, Any]] = json_field(default_factory=list)


@dataclass
class RecurringSchedule(RowModel):
    id: str
    database_id: str
    template_id: str
    frequency: str
    next_run_at: datetime
    created_by: str
    interval_value: int = 1
    days_of_week: list[str] | None = json_field(default_factory=lambda: None)  # ["MON", "WED"]
    day_of_month: int | None = None
    month_of_year: int | None = None
    run_time: Any = None  # datetime.time hoặc timedelta tuỳ driver
    timezone: str = "Asia/Ho_Chi_Minh"
    is_active: bool = True
    last_run_at: datetime | None = None


@dataclass
class DatabaseAutomation(RowModel):
    id: str
    database_id: str
    name: str
    trigger_type: str
    created_by: str
    description: str | None = None
    is_active: bool = True
    trigger_config: dict[str, Any] = json_field()
    actions_config: list[dict[str, Any]] = json_field(default_factory=list)
    max_recursion_depth: int = 3
    execution_count: int = 0
