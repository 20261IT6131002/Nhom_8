"""Board View (Kanban): cột theo Status/Select/Person, kéo thả thẻ → `on_card_drop` (US-02.1, UC-02.1).

Chủ sở hữu: TV-02 (VIEW-03).
"""

from __future__ import annotations

from .layout_base import BaseLayoutView


class BoardView(BaseLayoutView):
    layout_type = "board"
    task_code = "VIEW-03"
