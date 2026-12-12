"""Bảng tra layout → lớp View, dùng chung cho màn hình Database và khối nhúng Linked View — chủ sở hữu: TV-02."""

from __future__ import annotations

from .board_view import BoardView
from .calendar_view import CalendarView
from .layout_base import BaseLayoutView
from .list_view import ListView
from .table_view import TableView
from .timeline_view import TimelineView

LAYOUTS: dict[str, type[BaseLayoutView]] = {
    "table": TableView,
    "list": ListView,
    "board": BoardView,
    "timeline": TimelineView,
    "calendar": CalendarView,
}
NEEDS_DATE_PROPERTY = frozenset({"timeline", "calendar"})
