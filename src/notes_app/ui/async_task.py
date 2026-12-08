"""Chạy việc chậm (gọi MySQL) ở luồng nền mà KHÔNG chạm vào Tkinter từ luồng đó.

Tkinter không an toàn với đa luồng: luồng nền chỉ tính toán và đặt kết quả vào `queue.Queue`; luồng UI
thăm dò hàng đợi bằng `after()` rồi mới gọi callback. Nhờ vậy giao diện không đơ khi DB chậm.
"""

from __future__ import annotations

import logging
import queue
import threading
import tkinter as tk
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)

POLL_MS = 40


def run_in_background(
    widget: tk.Misc,
    func: Callable[[], Any],
    on_success: Callable[[Any], None],
    on_error: Callable[[Exception], None],
) -> None:
    """Gọi `func()` ở luồng nền; `on_success(kết quả)` hoặc `on_error(ngoại lệ)` chạy ở luồng UI.

    Nếu `widget` đã bị huỷ trước khi xong thì kết quả bị bỏ (không gọi callback trên widget chết).
    """
    results: queue.Queue[tuple[bool, Any]] = queue.Queue(maxsize=1)

    def worker() -> None:
        try:
            results.put((True, func()))
        except Exception as exc:  # noqa: BLE001 - chuyển nguyên ngoại lệ sang luồng UI
            results.put((False, exc))

    def poll() -> None:
        try:
            ok, value = results.get_nowait()
        except queue.Empty:
            try:
                widget.after(POLL_MS, poll)
            except tk.TclError:  # widget đã bị huỷ
                logger.debug("Widget đã huỷ, bỏ tác vụ nền")
            return
        try:
            if not widget.winfo_exists():
                return
        except tk.TclError:
            return
        if ok:
            on_success(value)
        else:
            on_error(value)

    threading.Thread(target=worker, name="ui-background", daemon=True).start()
    widget.after(POLL_MS, poll)
