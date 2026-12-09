"""Tên sự kiện của UI + bus (mẫu Observer) để các thành phần giao tiếp mà không phụ thuộc lẫn nhau.

Handler được gọi đồng bộ trên luồng gọi `publish` → chỉ publish từ luồng UI
(xem mục "Đa luồng" trong docs/architecture.md; luồng nền phải dùng `widget.after(0, ...)`).
"""

from __future__ import annotations

from ..utils.event_bus import EventBus, Handler


class Events:
    """Tên sự kiện + payload (keyword args) — đây là hợp đồng giữa các thành viên."""

    DATABASE_SELECTED = "database.selected"  # database_id: str
    VIEW_CHANGED = "view.changed"  # database_id: str, view_id: str — đổi tab View
    VIEW_CONFIG_CHANGED = "view.config_changed"  # view_id: str — filter/sort/group/visibility đã đổi
    PAGES_CHANGED = "pages.changed"  # database_id: str — yêu cầu mọi View nạp lại dữ liệu
    PAGE_OPEN_REQUESTED = "page.open_requested"  # page_id: str, mode: OpenMode
    PAGE_UPDATED = "page.updated"  # page_id: str — thuộc tính/khối đã lưu (Peek ⇄ bảng đồng bộ tức thì)
    SCHEMA_CHANGED = "schema.changed"  # database_id: str — thêm/sửa/xoá/đổi kiểu cột
    STATUS_MESSAGE = "status.message"  # text: str
    THEME_CHANGED = "theme.changed"  # theme: str


__all__ = ["EventBus", "Events", "Handler"]
