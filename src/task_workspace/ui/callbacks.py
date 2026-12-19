"""Callback mà các View "bắn ra" — View không biết Backend xử lý ra sao."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


def _noop(*_args: Any, **_kwargs: Any) -> None:
    return None


@dataclass
class ViewCallbacks:
    on_view_select: Callable[[str], None] = _noop
    on_view_create: Callable[[str, str], None] = _noop
    on_view_rename: Callable[[str, str], None] = _noop
    on_view_delete: Callable[[str], None] = _noop
    on_view_reorder: Callable[[list[str]], None] = _noop
    on_open_filter: Callable[[], None] = _noop
    on_open_sort: Callable[[], None] = _noop
    on_open_group: Callable[[], None] = _noop
    on_open_properties: Callable[[], None] = _noop
    on_search: Callable[[str], None] = _noop
    on_cell_edit: Callable[[str, str, dict], None] = _noop
    on_column_resize: Callable[[str, int], None] = _noop
    on_calculate_change: Callable[[str, str], None] = _noop
    on_row_open: Callable[[str], None] = _noop
    on_page_create: Callable[[dict], None] = _noop
    on_page_delete: Callable[[str], None] = _noop
    on_page_drop_group: Callable[[str, Any], None] = _noop
    on_card_drop: Callable[[str, Any, str | None], None] = _noop
    on_board_group_by_change: Callable[[str], None] = _noop
    on_date_range_resize: Callable[[str, str | None, str | None], None] = _noop
    on_date_property_pick: Callable[[str], None] = _noop
    on_subitem_toggle: Callable[[str, bool], None] = _noop
    on_subitem_create: Callable[[str], None] = _noop
    on_dependency_create: Callable[[str, str], None] = _noop
    on_linked_source_restore: Callable[[str], None] = _noop
