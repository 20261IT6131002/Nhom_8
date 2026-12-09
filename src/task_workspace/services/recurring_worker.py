"""Recurring Task Worker (Cron Job) — chủ sở hữu: TV-05 (ENG-04, UC-05.1)."""

from __future__ import annotations

from datetime import datetime

from ..models import Page, RecurringSchedule
from ..repositories import ScheduleRepository, TemplateRepository
from .database_service import PageService


def compute_next_run(schedule: RecurringSchedule, after: datetime) -> datetime:
    """Thời điểm chạy kế tiếp sau `after` theo `frequency` (daily/weekly/monthly/yearly), `interval_value`,
    `days_of_week`, `day_of_month`, `month_of_year`, `run_time`, `timezone`. Hàm thuần → dễ test.
    Chú ý tháng ngắn (ngày 31) và năm nhuận (29/02)."""
    raise NotImplementedError("ENG-04")


class RecurringTaskWorker:
    def __init__(self, schedules: ScheduleRepository, templates: TemplateRepository, pages: PageService) -> None:
        self._schedules, self._templates, self._pages = schedules, templates, pages

    def run_once(self, now: datetime | None = None) -> list[Page]:
        """Quét các lịch đến hạn, nhân bản thuộc tính + Block từ Template sang Task mới, đẩy `next_run_at`.
        Phải idempotent: gọi hai lần liên tiếp không tạo trùng Task."""
        raise NotImplementedError("ENG-04")

    def start(self, interval_seconds: int = 30) -> None:
        """Chạy `run_once` định kỳ trên luồng nền (`threading.Thread(daemon=True)`). Không chạm vào Tk."""
        raise NotImplementedError("ENG-04")

    def stop(self) -> None:
        raise NotImplementedError("ENG-04")
