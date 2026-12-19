"""Các hàm thuần định dạng giá trị và tính toán chân cột cho các góc nhìn."""

from __future__ import annotations

from datetime import date
from typing import Any

STATUS_GROUP_LABELS = {"todo": "To-do", "in_progress": "In Progress", "complete": "Complete"}
STATUS_GROUP_ORDER = ("todo", "in_progress", "complete")
NO_VALUE_LABEL = "Không có giá trị"

AGGREGATE_LABELS: dict[str, str] = {
    "count_all": "Count all",
    "count_values": "Count values",
    "percent_empty": "Percent empty",
    "percent_not_empty": "Percent not empty",
    "sum": "Sum",
    "average": "Average",
    "min": "Min",
    "max": "Max",
    "date_range": "Date range",
}
NUMERIC_ONLY = frozenset({"sum", "average", "min", "max"})


def title_property(properties: list[dict[str, Any]]) -> dict[str, Any] | None:
    return next((p for p in properties if p.get("type") == "title"), None)


def page_value(page: dict[str, Any], prop: dict[str, Any]) -> dict[str, Any] | None:
    """Giá trị (value_json) của `prop` trên `page`; với cột Title lấy từ `page["title"]`."""
    if prop.get("type") == "title":
        return {"text": page.get("title", "")}
    if prop.get("type") == "id":
        return {"text": page.get("task_code", "")}
    return (page.get("values") or {}).get(prop["id"])


def format_date(value: str | None) -> str:
    if not value:
        return ""
    try:
        return date.fromisoformat(value[:10]).strftime("%d/%m/%Y")
    except ValueError:
        return value


def format_number(number: float | int) -> str:
    if isinstance(number, float) and number.is_integer():
        return str(int(number))
    return f"{number:.2f}".rstrip("0").rstrip(".") if isinstance(number, float) else str(number)


def display_text(prop: dict[str, Any], value: dict[str, Any] | None) -> str:
    """Chuỗi hiển thị trong ô bảng / dòng danh sách."""
    if not value:
        return ""
    kind = prop.get("type")
    if kind in ("title", "text", "url", "id"):
        return str(value.get("text", ""))
    if kind == "number":
        return format_number(value["number"]) if value.get("number") is not None else ""
    if kind == "rollup":
        if value.get("number") is not None:
            num_txt = format_number(value["number"])
            cfg = prop.get("config") or {}
            fn = str(cfg.get("function") or cfg.get("aggregation") or "")
            if fn.startswith("percent"):
                pct = max(0.0, min(100.0, float(value["number"])))
                filled = round(pct / 20)
                return f"{'█' * filled}{'░' * (5 - filled)} {num_txt}%"
            return num_txt
        if value.get("start"):
            return format_date(value.get("start"))
        return ""
    if kind == "checkbox":
        return "☑" if value.get("checked") else "☐"
    if kind in ("status", "select"):
        return str(value.get("label", ""))
    if kind == "multi_select":
        return ", ".join(value.get("labels", value.get("option_ids", [])))
    if kind == "person":
        return str(value.get("name") or value.get("user_id") or ", ".join(value.get("user_ids", [])))
    if kind == "date":
        start, end = format_date(value.get("start")), format_date(value.get("end"))
        return f"{start} → {end}" if end and end != start else start
    return str(value.get("label") or value.get("text") or "")


def is_empty(prop: dict[str, Any], value: dict[str, Any] | None) -> bool:
    if prop.get("type") == "checkbox":
        return not (value or {}).get("checked")
    return not display_text(prop, value).strip()


def option_choices(prop: dict[str, Any]) -> list[dict[str, Any]]:
    """Các nhãn chọn được của cột Status/Select: `{id, label, group?}` (Status theo thứ tự 3 nhóm)."""
    config = prop.get("config") or {}
    if prop.get("type") == "status":
        groups = config.get("groups", {})
        return [{**o, "group": g} for g in STATUS_GROUP_ORDER for o in groups.get(g, [])]
    if prop.get("type") in ("select", "multi_select"):
        return list(config.get("options", []))
    return []


def choice_value(prop: dict[str, Any], option: dict[str, Any]) -> dict[str, Any]:
    """value_json cho một nhãn đã chọn (khớp docs/data-contract.md)."""
    value = {"option_id": option["id"], "label": option["label"]}
    if prop.get("type") == "status":
        value["group"] = option["group"]
    return value


def visible_columns(props: dict[str, Any], default_width: int = 140) -> list[tuple[dict[str, Any], int]]:
    """Cột hiển thị `(định nghĩa, độ rộng)` theo `view_config.properties_visibility`; Title luôn hiện đầu tiên."""
    properties = sorted(props.get("properties", []), key=lambda p: p.get("position", 0))
    config = (props.get("view", {}).get("view_config") or {}).get("properties_visibility") or []
    by_id = {c["property_id"]: c for c in config}
    result = []
    for prop in properties:
        entry = by_id.get(prop["id"], {})
        if prop.get("type") != "title" and entry.get("visible") is False:
            continue
        fallback = {"title": 260, "date": 190}.get(prop.get("type"), default_width)
        width = int(entry.get("width") or fallback)
        result.append((prop, width))
    return result


def calculate(prop: dict[str, Any], values: list[dict[str, Any] | None], function: str) -> str:
    """Giá trị dòng Calculate của một cột trên tập `values` (đã gom theo nhóm / toàn bảng)."""
    total = len(values)
    filled = [v for v in values if not is_empty(prop, v)]
    if function == "count_all":
        return str(total)
    if function == "count_values":
        return str(len(filled))
    if function in ("percent_empty", "percent_not_empty"):
        if not total:
            return "0%"
        part = total - len(filled) if function == "percent_empty" else len(filled)
        return f"{round(part * 100 / total)}%"
    if function in NUMERIC_ONLY:
        numbers = [v["number"] for v in values if v and v.get("number") is not None]
        if not numbers:
            return ""
        result = {"sum": sum(numbers), "average": sum(numbers) / len(numbers), "min": min(numbers), "max": max(numbers)}
        return format_number(result[function])
    if function == "date_range":
        starts = [v["start"] for v in values if v and v.get("start")]
        ends = [v.get("end") or v["start"] for v in values if v and v.get("start")]
        return f"{format_date(min(starts))} → {format_date(max(ends))}" if starts else ""
    return ""


def available_functions(prop: dict[str, Any]) -> list[str]:
    """Hàm Calculate hợp lệ với kiểu cột (số mới có Sum/Average/Min/Max; ngày mới có Date range)."""
    kind = prop.get("type")
    result = []
    for fn in AGGREGATE_LABELS:
        if fn in NUMERIC_ONLY and kind not in ("number", "rollup"):
            continue
        if fn == "date_range" and kind != "date":
            continue
        result.append(fn)
    return result
