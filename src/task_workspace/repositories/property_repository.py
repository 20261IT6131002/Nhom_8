"""Bảng `property_definitions` và `property_values`"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from ..exceptions import NotFoundError, ValidationError
from ..models import PropertyDefinition, PropertyValue
from ..utils.ids import new_id
from .base import BaseRepository

_UPDATABLE_DEF_COLUMNS = frozenset({"name", "slug", "type", "is_required", "position", "config"})


def extract_date_bounds(value_json: dict[str, Any]) -> tuple[datetime | None, datetime | None]:
    """Tách `val_date_start` / `val_date_end` từ `value_json` của thuộc tính Date."""
    return _parse_iso_dt(value_json.get("start")), _parse_iso_dt(value_json.get("end"))


def _parse_iso_dt(raw: Any) -> datetime | None:
    if not raw or not isinstance(raw, str):
        return None
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1]
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


class PropertyRepository(BaseRepository):
    def list_definitions(self, database_id: str) -> list[PropertyDefinition]:
        rows = self._db.fetch_all(
            "SELECT * FROM `property_definitions` WHERE `database_id` = %s ORDER BY `position` ASC, `created_at` ASC",
            (database_id,),
        )
        return [PropertyDefinition.from_row(row) for row in rows]

    def get_definition(self, property_id: str) -> PropertyDefinition | None:
        row = self._db.fetch_one("SELECT * FROM `property_definitions` WHERE `id` = %s", (property_id,))
        return PropertyDefinition.from_row(row) if row is not None else None

    def insert_definition(self, definition: PropertyDefinition) -> PropertyDefinition:
        self._db.execute(
            """
            INSERT INTO `property_definitions`
              (`id`, `database_id`, `name`, `slug`, `type`, `is_system`, `is_required`, `position`, `config`)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                definition.id,
                definition.database_id,
                definition.name,
                definition.slug,
                definition.type,
                int(definition.is_system),
                int(definition.is_required),
                definition.position,
                json.dumps(definition.config, ensure_ascii=False),
            ),
        )
        return self.get_definition(definition.id) or definition

    def update_definition(self, property_id: str, **changes: Any) -> PropertyDefinition:
        invalid = set(changes) - _UPDATABLE_DEF_COLUMNS
        if invalid:
            raise ValidationError(f"Cột không hợp lệ khi cập nhật thuộc tính: {', '.join(sorted(invalid))}")
        if not changes:
            existing = self.get_definition(property_id)
            if existing is None:
                raise NotFoundError(f"Không tìm thấy thuộc tính: {property_id}")
            return existing

        clauses: list[str] = []
        params: list[Any] = []
        for col, val in changes.items():
            clauses.append(f"`{col}` = %s")
            if col == "config":
                params.append(json.dumps(val, ensure_ascii=False))
            elif isinstance(val, bool):
                params.append(int(val))
            else:
                params.append(val)
        params.append(property_id)

        self._db.execute(f"UPDATE `property_definitions` SET {', '.join(clauses)} WHERE `id` = %s", tuple(params))
        updated = self.get_definition(property_id)
        if updated is None:
            raise NotFoundError(f"Không tìm thấy thuộc tính: {property_id}")
        return updated

    def delete_definition(self, property_id: str) -> None:
        self._db.execute("DELETE FROM `property_definitions` WHERE `id` = %s", (property_id,))

    def next_id_code(self, database_id: str) -> tuple[str, int]:
        """Tăng nguyên tử `databases.id_sequence`, trả `(task_code, task_seq)` — thuộc tính ID."""
        with self._db.transaction() as cur:
            cur.execute(
                "UPDATE `databases` SET `id_sequence` = `id_sequence` + 1 WHERE `id` = %s AND `is_deleted` = 0",
                (database_id,),
            )
            cur.execute(
                "SELECT `id_prefix`, `id_sequence` FROM `databases` WHERE `id` = %s AND `is_deleted` = 0",
                (database_id,),
            )
            row = cur.fetchone()
            if row is None:
                raise NotFoundError(f"Không tìm thấy Database: {database_id}")
            seq = int(row["id_sequence"])
            prefix = str(row["id_prefix"])
            return f"{prefix}-{seq}", seq

    def get_values(self, page_id: str) -> list[PropertyValue]:
        rows = self._db.fetch_all("SELECT * FROM `property_values` WHERE `page_id` = %s", (page_id,))
        return [PropertyValue.from_row(row) for row in rows]

    def get_values_for_pages(self, page_ids: list[str]) -> dict[str, list[PropertyValue]]:
        if not page_ids:
            return {}
        placeholders = ", ".join(["%s"] * len(page_ids))
        rows = self._db.fetch_all(
            f"SELECT * FROM `property_values` WHERE `page_id` IN ({placeholders})",
            tuple(page_ids),
        )
        grouped: dict[str, list[PropertyValue]] = {pid: [] for pid in page_ids}
        for row in rows:
            pv = PropertyValue.from_row(row)
            grouped.setdefault(pv.page_id, []).append(pv)
        return grouped

    def upsert_value(self, page_id: str, property_id: str, value_json: dict[str, Any]) -> PropertyValue:
        """INSERT... ON DUPLICATE KEY UPDATE trên (page_id, property_id); đồng bộ val_date_start/end từ JSON."""
        pv_id = new_id()
        d_start, d_end = extract_date_bounds(value_json)
        payload = json.dumps(value_json, ensure_ascii=False)
        self._db.execute(
            """
            INSERT INTO `property_values`
              (`id`, `page_id`, `property_id`, `value_json`, `val_date_start`, `val_date_end`)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
              `value_json` = VALUES(`value_json`),
              `val_date_start` = VALUES(`val_date_start`),
              `val_date_end` = VALUES(`val_date_end`)
            """,
            (pv_id, page_id, property_id, payload, d_start, d_end),
        )
        row = self._db.fetch_one(
            "SELECT * FROM `property_values` WHERE `page_id` = %s AND `property_id` = %s",
            (page_id, property_id),
        )
        if row is not None:
            return PropertyValue.from_row(row)
        return PropertyValue(
            id=pv_id,
            page_id=page_id,
            property_id=property_id,
            value_json=dict(value_json),
            val_date_start=d_start,
            val_date_end=d_end,
        )

    def delete_value(self, page_id: str, property_id: str) -> None:
        self._db.execute(
            "DELETE FROM `property_values` WHERE `page_id` = %s AND `property_id` = %s",
            (page_id, property_id),
        )

    def list_values_by_property(self, property_id: str) -> list[PropertyValue]:
        """Dùng khi đổi kiểu cột để ánh xạ lại toàn bộ giá trị."""
        rows = self._db.fetch_all("SELECT * FROM `property_values` WHERE `property_id` = %s", (property_id,))
        return [PropertyValue.from_row(row) for row in rows]
