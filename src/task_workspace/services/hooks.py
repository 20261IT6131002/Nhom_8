"""Hook nghiệp vụ: cách (CRUD) "báo" cho (Rollup, Automation, Graph) mà không phụ thuộc lẫn nhau."""

from __future__ import annotations

from ..utils.event_bus import EventBus


class Hooks:
    PAGE_ADDED = "page.added"
    PAGE_DELETED = "page.deleted"
    PROPERTY_EDITED = "property.edited"
    RELATION_CHANGED = "relation.changed"
    DATES_CHANGED = "dates.changed"


HookBus = EventBus
