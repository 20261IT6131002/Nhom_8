"""Automation Rule Engine — chủ sở hữu: TV-05 (ENG-05, UC-05.2)."""

from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from typing import Any

from ..models import DatabaseAutomation, TriggerType
from ..repositories import AutomationRepository
from ..utils.event_bus import EventBus
from ..utils.ids import new_id
from .database_service import PageService
from .hooks import Hooks

logger = logging.getLogger(__name__)


def _matches_condition(val: Any, operator: str, target: Any) -> bool:
    if val is None:
        return False
    if operator == "group_is_set_to":
        return isinstance(val, dict) and val.get("group") == target
    # is_set_to / equals
    if isinstance(val, dict):
        return (
            val.get("option_id") == target
            or val.get("label") == target
            or val.get("checked") == target
            or val.get("text") == target
            or val.get("number") == target
            or val.get("user_id") == target
            or val.get("value") == target
        )
    return val == target


class AutomationEngine:
    """Lắng nghe `Hooks.PAGE_ADDED` / `Hooks.PROPERTY_EDITED`, tìm quy tắc khớp và thực thi hành động dây chuyền."""

    def __init__(self, automations: AutomationRepository, pages: PageService, hooks: EventBus) -> None:
        self._automations, self._pages, self._hooks = automations, pages, hooks

    def attach(self) -> None:
        self._hooks.subscribe(Hooks.PAGE_ADDED, self._on_page_added)
        self._hooks.subscribe(Hooks.PROPERTY_EDITED, self._on_property_edited)

    def _on_page_added(self, page, depth: int = 0, correlation_id: str | None = None, **_kw) -> None:
        if not page.database_id:
            return
        rules = self._automations.list_active(page.database_id, TriggerType.PAGE_ADDED)
        for rule in rules:
            if self.matches(rule, None, {}):
                self.execute(rule, page.id, depth=depth, correlation_id=correlation_id)

    def _on_property_edited(
        self,
        page_id: str,
        database_id: str,
        property_id: str,
        old: dict | None,
        new: dict,
        depth: int = 0,
        correlation_id: str | None = None,
        actor_user_id: str | None = None,
        **_kw,
    ) -> None:
        rules = self._automations.list_active(database_id, TriggerType.PROPERTY_EDITED)
        for rule in rules:
            cfg = rule.trigger_config or {}
            if cfg.get("property_id") != property_id:
                continue
            if self.matches(rule, old, new):
                self.execute(
                    rule,
                    page_id,
                    depth=depth,
                    correlation_id=correlation_id,
                    actor_user_id=actor_user_id,
                )

    def matches(self, automation: DatabaseAutomation, old: dict | None, new: dict | None) -> bool:
        """Điều kiện kích hoạt: Page added, hoặc Property edited sang giá trị xác định (vd. Status → nhóm Complete).
        Hàm thuần → dễ test."""
        cfg = automation.trigger_config or {}
        if automation.trigger_type == TriggerType.PAGE_ADDED.value:
            flt = cfg.get("filter") or cfg.get("condition")
            if not flt or not new:
                return flt is None
            prop_id = flt.get("property_id")
            return _matches_condition(new.get(prop_id), flt.get("operator", "is_set_to"), flt.get("value"))

        if automation.trigger_type == TriggerType.PROPERTY_EDITED.value:
            if old == new:
                return False
            op = cfg.get("operator", "is_set_to")
            target = cfg.get("value", cfg.get("equals"))
            return _matches_condition(new, op, target)

        return False

    @staticmethod
    def _resolve_value(raw: Any, actor_user_id: str | None) -> Any:
        if raw == "$NOW":
            return {"start": datetime.now(timezone.utc).isoformat(), "include_time": True}
        if raw == "$TODAY":
            return {"start": date.today().isoformat(), "include_time": False}
        if raw in ("$TRIGGERED_BY", "$TRIGGER_USER"):
            return {"user_id": actor_user_id}
        return raw

    def execute(
        self,
        automation: DatabaseAutomation,
        page_id: str,
        depth: int = 0,
        correlation_id: str | None = None,
        actor_user_id: str | None = None,
    ) -> None:
        """Thực thi các action (`edit_property` với giá trị tĩnh/`$NOW`/`$TODAY`/người kích hoạt, `add_page_to`,
        `edit_pages_in`). Mỗi lần ghi lại `automation_execution_logs`. Khi `depth >= max_recursion_depth` thì ghi
        `skipped_loop_limit` và dừng (ngắt mạch, UC-05.2 E1), KHÔNG treo vòng lặp vô hạn."""
        corr = correlation_id or new_id()
        if depth >= automation.max_recursion_depth:
            self._automations.log_execution(
                automation_id=automation.id,
                correlation_id=corr,
                recursion_depth=depth,
                status="skipped_loop_limit",
                trigger_page_id=page_id,
                error_message="Exceeded max_recursion_depth",
            )
            return

        try:
            for action in automation.actions_config or []:
                act = action.get("action") or action.get("type")
                if act == "edit_property":
                    val = self._resolve_value(action.get("value"), actor_user_id)
                    if not isinstance(val, dict):
                        val = {"value": val}
                    self._pages.set_property_value(page_id, str(action["property_id"]), val)
                elif act == "add_page_to":
                    props = {
                        str(k): self._resolve_value(v, actor_user_id)
                        for k, v in (action.get("properties") or {}).items()
                    }
                    self._pages.create_page(
                        database_id=str(action["target_database_id"]),
                        title=str(action.get("title") or action.get("title_template") or "Automated Task"),
                        values=props,
                    )
                elif act == "edit_pages_in":
                    for target_pid in action.get("page_ids") or []:
                        val = self._resolve_value(action.get("value"), actor_user_id)
                        if not isinstance(val, dict):
                            val = {"value": val}
                        self._pages.set_property_value(str(target_pid), str(action["property_id"]), val)

            self._automations.log_execution(
                automation_id=automation.id,
                correlation_id=corr,
                recursion_depth=depth,
                status="success",
                trigger_page_id=page_id,
            )
        except Exception as exc:
            logger.exception("Automation %s failed", automation.id)
            self._automations.log_execution(
                automation_id=automation.id,
                correlation_id=corr,
                recursion_depth=depth,
                status="failed",
                trigger_page_id=page_id,
                error_message=str(exc),
            )
