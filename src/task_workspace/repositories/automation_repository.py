"""Bảng `database_automations` và `automation_execution_logs` — chủ sở hữu: TV-05 (ENG-05)."""

from __future__ import annotations

from ..models import DatabaseAutomation, TriggerType
from .base import BaseRepository


class AutomationRepository(BaseRepository):
    def list_active(self, database_id: str, trigger_type: TriggerType) -> list[DatabaseAutomation]:
        raise NotImplementedError("ENG-05")

    def insert(self, automation: DatabaseAutomation) -> DatabaseAutomation:
        raise NotImplementedError("ENG-05")

    def update(self, automation_id: str, **changes) -> DatabaseAutomation:
        raise NotImplementedError("ENG-05")

    def delete(self, automation_id: str) -> None:
        raise NotImplementedError("ENG-05")

    def log_execution(
        self,
        automation_id: str,
        correlation_id: str,
        recursion_depth: int,
        status: str,
        trigger_page_id: str | None = None,
        error_message: str | None = None,
    ) -> None:
        """Ghi `automation_execution_logs`; `status` ∈ success | skipped_loop_limit | failed."""
        raise NotImplementedError("ENG-05")
