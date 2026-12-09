"""Bảng `database_automations` và `automation_execution_logs` — chủ sở hữu: TV-05 (ENG-05)."""

from __future__ import annotations

import json

from ..exceptions import NotFoundError
from ..models import DatabaseAutomation, TriggerType
from .base import BaseRepository


class AutomationRepository(BaseRepository):
    _COLS = (
        "id, database_id, name, description, is_active, trigger_type, "
        "trigger_config, actions_config, max_recursion_depth, execution_count, created_by"
    )

    def list_active(self, database_id: str, trigger_type: TriggerType) -> list[DatabaseAutomation]:
        t_val = trigger_type.value if isinstance(trigger_type, TriggerType) else str(trigger_type)
        rows = self._db.fetch_all(
            f"""
            SELECT {self._COLS}
            FROM database_automations
            WHERE database_id = %s AND is_active = 1 AND trigger_type = %s
            """,
            (database_id, t_val),
        )
        return [DatabaseAutomation.from_row(r) for r in rows]

    def insert(self, automation: DatabaseAutomation) -> DatabaseAutomation:
        self._db.execute(
            """
            INSERT INTO database_automations
                (id, database_id, name, description, is_active, trigger_type,
                 trigger_config, actions_config, max_recursion_depth, execution_count, created_by)
            VALUES (%s, %s, %s, %s, %s, %s, CAST(%s AS JSON), CAST(%s AS JSON), %s, %s, %s)
            """,
            (
                automation.id,
                automation.database_id,
                automation.name,
                automation.description,
                int(bool(automation.is_active)),
                automation.trigger_type,
                json.dumps(automation.trigger_config or {}),
                json.dumps(automation.actions_config or []),
                automation.max_recursion_depth,
                automation.execution_count,
                automation.created_by,
            ),
        )
        return automation

    def update(self, automation_id: str, **changes) -> DatabaseAutomation:
        if changes:
            fields, params = [], []
            for k, v in changes.items():
                if k in ("trigger_config", "actions_config"):
                    fields.append(f"{k} = CAST(%s AS JSON)")
                    params.append(json.dumps(v))
                elif k == "is_active":
                    fields.append(f"{k} = %s")
                    params.append(int(bool(v)))
                else:
                    fields.append(f"{k} = %s")
                    params.append(v)
            params.append(automation_id)
            self._db.execute(
                f"UPDATE database_automations SET {', '.join(fields)} WHERE id = %s",
                tuple(params),
            )
        row = self._db.fetch_one(
            f"SELECT {self._COLS} FROM database_automations WHERE id = %s",
            (automation_id,),
        )
        if not row:
            raise NotFoundError(f"Không tìm thấy quy tắc tự động {automation_id}")
        return DatabaseAutomation.from_row(row)

    def delete(self, automation_id: str) -> None:
        self._db.execute("DELETE FROM database_automations WHERE id = %s", (automation_id,))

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
        self._db.execute(
            """
            INSERT INTO automation_execution_logs
                (automation_id, trigger_page_id, correlation_id, recursion_depth, status, error_message)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (automation_id, trigger_page_id, correlation_id, recursion_depth, status, error_message),
        )
