"""Tên sự kiện của UI + bus (mẫu Observer) để các thành phần giao tiếp mà không phụ thuộc lẫn nhau."""

from __future__ import annotations

from ..utils.event_bus import EventBus, Handler


class Events:
    """Tên sự kiện + payload (keyword args) — đây là hợp đồng giữa các thành viên."""

    DATABASE_SELECTED = "database.selected"
    VIEW_CHANGED = "view.changed"
    VIEW_CONFIG_CHANGED = "view.config_changed"
    PAGES_CHANGED = "pages.changed"
    PAGE_OPEN_REQUESTED = "page.open_requested"
    PAGE_UPDATED = "page.updated"
    SCHEMA_CHANGED = "schema.changed"
    STATUS_MESSAGE = "status.message"
    THEME_CHANGED = "theme.changed"


__all__ = ["EventBus", "Events", "Handler"]
