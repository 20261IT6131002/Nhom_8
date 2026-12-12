"""Hook nghiệp vụ: cách TV-04 (CRUD) "báo" cho TV-05 (Rollup, Automation, Graph) mà không phụ thuộc lẫn nhau.

TV-04 phát sự kiện SAU khi ghi DB thành công; TV-05 đăng ký lắng nghe trong `bootstrap.build_container()`.
Mọi payload là keyword args — đây là hợp đồng chung, đổi phải báo nhóm.
"""

from __future__ import annotations

from ..utils.event_bus import EventBus


class Hooks:
    PAGE_ADDED = "page.added"  # page: Page, depth: int = 0, template_id: str | None = None
    PAGE_DELETED = "page.deleted"  # page_id: str, database_id: str
    # page_id, database_id, property_id: str; old: dict | None; new: dict; depth: int = 0
    PROPERTY_EDITED = "property.edited"
    RELATION_CHANGED = "relation.changed"  # relation_property_id, source_page_id, target_page_id: str; linked: bool
    DATES_CHANGED = "dates.changed"  # page_id: str, database_id: str (kích hoạt Auto-shift dates)


HookBus = EventBus
