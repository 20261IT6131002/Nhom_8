"""Automation Rule Engine"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from ..models import VAR_NOW, VAR_TODAY, ActionType, DatabaseAutomation, TriggerType
from ..repositories import AutomationRepository
from ..utils.event_bus import EventBus
from ..utils.ids import new_id
from .database_service import PageService
from .hooks import Hooks

logger = logging.getLogger(__name__)


def _extract_comparable(val: dict[str, Any] | None) -> Any:
    if not val:
        return None
    for key in ("option_id", "user_id", "checked", "number", "text", "start"):
        if key in val and val[key] is not None:
            return val[key]
    return val


def _resolve_dynamic_value(
    raw: Any, *, now: datetime, triggered_by: str | None
) -> dict[str, Any]:
    if isinstance(raw, str):
        token = raw.strip().upper()
        if token == VAR_NOW:
            return {"start": now.replace(microsecond=0).isoformat(), "include_time": True}
        if token == VAR_TODAY:
            return {"start": now.date().isoformat(), "include_time": False}
        if token in ("$TRIGGERED_BY", "$TRIGGER_USER"):
            return {"user_id": triggered_by, "user_ids": [triggered_by]} if triggered_by else {}
        return {"text": raw}
    if isinstance(raw, dict):
        return dict(raw)
    if isinstance(raw, bool):
        return {"checked": raw}
    if isinstance(raw, (int, float)):
        return {"number": float(raw)}
    return {}


class AutomationEngine:
    """Lắng nghe `Hooks.PAGE_ADDED` / `Hooks.PROPERTY_EDITED`, tìm quy tắc khớp và thực thi hành động dây chuyền."""

    def __init__(self, automations: AutomationRepository, pages: PageService, hooks: EventBus) -> None:
        self._automations, self._pages, self._hooks = automations, pages, hooks
        self._attached = False

    def attach(self) -> None:
        if self._attached:
            return
        self._hooks.subscribe(Hooks.PAGE_ADDED, self._on_page_added)
        self._hooks.subscribe(Hooks.PROPERTY_EDITED, self._on_property_edited)
        self._attached = True

    def _on_page_added(
        self, page: Any, depth: int = 0, correlation_id: str | None = None, **_kwargs: Any
    ) -> None:
        if not getattr(page, "database_id", None):
            return
        rules = self._automations.list_active(page.database_id, TriggerType.PAGE_ADDED)
        if not rules:
            return
        page_values = self._pages.get_page(page.id).values
        corr = correlation_id or new_id()
        for rule in rules:
            if self.matches(rule, None, page_values):
                self.execute(rule, page.id, depth=depth, correlation_id=corr)

    def _on_property_edited(
        self,
        page_id: str,
        database_id: str | None,
        property_id: str,
        old: dict[str, Any] | None,
        new: dict[str, Any] | None,
        depth: int = 0,
        correlation_id: str | None = None,
        **_kwargs: Any,
    ) -> None:
        if not database_id:
            return
        rules = self._automations.list_active(database_id, TriggerType.PROPERTY_EDITED)
        if not rules:
            return
        corr = correlation_id or new_id()
        for rule in rules:
            if rule.trigger_config.get("property_id") != property_id:
                continue
            if self.matches(rule, old, new):
                self.execute(rule, page_id, depth=depth, correlation_id=corr)

    def matches(self, automation: DatabaseAutomation, old: dict | None, new: dict | None) -> bool:
        """Điều kiện kích hoạt: Page added, hoặc Property edited sang giá trị xác định (vd."""
        if not automation.is_active:
            return False

        cfg = automation.trigger_config or {}
        if automation.trigger_type == TriggerType.PAGE_ADDED.value:
            flt = cfg.get("filter")
            if not flt:
                return True
            prop_id = flt.get("property_id")
            val_dict = (new or {}).get(prop_id) if isinstance(new, dict) and prop_id in (new or {}) else new
            return self._matches_operator(flt.get("operator", "equals"), flt.get("value"), None, val_dict)

        if automation.trigger_type == TriggerType.PROPERTY_EDITED.value:
            if (old or {}) == (new or {}):
                return False
            op = str(cfg.get("operator") or "is_set_to")
            return self._matches_operator(op, cfg.get("value"), old, new)

        return False

    @staticmethod
    def _matches_operator(op: str, expected: Any, old: dict | None, new: dict | None) -> bool:
        if op == "group_is_set_to":
            new_group = (new or {}).get("group")
            old_group = (old or {}).get("group")
            return new_group == expected and old_group != expected
        if op in ("is_set_to", "equals"):
            actual = _extract_comparable(new)
            old_actual = _extract_comparable(old)
            if isinstance(expected, dict):
                return (new or {}) == expected and (old or {}) != expected
            return actual == expected and old_actual != expected
        if op in ("is_cleared", "is_empty"):
            return not bool(new) and bool(old)
        if op == "is_not_empty":
            return bool(new) and not bool(old)
        if op == "any_change":
            return (old or {}) != (new or {})
        return False

    def execute(
        self,
        automation: DatabaseAutomation,
        page_id: str,
        depth: int = 0,
        correlation_id: str | None = None,
        *,
        now: datetime | None = None,
    ) -> None:
        """Thực thi các action của quy tắc và ngắt mạch khi vượt max_recursion_depth."""
        corr_id = correlation_id or new_id()
        next_depth = depth + 1

        if depth >= automation.max_recursion_depth:
            self._automations.log_execution(
                automation_id=automation.id,
                correlation_id=corr_id,
                recursion_depth=next_depth,
                status="skipped_loop_limit",
                trigger_page_id=page_id,
                error_message=(
                    f"Ngắt mạch: vượt quá max_recursion_depth = {automation.max_recursion_depth} (UC-05.2 E1)"
                ),
            )
            logger.warning(
                "Ngắt mạch Automation %s (%s) tại depth=%s (corr=%s)",
                automation.id,
                automation.name,
                next_depth,
                corr_id,
            )
            return

        ref_now = now or datetime.now()
        session = getattr(self._pages, "_session", None)
        triggered_by = session.current_user.id if (session and session.current_user) else None

        try:
            for action_spec in automation.actions_config or []:
                action_type = str(action_spec.get("action") or "")
                if action_type == ActionType.EDIT_PROPERTY.value:
                    prop_id = str(action_spec["property_id"])
                    resolved = _resolve_dynamic_value(action_spec.get("value"), now=ref_now, triggered_by=triggered_by)
                    self._pages.set_property_value(
                        page_id, prop_id, resolved, depth=next_depth, correlation_id=corr_id
                    )
                elif action_type == ActionType.ADD_PAGE_TO.value:
                    target_db_id = str(action_spec["target_database_id"])
                    raw_props = action_spec.get("properties") or {}
                    resolved_props = {
                        pid: _resolve_dynamic_value(val, now=ref_now, triggered_by=triggered_by)
                        for pid, val in raw_props.items()
                    }
                    title = str(action_spec.get("title") or f"Auto: {automation.name}")
                    self._pages.create_page(
                        database_id=target_db_id,
                        title=title,
                        values=resolved_props,
                        depth=next_depth,
                        correlation_id=corr_id,
                        created_by=triggered_by or automation.created_by,
                    )
                elif action_type == ActionType.EDIT_PAGES_IN.value:
                    target_page_ids = list(action_spec.get("page_ids") or [])
                    prop_id = str(action_spec["property_id"])
                    resolved = _resolve_dynamic_value(action_spec.get("value"), now=ref_now, triggered_by=triggered_by)
                    for target_pid in target_page_ids:
                        self._pages.set_property_value(
                            target_pid, prop_id, resolved, depth=next_depth, correlation_id=corr_id
                        )

            self._automations.log_execution(
                automation_id=automation.id,
                correlation_id=corr_id,
                recursion_depth=next_depth,
                status="success",
                trigger_page_id=page_id,
            )
        except Exception as exc:
            logger.exception("Automation %s thất bại trên page %s", automation.id, page_id)
            self._automations.log_execution(
                automation_id=automation.id,
                correlation_id=corr_id,
                recursion_depth=next_depth,
                status="failed",
                trigger_page_id=page_id,
                error_message=str(exc),
            )
