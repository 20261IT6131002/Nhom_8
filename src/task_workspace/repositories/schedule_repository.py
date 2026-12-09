"""Bảng `recurring_schedules` — chủ sở hữu: TV-05 (ENG-04)."""

from __future__ import annotations

import json
from datetime import datetime

from ..exceptions import NotFoundError
from ..models import RecurringSchedule
from .base import BaseRepository


class ScheduleRepository(BaseRepository):
    _COLS = (
        "id, database_id, template_id, frequency, interval_value, days_of_week, "
        "day_of_month, month_of_year, run_time, timezone, is_active, next_run_at, last_run_at, created_by"
    )

    def list_due(self, now: datetime) -> list[RecurringSchedule]:
        """`is_active = 1 AND next_run_at <= now` (dùng index `idx_recurring_worker_due`)."""
        rows = self._db.fetch_all(
            f"""
            SELECT {self._COLS}
            FROM recurring_schedules
            WHERE is_active = 1 AND next_run_at <= %s
            ORDER BY next_run_at ASC
            """,
            (now.strftime("%Y-%m-%d %H:%M:%S"),),
        )
        return [RecurringSchedule.from_row(r) for r in rows]

    def insert(self, schedule: RecurringSchedule) -> RecurringSchedule:
        self._db.execute(
            """
            INSERT INTO recurring_schedules
                (id, database_id, template_id, frequency, interval_value, days_of_week,
                 day_of_month, month_of_year, run_time, timezone, is_active, next_run_at, last_run_at, created_by)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                schedule.id,
                schedule.database_id,
                schedule.template_id,
                schedule.frequency,
                schedule.interval_value,
                json.dumps(schedule.days_of_week) if schedule.days_of_week is not None else None,
                schedule.day_of_month,
                schedule.month_of_year,
                schedule.run_time or "08:30:00",
                schedule.timezone,
                int(bool(schedule.is_active)),
                schedule.next_run_at.strftime("%Y-%m-%d %H:%M:%S"),
                schedule.last_run_at.strftime("%Y-%m-%d %H:%M:%S") if schedule.last_run_at else None,
                schedule.created_by,
            ),
        )
        return schedule

    def update(self, schedule_id: str, **changes) -> RecurringSchedule:
        if changes:
            fields, params = [], []
            for k, v in changes.items():
                if k == "days_of_week":
                    fields.append(f"{k} = %s")
                    params.append(json.dumps(v) if v is not None else None)
                elif k == "is_active":
                    fields.append(f"{k} = %s")
                    params.append(int(bool(v)))
                elif isinstance(v, datetime):
                    fields.append(f"{k} = %s")
                    params.append(v.strftime("%Y-%m-%d %H:%M:%S"))
                else:
                    fields.append(f"{k} = %s")
                    params.append(v)
            params.append(schedule_id)
            self._db.execute(
                f"UPDATE recurring_schedules SET {', '.join(fields)} WHERE id = %s",
                tuple(params),
            )
        row = self._db.fetch_one(
            f"SELECT {self._COLS} FROM recurring_schedules WHERE id = %s",
            (schedule_id,),
        )
        if not row:
            raise NotFoundError(f"Không tìm thấy lịch lặp {schedule_id}")
        return RecurringSchedule.from_row(row)

    def mark_ran(self, schedule_id: str, ran_at: datetime, next_run_at: datetime) -> None:
        """Ghi `last_run_at` và `next_run_at` mới trong cùng một lệnh UPDATE (tránh chạy trùng khi nhiều tiến trình)."""
        self._db.execute(
            """
            UPDATE recurring_schedules
            SET last_run_at = %s, next_run_at = %s
            WHERE id = %s
            """,
            (
                ran_at.strftime("%Y-%m-%d %H:%M:%S"),
                next_run_at.strftime("%Y-%m-%d %H:%M:%S"),
                schedule_id,
            ),
        )
