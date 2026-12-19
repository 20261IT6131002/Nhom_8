"""Bảng `database_automations` và `automation_execution_logs`"""

from __future__ import annotations

import json
from typing import Any

from ..exceptions import NotFoundError, ValidationError
from ..models import DatabaseAutomation, TriggerType
from .base import BaseRepository

_UPDATABLE_COLUMNS = frozenset(
    {"name", "description", "is_active", "trigger_type", "trigger_config", "actions_config", "max_recursion_depth"}
)


class AutomationRepository(BaseRepository):
    def list_active(self, database_id: str, trigger_type: TriggerType) -> list[DatabaseAutomation]:
        tt = trigger_type.value if isinstance(trigger_type, TriggerType) else str(trigger_type)
        rows = self._db.fetch_all(
            """
            SELECT * FROM `database_automations`
             WHERE `database_id` = %s AND `is_active` = 1 AND `trigger_type` = %s
             ORDER BY `created_at` ASC
            """,
            (database_id, tt),
        )
        return [DatabaseAutomation.from_row(row) for row in rows]

    def list_by_database(self, database_id: str) -> list[DatabaseAutomation]:
        rows = self._db.fetch_all(
            "SELECT * FROM `database_automations` WHERE `database_id` = %s ORDER BY `created_at` ASC",
            (database_id,),
        )
        return [DatabaseAutomation.from_row(row) for row in rows]

    def get(self, automation_id: str) -> DatabaseAutomation | None:
        row = self._db.fetch_one("SELECT * FROM `database_automations` WHERE `id` = %s", (automation_id,))
        return DatabaseAutomation.from_row(row) if row is not None else None

    def insert(self, automation: DatabaseAutomation) -> DatabaseAutomation:
        self._db.execute(
            """
            INSERT INTO `database_automations`
              (`id`, `database_id`, `name`, `description`, `is_active`, `trigger_type`,
               `trigger_config`, `actions_config`, `max_recursion_depth`, `created_by`)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                automation.id,
                automation.database_id,
                automation.name,
                automation.description,
                int(automation.is_active),
                automation.trigger_type,
                json.dumps(automation.trigger_config, ensure_ascii=False),
                json.dumps(automation.actions_config, ensure_ascii=False),
                automation.max_recursion_depth,
                automation.created_by,
            ),
        )
        return self.get(automation.id) or automation

    def update(self, automation_id: str, **changes: Any) -> DatabaseAutomation:
        invalid = set(changes) - _UPDATABLE_COLUMNS
        if invalid:
            raise ValidationError(f"Cột không hợp lệ khi cập nhật Automation: {', '.join(sorted(invalid))}")
        if not changes:
            existing = self.get(automation_id)
            if existing is None:
                raise NotFoundError(f"Không tìm thấy Automation: {automation_id}")
            return existing

        clauses: list[str] = []
        params: list[Any] = []
        for col, val in changes.items():
            clauses.append(f"`{col}` = %s")
            if col in ("trigger_config", "actions_config"):
                params.append(json.dumps(val, ensure_ascii=False))
            elif isinstance(val, bool):
                params.append(int(val))
            else:
                params.append(val)
        params.append(automation_id)

        self._db.execute(f"UPDATE `database_automations` SET {', '.join(clauses)} WHERE `id` = %s", tuple(params))
        updated = self.get(automation_id)
        if updated is None:
            raise NotFoundError(f"Không tìm thấy Automation: {automation_id}")
        return updated

    def delete(self, automation_id: str) -> None:
        self._db.execute("DELETE FROM `database_automations` WHERE `id` = %s", (automation_id,))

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
        with self._db.transaction() as cur:
            cur.execute(
                """
                INSERT INTO `automation_execution_logs`
                  (`automation_id`, `trigger_page_id`, `correlation_id`, `recursion_depth`, `status`, `error_message`)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (automation_id, trigger_page_id, correlation_id, recursion_depth, status, error_message),
            )
            if status == "success":
                cur.execute(
                    """
                    UPDATE `database_automations`
                       SET `execution_count` = `execution_count` + 1,
                           `last_triggered_at` = NOW(3)
                     WHERE `id` = %s
                    """,
                    (automation_id,),
                )
