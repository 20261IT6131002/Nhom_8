"""Callback mà các View (TV-02) "bắn ra" — View không biết Backend xử lý ra sao.

Người dựng màn hình (`ui/app.py`) nối từng callback vào service thật; khi làm với Mock Props thì để mặc định (no-op)
hoặc in ra log. Đây là HỢP ĐỒNG giữa TV-02 (phát), TV-03 (nhận ở Peek/Popover) và TV-04 (service) — đổi phải báo nhóm.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


def _noop(*_args: Any, **_kwargs: Any) -> None:
    return None


@dataclass
class ViewCallbacks:
    # --- thanh Tab / toolbar (VIEW-01) ---
    on_view_select: Callable[[str], None] = _noop  # (view_id)
    on_view_create: Callable[[str, str], None] = _noop  # (name, layout_type)
    on_view_rename: Callable[[str, str], None] = _noop  # (view_id, name)
    on_view_reorder: Callable[[list[str]], None] = _noop  # (ordered_view_ids) sau khi kéo thả tab
    on_open_filter: Callable[[], None] = _noop
    on_open_sort: Callable[[], None] = _noop
    on_open_group: Callable[[], None] = _noop
    on_open_properties: Callable[[], None] = _noop  # popover Schema / visibility
    # --- Table / List (VIEW-02) ---
    on_cell_edit: Callable[[str, str, dict], None] = _noop  # (page_id, property_id, value_json)
    on_column_resize: Callable[[str, int], None] = _noop  # (property_id, width_px)
    # (property_id, aggregate_fn) chân cột; aggregate_fn = "" nghĩa là bỏ hàm đang chọn
    on_calculate_change: Callable[[str, str], None] = _noop
    on_row_open: Callable[[str], None] = _noop  # (page_id) nút OPEN
    on_page_create: Callable[[dict], None] = _noop  # (initial_values) nút + New
    on_page_drop_group: Callable[[str, Any], None] = _noop  # (page_id, group_key) kéo dòng sang nhóm khác
    # --- Board (VIEW-03) ---
    on_card_drop: Callable[[str, Any, str | None], None] = _noop  # (page_id, new_group_key, before_page_id)
    on_board_group_by_change: Callable[[str], None] = _noop  # (property_id) chọn thuộc tính chia cột Board
    # --- Timeline / Calendar (VIEW-04) ---
    on_date_range_resize: Callable[[str, str | None, str | None], None] = _noop  # (page_id, start_iso, end_iso)
    # (property_id) chọn trục thời gian; "" = Database chưa có cột Date → Backend tự tạo (UC-02.1 E1, API-03)
    on_date_property_pick: Callable[[str], None] = _noop
    # --- Sub-items / Dependencies (VIEW-06) ---
    on_subitem_toggle: Callable[[str, bool], None] = _noop  # (page_id, expanded)
    on_subitem_create: Callable[[str], None] = _noop  # (parent_page_id)
    on_dependency_create: Callable[[str, str], None] = _noop  # (blocking_page_id, blocked_page_id) kéo điểm nối
    # --- Linked View (VIEW-05) ---
    on_linked_source_restore: Callable[[str], None] = _noop  # (database_id) nút khôi phục nguồn
