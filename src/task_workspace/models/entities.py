"""Dataclass cho các bảng lõi (EP-01) — HỢP ĐỒNG DỮ LIỆU chung của cả nhóm; đổi phải báo nhóm.

Tên trường trùng tên cột MySQL để `RowModel.from_row` ánh xạ trực tiếp. Giá trị thuộc tính (`PropertyValue.value_json`)
dùng quy ước JSON trong `docs/data-contract.md` (vd. Status: `{"option_id", "label", "group"}`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from ._base import RowModel, json_field


@dataclass
class User(RowModel):
    id: str
    full_name: str
    email: str
    avatar_url: str | None = None
    role: str = "member"
    timezone: str = "Asia/Ho_Chi_Minh"
    is_active: bool = True


@dataclass
class DatabaseDef(RowModel):
    """Một bảng `databases` (đặt tên `DatabaseDef` để khỏi trùng `db.Database` là lớp kết nối)."""

    id: str
    workspace_id: str
    name: str
    created_by: str
    description: str | None = None
    icon: str | None = None
    id_prefix: str = "TASK"
    id_sequence: int = 0
    sub_items_enabled: bool = False
    dependencies_enabled: bool = False
    dependency_shift_mode: str = "shift_only_overlap"
    is_deleted: bool = False


@dataclass
class PropertyDefinition(RowModel):
    id: str
    database_id: str
    name: str
    slug: str
    type: str
    is_system: bool = False
    is_required: bool = False
    position: int = 0
    config: dict[str, Any] = json_field()


@dataclass
class Page(RowModel):
    """Một Task/Project (page_kind='record') hoặc trang Dashboard (database_id=None)."""

    id: str
    workspace_id: str
    created_by: str
    database_id: str | None = None
    parent_page_id: str | None = None
    page_kind: str = "record"
    title: str = ""
    task_code: str | None = None
    task_seq: int | None = None
    icon: str | None = None
    sort_order: float = 1000.0
    is_archived: bool = False
    is_deleted: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None


@dataclass
class PropertyValue(RowModel):
    id: str
    page_id: str
    property_id: str
    value_json: dict[str, Any] = json_field()
    val_date_start: datetime | None = None
    val_date_end: datetime | None = None


@dataclass
class PageBlock(RowModel):
    id: str
    page_id: str
    block_type: str = "paragraph"
    content: dict[str, Any] = json_field()
    position: float = 1000.0
    parent_block_id: str | None = None


@dataclass
class PageWithValues:
    """Một Page kèm giá trị thuộc tính, key = `property_definitions.id`. Đây là dạng dữ liệu UI/engine trao đổi."""

    page: Page
    values: dict[str, dict[str, Any]] = field(default_factory=dict)
