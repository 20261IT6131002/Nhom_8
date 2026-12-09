"""Calendar View theo tháng/tuần; bản ghi đặt theo thuộc tính Date được chọn (US-02.1).

Chủ sở hữu: TV-02 (VIEW-04).
"""

from __future__ import annotations

from .layout_base import BaseLayoutView


class CalendarView(BaseLayoutView):
    layout_type = "calendar"
    task_code = "VIEW-04"
