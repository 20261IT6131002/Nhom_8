"""Hàm thuần về ngày dùng cho Timeline và Calendar (không cần Tk) — chủ sở hữu: TV-02 (VIEW-04)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from ..theme import OPTION_COLORS
from .value_format import page_value

DATE_FORMAT_ERRORS = (ValueError, TypeError)
WEEKDAY_LABELS = ("T2", "T3", "T4", "T5", "T6", "T7", "CN")
STATUS_COLORS = {"todo": "gray", "in_progress": "blue", "complete": "green"}


def to_date(text: str | None) -> date | None:
    if not text:
        return None
    try:
        return date.fromisoformat(str(text)[:10])
    except DATE_FORMAT_ERRORS:
        return None


def date_property_id(props: dict[str, Any]) -> str | None:
    """Thuộc tính Date làm trục thời gian của View (`view_config.date_property_id`)."""
    return (props.get("view", {}).get("view_config") or {}).get("date_property_id")


def page_range(page: dict[str, Any], property_id: str | None) -> tuple[date, date] | None:
    """`(bắt đầu, kết thúc)` của bản ghi theo thuộc tính Date; không có ngày bắt đầu → None. Thiếu `end` → một ngày."""
    value = (page.get("values") or {}).get(property_id or "") or {}
    start = to_date(value.get("start"))
    if start is None:
        return None
    end = to_date(value.get("end")) or start
    return (start, end) if end >= start else (end, start)


def move_range(start: date, end: date, mode: str, delta_days: int) -> tuple[date, date]:
    """Ngày mới khi kéo thanh `delta_days` ngày: `start` kéo mép trái, `end` kéo mép phải, `move` dời cả thanh.

    Kéo mép vượt qua mép kia thì dừng ở một ngày (không đảo ngược).
    """
    delta = timedelta(days=delta_days)
    if mode == "start":
        return min(start + delta, end), end
    if mode == "end":
        return start, max(end + delta, start)
    return start + delta, end + delta


def month_grid(anchor: date, mode: str = "month") -> list[list[date]]:
    """Lưới các tuần (Thứ 2 → CN): đủ tuần chứa cả tháng của `anchor`, hoặc đúng một tuần ở chế độ `week`."""
    monday = anchor - timedelta(days=anchor.weekday())
    if mode == "week":
        return [[monday + timedelta(days=i) for i in range(7)]]
    first = anchor.replace(day=1)
    start = first - timedelta(days=first.weekday())
    next_month = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
    weeks = []
    day = start
    while day < next_month:
        weeks.append([day + timedelta(days=i) for i in range(7)])
        day += timedelta(days=7)
    return weeks


def shift_anchor(anchor: date, mode: str, step: int) -> date:
    """Sang kỳ trước/sau (`step` = ±1): ±1 tuần ở chế độ tuần, ±1 tháng ở chế độ tháng."""
    if mode == "week":
        return anchor + timedelta(days=7 * step)
    month_index = anchor.year * 12 + anchor.month - 1 + step
    year, month = divmod(month_index, 12)
    return anchor.replace(year=year, month=month + 1, day=1)


def record_color(props: dict[str, Any], page: dict[str, Any]) -> str:
    """Màu thanh/chip của bản ghi: theo nhóm Status (To-do xám, In Progress xanh dương, Complete xanh lá)."""
    for prop in props.get("properties", []):
        if prop.get("type") == "status":
            group = (page_value(page, prop) or {}).get("group")
            return OPTION_COLORS[STATUS_COLORS.get(group, "default")]
    return OPTION_COLORS["blue"]


def split_dated(
    pages: list[dict[str, Any]], property_id: str | None
) -> tuple[list[tuple[dict[str, Any], date, date]], list[dict[str, Any]]]:
    """Tách bản ghi có ngày `(page, start, end)` và bản ghi thiếu ngày (để liệt kê riêng, không vỡ bố cục)."""
    dated, undated = [], []
    for page in pages:
        span = page_range(page, property_id)
        if span is None:
            undated.append(page)
        else:
            dated.append((page, span[0], span[1]))
    return dated, undated


def ordered_with_depth(pages: list[dict[str, Any]], nested: bool) -> list[tuple[dict[str, Any], int]]:
    """Thứ tự dòng: cha rồi tới các con (thụt lề theo cấp) khi `nested`; ngược lại giữ nguyên danh sách phẳng."""
    if not nested:
        return [(p, 0) for p in pages]
    ids = {p["id"] for p in pages}
    children: dict[str | None, list[dict[str, Any]]] = {}
    for page in pages:
        parent = page.get("parent_page_id")
        children.setdefault(parent if parent in ids else None, []).append(page)
    result: list[tuple[dict[str, Any], int]] = []

    def walk(parent: str | None, depth: int) -> None:
        for page in children.get(parent, []):
            result.append((page, depth))
            walk(page["id"], depth + 1)

    walk(None, 0)
    return result
