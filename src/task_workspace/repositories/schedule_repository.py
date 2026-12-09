"""Bảng `recurring_schedules` — chủ sở hữu: TV-05 (ENG-04)."""

from __future__ import annotations

from datetime import datetime

from ..models import RecurringSchedule
from .base import BaseRepository


class ScheduleRepository(BaseRepository):
    def list_due(self, now: datetime) -> list[RecurringSchedule]:
        """`is_active = 1 AND next_run_at <= now` (dùng index `idx_recurring_worker_due`)."""
        raise NotImplementedError("ENG-04")

    def insert(self, schedule: RecurringSchedule) -> RecurringSchedule:
        raise NotImplementedError("ENG-04")

    def update(self, schedule_id: str, **changes) -> RecurringSchedule:
        raise NotImplementedError("ENG-04")

    def mark_ran(self, schedule_id: str, ran_at: datetime, next_run_at: datetime) -> None:
        """Ghi `last_run_at` và `next_run_at` mới trong cùng một lệnh UPDATE (tránh chạy trùng khi nhiều tiến trình)."""
        raise NotImplementedError("ENG-04")
