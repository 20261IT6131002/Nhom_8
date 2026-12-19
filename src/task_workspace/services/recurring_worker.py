"""Recurring Task Worker (Cron Job)"""

from __future__ import annotations

import calendar
import logging
import threading
from datetime import date, datetime, time, timedelta
from typing import Any

from ..exceptions import ValidationError
from ..models import Frequency, Page, RecurringSchedule
from ..repositories import ScheduleRepository, TemplateRepository
from .database_service import PageService

logger = logging.getLogger(__name__)

_WEEKDAY_MAP = {"MON": 0, "TUE": 1, "WED": 2, "THU": 3, "FRI": 4, "SAT": 5, "SUN": 6}


def _parse_run_time(raw: Any) -> time:
    if isinstance(raw, time):
        return raw.replace(microsecond=0)
    if isinstance(raw, timedelta):
        total = int(raw.total_seconds()) % 86400
        hours, rem = divmod(total, 3600)
        minutes, seconds = divmod(rem, 60)
        return time(hours, minutes, seconds)
    if isinstance(raw, str) and raw.strip():
        parts = [int(p) for p in raw.strip().split(":")]
        while len(parts) < 3:
            parts.append(0)
        return time(parts[0], parts[1], parts[2])
    return time(8, 30, 0)


def _clamp_date(year: int, month: int, day: int) -> date:
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(max(1, day), last_day))


def _add_months(year: int, month: int, delta_months: int) -> tuple[int, int]:
    zero_based = (year * 12 + (month - 1)) + delta_months
    new_year, new_month0 = divmod(zero_based, 12)
    return new_year, new_month0 + 1


def compute_next_run(schedule: RecurringSchedule, after: datetime) -> datetime:
    """Tính thời điểm chạy kế tiếp sau `after` theo tần suất daily/weekly/monthly/yearly."""
    interval = max(1, int(schedule.interval_value or 1))
    run_t = _parse_run_time(schedule.run_time)
    freq = Frequency(schedule.frequency)

    if freq is Frequency.DAILY:
        candidate = datetime.combine(after.date(), run_t)
        if candidate <= after:
            candidate += timedelta(days=interval)
        return candidate

    if freq is Frequency.WEEKLY:
        raw_days = schedule.days_of_week or []
        weekdays = sorted({_WEEKDAY_MAP[str(d).upper()[:3]] for d in raw_days if str(d).upper()[:3] in _WEEKDAY_MAP})
        if not weekdays:
            weekdays = [after.weekday()]

        week_monday = after.date() - timedelta(days=after.weekday())
        for wd in weekdays:
            cand = datetime.combine(week_monday + timedelta(days=wd), run_t)
            if cand > after:
                return cand

        next_week_monday = week_monday + timedelta(weeks=interval)
        return datetime.combine(next_week_monday + timedelta(days=weekdays[0]), run_t)

    if freq is Frequency.MONTHLY:
        dom = int(schedule.day_of_month or after.day)
        y, m = after.year, after.month
        cand = datetime.combine(_clamp_date(y, m, dom), run_t)
        if cand <= after:
            y, m = _add_months(y, m, interval)
            cand = datetime.combine(_clamp_date(y, m, dom), run_t)
        return cand

    if freq is Frequency.YEARLY:
        moy = int(schedule.month_of_year or after.month)
        dom = int(schedule.day_of_month or after.day)
        y = after.year
        cand = datetime.combine(_clamp_date(y, moy, dom), run_t)
        if cand <= after:
            y += interval
            cand = datetime.combine(_clamp_date(y, moy, dom), run_t)
        return cand

    raise ValidationError(f"Tần suất lặp không hợp lệ: {schedule.frequency!r}")


class RecurringTaskWorker:
    def __init__(self, schedules: ScheduleRepository, templates: TemplateRepository, pages: PageService) -> None:
        self._schedules, self._templates, self._pages = schedules, templates, pages
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def run_once(self, now: datetime | None = None) -> list[Page]:
        """Quét các lịch đến hạn, nhân bản thuộc tính + Block từ Template sang Task mới, đẩy `next_run_at`."""
        ref_now = now or datetime.now()
        due_schedules = self._schedules.list_due(ref_now)
        created_pages: list[Page] = []

        for sched in due_schedules:
            try:
                template = self._templates.get(sched.template_id)
                if template is None:
                    logger.warning("Bỏ qua lịch %s: không tìm thấy template %s", sched.id, sched.template_id)
                    continue

                next_run = compute_next_run(sched, ref_now)
                page = self._pages.create_page(
                    database_id=sched.database_id,
                    title=template.name,
                    values=None,
                    template_id=template.id,
                    created_by=sched.created_by,
                )
                self._schedules.mark_ran(sched.id, ref_now, next_run)
                created_pages.append(page)
            except Exception:
                logger.exception("Lỗi khi chạy lịch định kỳ %s", sched.id)

        return created_pages

    def start(self, interval_seconds: int = 30) -> None:
        """Chạy `run_once` định kỳ trên luồng nền (`threading.Thread(daemon=True)`). Không chạm vào Tk."""
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()

        def _loop() -> None:
            while not self._stop_event.is_set():
                try:
                    self.run_once()
                except Exception:
                    logger.exception("Lỗi trong vòng lặp RecurringTaskWorker")
                self._stop_event.wait(max(1, interval_seconds))

        self._thread = threading.Thread(target=_loop, name="recurring-task-worker", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._thread = None
