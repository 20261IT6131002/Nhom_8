"""Table View: cuộn ngang, đổi độ rộng cột, dòng Calculate chân cột (US-02.1, US-03.2);
hiện Sub-items dạng cây (VIEW-06).

Chủ sở hữu: TV-02 (VIEW-02).
"""

from __future__ import annotations

from .layout_base import BaseLayoutView


class TableView(BaseLayoutView):
    layout_type = "table"
    task_code = "VIEW-02"
