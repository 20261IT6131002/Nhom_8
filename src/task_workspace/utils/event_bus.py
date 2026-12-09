"""Bus sự kiện đồng bộ (mẫu Observer) dùng cho cả UI (`ui/events.py`) lẫn hook nghiệp vụ (`services/hooks.py`).

Handler được gọi đồng bộ trên luồng gọi `publish`. Với UI: chỉ publish từ luồng Tk
(luồng nền phải dùng `widget.after(0, ...)`, xem docs/architecture.md §3).
"""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)

Handler = Callable[..., None]


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[str, list[Handler]] = defaultdict(list)

    def subscribe(self, event: str, handler: Handler) -> Callable[[], None]:
        """Đăng ký handler; trả về hàm huỷ đăng ký."""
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
