"""Recurring Task Worker (Cron Job) — chủ sở hữu: TV-05 (ENG-04, UC-05.1)."""

from __future__ import annotations

import calendar
import logging
import threading
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from ..models import Page, RecurringSchedule
from ..repositories import ScheduleRepository, TemplateRepository
from .database_service import PageService

logger = logging.getLogger(__name__)

_WEEKDAYS = {"MON": 0, "TUE": 1, "WED": 2, "THU": 3, "FRI": 4, "SAT": 5, "SUN": 6}


def _parse_run_time(raw) -> tuple[int, int]:
    if raw is None:
        return 8, 30
    if isinstance(raw, timedelta):
        sec = int(raw.total_seconds())
        return (sec // 3600) % 24, (sec % 3600) // 60
    if isinstance(raw, time):
        return raw.hour, raw.minute
    parts = str(raw).strip().split(":")
    return int(parts[0]), int(parts[1]) if len(parts) > 1 else 0


def compute_next_run(schedule: RecurringSchedule, after: datetime) -> datetime:
    """Thời điểm chạy kế tiếp sau `after` theo `frequency` (daily/weekly/monthly/yearly), `interval_value`,
    `days_of_week`, `day_of_month`, `month_of_year`, `run_time`, `timezone`. Hàm thuần → dễ test.
    Chú ý tháng ngắn (ngày 31) và năm nhuận (29/02)."""
    tz = ZoneInfo(schedule.timezone or "Asia/Ho_Chi_Minh")
    base = after.astimezone(tz) if after.tzinfo else after.replace(tzinfo=tz)
    hh, mm = _parse_run_time(schedule.run_time)
    interval = max(1, int(schedule.interval_value or 1))
    freq = str(schedule.frequency).lower()

    if freq == "daily":
        candidate = base.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if candidate <= base:
            candidate += timedelta(days=interval)
        return candidate.astimezone(timezone.utc).replace(tzinfo=None)

    if freq == "weekly":
        target_days = {_WEEKDAYS[d.upper()[:3]] for d in (schedule.days_of_week or []) if d.upper()[:3] in _WEEKDAYS}
        if not target_days:
            target_days = {base.weekday()}
        probe = base.date()
        while True:
            if probe.weekday() in target_days:
                cand = datetime(probe.year, probe.month, probe.day, hh, mm, tzinfo=tz)
                if cand > base:
                    return cand.astimezone(timezone.utc).replace(tzinfo=None)
            probe += timedelta(days=1)

    if freq == "monthly":
        target_day = int(schedule.day_of_month or base.day)
        year, month = base.year, base.month
        while True:
            max_day = calendar.monthrange(year, month)[1]
            cand = datetime(year, month, min(max(1, target_day), max_day), hh, mm, tzinfo=tz)
            if cand > base:
                return cand.astimezone(timezone.utc).replace(tzinfo=None)
            month += interval
            while month > 12:
                month -= 12
                year += 1

    if freq == "yearly":
        target_month = min(max(1, int(schedule.month_of_year or base.month)), 12)
        target_day = int(schedule.day_of_month or base.day)
        year = base.year
        while True:
            max_day = calendar.monthrange(year, target_month)[1]
            cand = datetime(year, target_month, min(max(1, target_day), max_day), hh, mm, tzinfo=tz)
            if cand > base:
                return cand.astimezone(timezone.utc).replace(tzinfo=None)
            year += interval

    return (base + timedelta(days=interval)).astimezone(timezone.utc).replace(tzinfo=None)


class RecurringTaskWorker:
    def __init__(self, schedules: ScheduleRepository, templates: TemplateRepository, pages: PageService) -> None:
        self._schedules, self._templates, self._pages = schedules, templates, pages
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def run_once(self, now: datetime | None = None) -> list[Page]:
        """Quét các lịch đến hạn, nhân bản thuộc tính + Block từ Template sang Task mới, đẩy `next_run_at`.
        Phải idempotent: gọi hai lần liên tiếp không tạo trùng Task."""
        current = now or datetime.now(timezone.utc).replace(tzinfo=None)
        due_list = self._schedules.list_due(current)
        created: list[Page] = []

        for sched in due_list:
            try:
                next_run = compute_next_run(sched, current)
                self._schedules.mark_ran(sched.id, current, next_run)
                tpl = self._templates.get(sched.template_id)
                title = tpl.name if tpl else "Recurring Task"
                page = self._pages.create_page(
                    database_id=sched.database_id,
                    title=title,
                    template_id=sched.template_id,
                )
                created.append(page)
            except Exception:
                logger.exception("Lỗi xử lý lịch lặp %s", sched.id)
        return created

    def start(self, interval_seconds: int = 30) -> None:
        """Chạy `run_once` định kỳ trên luồng nền (`threading.Thread(daemon=True)`). Không chạm vào Tk."""
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()

        def _loop() -> None:
            while not self._stop_event.is_set():
                self.run_once()
                self._stop_event.wait(interval_seconds)

        self._thread = threading.Thread(target=_loop, daemon=True, name="recurring-task-worker")
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._thread = None
