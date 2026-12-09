"""List View gọn: mỗi bản ghi một dòng, hiện vài thuộc tính chọn trong Properties visibility (US-02.1).

Chủ sở hữu: TV-02 (VIEW-02).
"""

from __future__ import annotations

from .layout_base import BaseLayoutView


class ListView(BaseLayoutView):
    layout_type = "list"
    task_code = "VIEW-02"
