"""Bảng `recurring_schedules`"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from ..exceptions import NotFoundError, ValidationError
from ..models import RecurringSchedule
from .base import BaseRepository

_UPDATABLE_COLUMNS = frozenset(
    {
        "frequency",
        "interval_value",
        "days_of_week",
        "day_of_month",
        "month_of_year",
        "run_time",
        "timezone",
        "is_active",
        "next_run_at",
        "last_run_at",
    }
)


class ScheduleRepository(BaseRepository):
    def list_due(self, now: datetime) -> list[RecurringSchedule]:
        """`is_active = 1 AND next_run_at <= now` (dùng index `idx_recurring_worker_due`)."""
        rows = self._db.fetch_all(
            """
            SELECT * FROM `recurring_schedules`
             WHERE `is_active` = 1 AND `next_run_at` <= %s
             ORDER BY `next_run_at` ASC
            """,
            (now,),
        )
        return [RecurringSchedule.from_row(row) for row in rows]

    def list_by_database(self, database_id: str) -> list[RecurringSchedule]:
        rows = self._db.fetch_all(
            "SELECT * FROM `recurring_schedules` WHERE `database_id` = %s ORDER BY `next_run_at` ASC",
            (database_id,),
        )
        return [RecurringSchedule.from_row(row) for row in rows]

    def get(self, schedule_id: str) -> RecurringSchedule | None:
        row = self._db.fetch_one("SELECT * FROM `recurring_schedules` WHERE `id` = %s", (schedule_id,))
        return RecurringSchedule.from_row(row) if row is not None else None

    def insert(self, schedule: RecurringSchedule) -> RecurringSchedule:
        self._db.execute(
            """
            INSERT INTO `recurring_schedules`
              (`id`, `database_id`, `template_id`, `frequency`, `interval_value`, `days_of_week`,
               `day_of_month`, `month_of_year`, `run_time`, `timezone`, `is_active`,
               `next_run_at`, `last_run_at`, `created_by`)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                schedule.id,
                schedule.database_id,
                schedule.template_id,
                schedule.frequency,
                schedule.interval_value,
                json.dumps(schedule.days_of_week, ensure_ascii=False) if schedule.days_of_week is not None else None,
                schedule.day_of_month,
                schedule.month_of_year,
                schedule.run_time,
                schedule.timezone,
                int(schedule.is_active),
                schedule.next_run_at,
                schedule.last_run_at,
                schedule.created_by,
            ),
        )
        return self.get(schedule.id) or schedule

    def update(self, schedule_id: str, **changes: Any) -> RecurringSchedule:
        invalid = set(changes) - _UPDATABLE_COLUMNS
        if invalid:
            raise ValidationError(f"Cột không hợp lệ khi cập nhật lịch lặp: {', '.join(sorted(invalid))}")
        if not changes:
            existing = self.get(schedule_id)
            if existing is None:
                raise NotFoundError(f"Không tìm thấy lịch lặp: {schedule_id}")
            return existing

        clauses: list[str] = []
        params: list[Any] = []
        for col, val in changes.items():
            clauses.append(f"`{col}` = %s")
            if col == "days_of_week" and val is not None:
                params.append(json.dumps(val, ensure_ascii=False))
            elif isinstance(val, bool):
                params.append(int(val))
            else:
                params.append(val)
        params.append(schedule_id)

        self._db.execute(f"UPDATE `recurring_schedules` SET {', '.join(clauses)} WHERE `id` = %s", tuple(params))
        updated = self.get(schedule_id)
        if updated is None:
            raise NotFoundError(f"Không tìm thấy lịch lặp: {schedule_id}")
        return updated

    def mark_ran(self, schedule_id: str, ran_at: datetime, next_run_at: datetime) -> None:
        """Ghi `last_run_at` và `next_run_at` mới trong cùng một lệnh UPDATE (tránh chạy trùng khi nhiều tiến trình)."""
        self._db.execute(
            """
            UPDATE `recurring_schedules`
               SET `last_run_at` = %s,
                   `next_run_at` = %s
             WHERE `id` = %s
            """,
            (ran_at, next_run_at, schedule_id),
        )
