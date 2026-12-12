"""Normalization, defaults, and loss-aware conversion for dynamic property values."""

from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, time
from math import isfinite
from typing import Any

from ..exceptions import SchemaError, ValidationError


def property_slug(name: str) -> str:
    """Build an ASCII slug from a visible property name."""
    normalized = unicodedata.normalize("NFKD", name.replace("đ", "d").replace("Đ", "D"))
    ascii_name = "".join(char for char in normalized if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", "_", ascii_name.lower()).strip("_") or "property"


def normalize_property_value(kind: str, value: Any) -> dict[str, Any]:
    """Normalize a property value to the JSON shape documented for the database."""
    if kind in {"title", "text", "url"}:
        if isinstance(value, dict):
            value = value.get("text", value.get("url", ""))
        if not isinstance(value, str):
            raise ValidationError("Giá trị phải là văn bản.", "value")
        return {"text": value}
    if kind == "number":
        if isinstance(value, dict):
            value = value.get("number")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
            raise ValidationError("Giá trị phải là số hữu hạn.", "value")
        return {"number": value}
    if kind == "checkbox":
        if isinstance(value, dict):
            value = value.get("checked")
        if not isinstance(value, bool):
            raise ValidationError("Giá trị phải là đúng/sai.", "value")
        return {"checked": value}
    if kind == "date":
        if not isinstance(value, dict):
            value = {"start": value}
        start, end = value.get("start"), value.get("end")
        _date_datetime(start)
        _date_datetime(end)
        normalized = {"start": _date_string(start), "end": _date_string(end)}
        if "include_time" in value:
            normalized["include_time"] = bool(value["include_time"])
        return normalized
    if kind in {"status", "select"}:
        if not isinstance(value, dict) or not value.get("option_id"):
            raise ValidationError("Giá trị cần có option_id.", "value")
        return dict(value)
    if kind == "multi_select":
        if not isinstance(value, dict) or not isinstance(value.get("option_ids", []), list):
            raise ValidationError("Giá trị cần có danh sách option_ids.", "value")
        return {"option_ids": list(value.get("option_ids", []))}
    if kind == "person":
        if not isinstance(value, dict):
            raise ValidationError("Giá trị Person phải là JSON object.", "value")
        ids = value.get("user_ids")
        if ids is None and value.get("user_id"):
            ids = [value["user_id"]]
        if not isinstance(ids, list):
            raise ValidationError("Giá trị Person cần user_id hoặc user_ids.", "value")
        result = {"user_ids": ids}
        if ids:
            result["user_id"] = value.get("user_id", ids[0])
        return result
    if kind in {"id", "created_time", "last_edited_time", "rollup", "relation"}:
        raise ValidationError(f"Thuộc tính {kind} được quản lý tự động hoặc qua API chuyên biệt.", "value")
    raise ValidationError("Kiểu thuộc tính không được hỗ trợ.", "value")


def default_property_value(kind: str, config: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Return the stored empty/default value, or None for computed/relationship types."""
    config = config or {}
    if kind == "title":
        return {"text": ""}
    if kind in {"text", "url", "multi_select", "person", "date"}:
        return None
    if kind == "status":
        groups = config.get("groups") or {}
        for group in ("todo", "in_progress", "complete"):
            for option in groups.get(group, []):
                if option.get("id") == config.get("default_option_id"):
                    return {"option_id": option["id"], "label": option.get("label", ""), "group": group}
        for group in ("todo", "in_progress", "complete"):
            options = groups.get(group, [])
            if options:
                option = options[0]
                return {"option_id": option["id"], "label": option.get("label", ""), "group": group}
        return None
    if kind == "select":
        options = config.get("options") or []
        option_id = config.get("default_option_id")
        option = next((item for item in options if item.get("id") == option_id), None)
        option = option or (options[0] if options else None)
        return {"option_id": option["id"], "label": option.get("label", "")} if option else None
    if kind == "number":
        return {"number": 0}
    if kind == "checkbox":
        return {"checked": False}
    return None


def convert_property_value(
    value: dict[str, Any], old_type: str, new_type: str, new_config: dict[str, Any]
) -> dict[str, Any]:
    """Convert a value while retaining unrecognized Select/Status labels."""
    if new_type in {"text", "title", "url"}:
        raw = value.get("text", value.get("url", value.get("label", value.get("number", ""))))
        return {"text": str(raw)}
    if new_type in {"select", "status"}:
        label = str(value.get("label", value.get("text", value.get("option_id", ""))))
        options: list[tuple[str, dict[str, Any]]] = []
        if new_type == "status":
            options = [(group, option) for group, items in (new_config.get("groups") or {}).items() for option in items]
        else:
            options = [("", option) for option in new_config.get("options", [])]
        match = next((pair for pair in options if str(pair[1].get("label", "")).casefold() == label.casefold()), None)
        if match:
            group, option = match
            result = {"option_id": option["id"], "label": option.get("label", label)}
            if new_type == "status":
                result["group"] = group
            return result
        # Retain the old id and visible label so an option not present in the new
        # schema is still recoverable instead of silently discarded.
        result = {"option_id": value.get("option_id", f"legacy_{property_slug(label)}"), "label": label}
        if new_type == "status":
            result["group"] = value.get("group")
        return result
    if new_type == "number":
        raw = value.get("number", value.get("text", value.get("label")))
        try:
            number = float(raw)
        except (TypeError, ValueError) as error:
            raise SchemaError(f"Không thể đổi giá trị {raw!r} sang Number mà không mất dữ liệu.") from error
        if not isfinite(number):
            raise SchemaError("Giá trị Number sau chuyển đổi phải hữu hạn.")
        return {"number": number}
    if new_type == "checkbox":
        raw = value.get("checked", value.get("text", False))
        if isinstance(raw, bool):
            return {"checked": raw}
        if str(raw).casefold() in {"true", "1", "yes", "on"}:
            return {"checked": True}
        if str(raw).casefold() in {"false", "0", "no", "off"}:
            return {"checked": False}
        raise SchemaError(f"Không thể đổi giá trị {raw!r} sang Checkbox mà không mất dữ liệu.")
    if new_type == "date":
        raw = value.get("start", value.get("text"))
        parsed = _date_datetime(raw)
        return {"start": _date_string(parsed), "end": None, "include_time": False}
    if new_type == "multi_select":
        option_id = value.get("option_id")
        return {"option_ids": list(value.get("option_ids") or ([option_id] if option_id else []))}
    if new_type == "person":
        user_id = value.get("user_id")
        return {"user_ids": list(value.get("user_ids") or ([user_id] if user_id else []))}
    raise SchemaError(f"Không hỗ trợ đổi {old_type} sang {new_type}.")


def _date_string(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return str(value)


def _date_datetime(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    if isinstance(value, date):
        return datetime.combine(value, time.min)
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError as error:
        raise ValidationError("Ngày không hợp lệ.", "value") from error
