"""EventBus (mẫu Observer) để các widget giao tiếp mà không phụ thuộc lẫn nhau.

Ví dụ: danh sách ghi chú publish `Events.NOTE_SELECTED`, trình soạn thảo subscribe và nạp ghi chú.
Handler được gọi đồng bộ trên luồng gọi `publish` → chỉ publish từ luồng UI
(xem mục "Đa luồng" trong docs/architecture.md; luồng nền phải dùng `widget.after(0, ...)`).
"""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)

Handler = Callable[..., None]


class Events:
    """Tên sự kiện + payload (keyword args) — đây là hợp đồng giữa các thành viên."""

    USER_LOGGED_IN = "user.logged_in"  # user: User
    USER_LOGGED_OUT = "user.logged_out"  # (không payload)
    USER_UPDATED = "user.updated"  # user: User — hồ sơ vừa đổi (tên hiển thị/email), để thanh trạng thái cập nhật
    NOTE_SELECTED = "note.selected"  # note_id: int | None
    NOTE_CREATED = "note.created"  # note: Note
    NOTE_SAVED = "note.saved"  # note: Note
    NOTE_DELETED = "note.deleted"  # note_id: int  (chuyển thùng rác hoặc xoá vĩnh viễn)
    NOTES_CHANGED = "notes.changed"  # (không payload) — yêu cầu danh sách nạp lại
    FILTER_CHANGED = "filter.changed"  # query: NoteQuery
    NOTEBOOKS_CHANGED = "notebooks.changed"
    TAGS_CHANGED = "tags.changed"
    THEME_CHANGED = "theme.changed"  # theme: str
    STATUS_MESSAGE = "status.message"  # text: str


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[str, list[Handler]] = defaultdict(list)

    def subscribe(self, event: str, handler: Handler) -> Callable[[], None]:
        """Đăng ký handler; trả về hàm huỷ đăng ký (gọi trong `destroy()` của widget)."""
        self._handlers[event].append(handler)

        def unsubscribe() -> None:
            if handler in self._handlers[event]:
                self._handlers[event].remove(handler)

        return unsubscribe

    def publish(self, event: str, **payload: Any) -> None:
        """Gọi mọi handler; lỗi trong một handler được log và KHÔNG làm hỏng handler khác."""
        for handler in list(self._handlers[event]):
            try:
                handler(**payload)
            except Exception:
                logger.exception("Handler lỗi khi xử lý sự kiện %s", event)
