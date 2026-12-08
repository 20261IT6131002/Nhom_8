"""Màn hình chính 3 cột: Sidebar | Danh sách ghi chú | Trình soạn thảo.

Chủ sở hữu bố cục: TV-05 (APP-01). Mỗi cột là widget của người khác, chỉ cần thay thế
lớp placeholder tương ứng — KHÔNG sửa bố cục ở đây nếu chưa báo TV-05.
"""

from __future__ import annotations

from tkinter import ttk

from ..widgets.note_editor import NoteEditor
from ..widgets.note_list import NoteList
from ..widgets.search_bar import SearchBar
from ..widgets.sidebar import Sidebar
from ..widgets.status_bar import StatusBar
from .base import BaseView


class MainView(BaseView):
    def __init__(self, parent, ctx, nav) -> None:
        super().__init__(parent, ctx, nav)
        self.rowconfigure(0, weight=0)
        self.rowconfigure(1, weight=1)
        self.rowconfigure(2, weight=0)

        self.search_bar = SearchBar(self, ctx)
        self.search_bar.grid(row=0, column=0, sticky="ew")

        panes = ttk.PanedWindow(self, orient="horizontal")
        panes.grid(row=1, column=0, sticky="nsew")
        self.sidebar = Sidebar(panes, ctx)
        self.note_list = NoteList(panes, ctx)
        self.editor = NoteEditor(panes, ctx)
        panes.add(self.sidebar, weight=1)
        panes.add(self.note_list, weight=2)
        panes.add(self.editor, weight=4)

        self.status_bar = StatusBar(self, ctx)
        self.status_bar.grid(row=2, column=0, sticky="ew")

    def on_show(self, **kwargs) -> None:
        # TODO(APP-01): nạp dữ liệu ban đầu bằng cách publish Events.NOTES_CHANGED
        pass
