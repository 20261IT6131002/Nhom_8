"""Lớp cha cho dataclass ánh xạ một dòng bảng MySQL."""

from __future__ import annotations

import json
from dataclasses import MISSING, dataclass, field, fields
from typing import Any, TypeVar

T = TypeVar("T", bound="RowModel")


def json_field(default_factory=dict):
    """Cột JSON: `from_row` tự `json.loads` khi driver trả về chuỗi."""
    return field(default_factory=default_factory, metadata={"json": True})


@dataclass
class RowModel:
    @classmethod
    def from_row(cls: type[T], row: dict[str, Any]) -> T:
        """Tạo đối tượng từ một dòng `fetch_*` (dict)."""
        values: dict[str, Any] = {}
        for f in fields(cls):
            if f.name not in row:
                if f.default is MISSING and f.default_factory is MISSING:
                    raise KeyError(f"{cls.__name__}.from_row thiếu cột bắt buộc: {f.name}")
                continue
            value = row[f.name]
            if f.metadata.get("json") and isinstance(value, (str, bytes)):
                value = json.loads(value)
            elif f.type == "bool" and value is not None:
                value = bool(value)
            elif f.type == "float" and value is not None:
                value = float(value)
            values[f.name] = value
        return cls(**values)
