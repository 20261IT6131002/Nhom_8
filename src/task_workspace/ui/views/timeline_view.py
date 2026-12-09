"""Timeline (Gantt): thanh công việc theo trục ngày, kéo giãn 2 đầu → `on_date_range_resize`;
vẽ mũi tên Dependencies (VIEW-06).

Chủ sở hữu: TV-02 (VIEW-04).
"""

from __future__ import annotations

from .layout_base import BaseLayoutView


class TimelineView(BaseLayoutView):
    layout_type = "timeline"
    task_code = "VIEW-04"
