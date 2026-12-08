"""Giao diện Tkinter. Quy tắc: UI chỉ gọi **service** (qua `UIContext.services`), không viết SQL,
không gọi repository trực tiếp; giao tiếp giữa các widget qua `EventBus` (xem `events.py`)."""
