"""List View: mỗi bản ghi một dòng gọn, chỉ hiện các thuộc tính được bật (US-02.1).

Chủ sở hữu: TV-02 (VIEW-02).
"""

from __future__ import annotations

from typing import Any

from ..mock_props import ViewProps
from .record_tree import RecordTree
from .value_format import display_text, page_value, visible_columns


class ListView(RecordTree):
    layout_type = "list"
    task_code = "VIEW-02"
    show_mode = "tree"

    def __init__(self, parent, callbacks=None) -> None:
        super().__init__(parent, callbacks)
        self.hsb.grid_remove()
        self._shown: list[dict[str, Any]] = []

    def configure_columns(self, props: ViewProps) -> None:
        self._shown = [prop for prop, _ in visible_columns(props) if prop.get("type") != "title"]
        self.tree.configure(columns=("meta",), displaycolumns=("meta",))
        self.tree.column("#0", width=320, stretch=False, anchor="w")
        self.tree.column("meta", width=600, stretch=True, anchor="w")

    def row_values(self, page: dict[str, Any]) -> tuple[str, ...]:
        parts = []
        for prop in self._shown:
            text = display_text(prop, page_value(page, prop))
            if text:
                parts.append(f"{prop['name']}: {text}")
        return ("   ·   ".join(parts),)
