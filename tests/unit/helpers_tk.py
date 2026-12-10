"""Hàm trợ giúp cho test GUI: giả lập chuột bằng `event_generate` (cần toạ độ gốc cho các handler dùng x_root)."""

from __future__ import annotations

import tkinter

from task_workspace.ui.callbacks import ViewCallbacks

ALL_CALLBACKS = tuple(ViewCallbacks.__dataclass_fields__)


class Recorder:
    """Callback giả: ghi lại (tên, đối số) theo thứ tự gọi."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple]] = []
        self.callbacks = ViewCallbacks(**{name: self._make(name) for name in ALL_CALLBACKS})

    def _make(self, name: str):
        def record(*args):
            self.calls.append((name, args))

        return record

    def named(self, name: str) -> list[tuple]:
        return [args for n, args in self.calls if n == name]


def mouse(widget: tkinter.Misc, event: str, x: int, y: int) -> None:
    widget.event_generate(
        event, x=x, y=y, rootx=widget.winfo_rootx() + x, rooty=widget.winfo_rooty() + y
    )


def click(widget: tkinter.Misc, x: int = 5, y: int = 5) -> None:
    mouse(widget, "<ButtonPress-1>", x, y)
    mouse(widget, "<ButtonRelease-1>", x, y)


def drag(widget: tkinter.Misc, start: tuple[int, int], end: tuple[int, int], steps: int = 5) -> None:
    """Kéo chuột từ `start` tới `end` (toạ độ trong widget), có các bước trung gian."""
    mouse(widget, "<ButtonPress-1>", *start)
    for step in range(1, steps + 1):
        mouse(widget, "<B1-Motion>", start[0] + (end[0] - start[0]) * step // steps,
              start[1] + (end[1] - start[1]) * step // steps)
    mouse(widget, "<ButtonRelease-1>", *end)


def flatten(tree, parent: str = "") -> list[str]:
    """Mọi iid của Treeview theo thứ tự hiển thị (cha rồi tới các con), kể cả dòng đang thu gọn."""
    rows: list[str] = []
    for iid in tree.get_children(parent):
        rows.append(iid)
        rows.extend(flatten(tree, iid))
    return rows
