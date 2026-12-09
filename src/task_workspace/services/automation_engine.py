"""Automation Rule Engine — chủ sở hữu: TV-05 (ENG-05, UC-05.2)."""

from __future__ import annotations

from ..models import DatabaseAutomation
from ..repositories import AutomationRepository
from ..utils.event_bus import EventBus
from .database_service import PageService


class AutomationEngine:
    """Lắng nghe `Hooks.PAGE_ADDED` / `Hooks.PROPERTY_EDITED`, tìm quy tắc khớp và thực thi hành động dây chuyền."""

    def __init__(self, automations: AutomationRepository, pages: PageService, hooks: EventBus) -> None:
        self._automations, self._pages, self._hooks = automations, pages, hooks

    def attach(self) -> None:
        raise NotImplementedError("ENG-05")

    def matches(self, automation: DatabaseAutomation, old: dict | None, new: dict | None) -> bool:
        """Điều kiện kích hoạt: Page added, hoặc Property edited sang giá trị xác định (vd. Status → nhóm Complete).
        Hàm thuần → dễ test."""
        raise NotImplementedError("ENG-05")

    def execute(
        self, automation: DatabaseAutomation, page_id: str, depth: int = 0, correlation_id: str | None = None
    ) -> None:
        """Thực thi các action (`edit_property` với giá trị tĩnh/`$NOW`/`$TODAY`/người kích hoạt, `add_page_to`,
        `edit_pages_in`). Mỗi lần ghi lại `automation_execution_logs`. Khi `depth >= max_recursion_depth` thì ghi
        `skipped_loop_limit` và dừng (ngắt mạch, UC-05.2 E1), KHÔNG treo vòng lặp vô hạn."""
        raise NotImplementedError("ENG-05")
