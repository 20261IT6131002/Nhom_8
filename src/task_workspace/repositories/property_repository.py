"""Bảng `property_definitions` và `property_values` — chủ sở hữu: TV-04 (API-02)."""

from __future__ import annotations

import json
from datetime import date, datetime, time
from typing import Any

from ..exceptions import NotFoundError, SchemaError, ValidationError
from ..models import PropertyDefinition, PropertyValue
from ..utils.ids import new_id
from ..utils.property_values import (
    convert_property_value,
    default_property_value,
    normalize_property_value,
    property_slug,
)
from .base import BaseRepository


class PropertyRepository(BaseRepository):
    # ---- schema cột ----
    def list_definitions(self, database_id: str) -> list[PropertyDefinition]:
        rows = self._run(lambda: self._db.fetch_all(
            "SELECT * FROM property_definitions WHERE database_id = %s ORDER BY position, created_at, id",
            (database_id,),
        ))
        return [PropertyDefinition.from_row(row) for row in rows]

    def get_definition(self, property_id: str) -> PropertyDefinition | None:
        row = self._run(lambda: self._db.fetch_one(
            "SELECT * FROM property_definitions WHERE id = %s", (property_id,)
        ))
        return PropertyDefinition.from_row(row) if row else None

    def insert_definition(self, definition: PropertyDefinition) -> PropertyDefinition:
        def operation() -> PropertyDefinition:
            with self._db.transaction() as cursor:
                cursor.execute(
                    "SELECT id FROM `databases` WHERE id = %s AND is_deleted = 0 FOR UPDATE",
                    (definition.database_id,),
                )
                if not cursor.fetchone():
                    raise NotFoundError("Không tìm thấy Database.")
                base = property_slug(definition.slug or definition.name)
                cursor.execute(
                    "SELECT slug FROM property_definitions WHERE database_id = %s FOR UPDATE",
                    (definition.database_id,),
                )
                used = {row["slug"] for row in cursor.fetchall()}
                slug = base
                suffix = 2
                while slug in used:
                    slug = f"{base}_{suffix}"
                    suffix += 1
                cursor.execute(
                    "INSERT INTO property_definitions "
                    "(id, database_id, name, slug, type, is_system, is_required, position, config) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (definition.id, definition.database_id, definition.name, slug, definition.type,
                     int(definition.is_system), int(definition.is_required), definition.position,
                     self._json(definition.config)),
                )
                default = default_property_value(definition.type, definition.config)
                if default is not None:
                    cursor.execute(
                        "SELECT id FROM pages WHERE database_id = %s AND is_deleted = 0",
                        (definition.database_id,),
                    )
                    pages = cursor.fetchall()
                    for page in pages:
                        self._write_value(cursor, page["id"], definition.id, definition.type, default)
            row = self._db.fetch_one("SELECT * FROM property_definitions WHERE id = %s", (definition.id,))
            if not row:
                return PropertyDefinition(**{**definition.__dict__, "slug": slug})
            return PropertyDefinition.from_row(row)

        return self._run(operation)

    def update_definition(self, property_id: str, **changes: Any) -> PropertyDefinition:
        allowed = {"name", "slug", "config", "position", "is_required"}
        updates = {key: value for key, value in changes.items() if key in allowed}
        if not updates:
            definition = self.get_definition(property_id)
            if definition is None:
                raise NotFoundError("Không tìm thấy thuộc tính.")
            return definition
        def operation() -> PropertyDefinition:
            with self._db.transaction() as cursor:
                cursor.execute("SELECT * FROM property_definitions WHERE id = %s FOR UPDATE", (property_id,))
                current = cursor.fetchone()
                if not current:
                    raise NotFoundError("Không tìm thấy thuộc tính.")
                if "name" in updates and "slug" not in updates:
                    updates["slug"] = property_slug(str(updates["name"]))
                if "slug" in updates:
                    cursor.execute("SELECT id FROM `databases` WHERE id = %s FOR UPDATE", (current["database_id"],))
                    cursor.fetchone()
                    base = property_slug(str(updates["slug"]))
                    cursor.execute(
                        "SELECT slug FROM property_definitions WHERE database_id = %s AND id <> %s FOR UPDATE",
                        (current["database_id"], property_id),
                    )
                    used = {row["slug"] for row in cursor.fetchall()}
                    slug, suffix = base, 2
                    while slug in used:
                        slug = f"{base}_{suffix}"
                        suffix += 1
                    updates["slug"] = slug
                if "config" in updates:
                    updates["config"] = self._json(updates["config"])
                assignments = ", ".join(f"{key} = %s" for key in updates)
                cursor.execute(
                    f"UPDATE property_definitions SET {assignments} WHERE id = %s",
                    (*updates.values(), property_id),
                )
            definition = self.get_definition(property_id)
            if definition is None:
                raise NotFoundError("Không tìm thấy thuộc tính.")
            return definition

        return self._run(operation)

    def delete_definition(self, property_id: str) -> None:
        def operation() -> None:
            with self._db.transaction() as cursor:
                cursor.execute(
                    "SELECT is_system, type FROM property_definitions WHERE id = %s FOR UPDATE",
                    (property_id,),
                )
                definition = cursor.fetchone()
                if not definition:
                    raise NotFoundError("Không tìm thấy thuộc tính.")
                if definition["is_system"] or definition["type"] == "title":
                    raise SchemaError("Không thể xoá thuộc tính Title gốc.")
                cursor.execute("DELETE FROM property_definitions WHERE id = %s", (property_id,))
                if cursor.rowcount == 0:
                    raise NotFoundError("Không tìm thấy thuộc tính.")

        self._run(operation)

    def change_type(self, property_id: str, new_type: str, new_config: dict[str, Any]) -> PropertyDefinition:
        """Change a property type and transform all stored values in one transaction."""
        def operation() -> PropertyDefinition:
            with self._db.transaction() as cursor:
                cursor.execute("SELECT * FROM property_definitions WHERE id = %s FOR UPDATE", (property_id,))
                row = cursor.fetchone()
                if not row:
                    raise NotFoundError("Không tìm thấy thuộc tính.")
                old_definition = PropertyDefinition.from_row(row)
                if old_definition.is_system or old_definition.type == "title":
                    raise SchemaError("Không thể đổi kiểu thuộc tính Title gốc.")
                cursor.execute(
                    "SELECT id, page_id, value_json FROM property_values WHERE property_id = %s FOR UPDATE",
                    (property_id,),
                )
                values = cursor.fetchall()
                for stored in values:
                    value = self._decode(stored["value_json"])
                    converted = convert_property_value(value, old_definition.type, new_type, new_config)
                    normalized = self._normalize_migrated(new_type, converted)
                    self._write_value(
                        cursor, stored["page_id"], property_id, new_type, normalized, value_id=stored["id"]
                    )
                cursor.execute(
                    "UPDATE property_definitions SET type = %s, config = %s WHERE id = %s",
                    (new_type, self._json(new_config), property_id),
                )
            updated = self.get_definition(property_id)
            if updated is None:
                raise NotFoundError("Không tìm thấy thuộc tính.")
            return updated

        return self._run(operation)

    def next_id_code(self, database_id: str) -> tuple[str, int]:
        """Tăng nguyên tử `databases.id_sequence`, trả `(task_code, task_seq)` — thuộc tính ID (US-01.1)."""
        def operation() -> tuple[str, int]:
            with self._db.transaction() as cursor:
                cursor.execute(
                    "UPDATE `databases` SET id_sequence = id_sequence + 1 "
                    "WHERE id = %s AND is_deleted = 0",
                    (database_id,),
                )
                if cursor.rowcount == 0:
                    cursor.execute("SELECT id FROM `databases` WHERE id = %s AND is_deleted = 0", (database_id,))
                    if not cursor.fetchone():
                        raise NotFoundError("Không tìm thấy Database.")
                cursor.execute("SELECT id_prefix, id_sequence FROM `databases` WHERE id = %s", (database_id,))
                row = cursor.fetchone()
                if not row:
                    raise NotFoundError("Không tìm thấy Database.")
                sequence = int(row["id_sequence"])
                return f"{row['id_prefix']}-{sequence}", sequence

        return self._run(operation)

    # ---- giá trị ----
    def get_values(self, page_id: str) -> list[PropertyValue]:
        rows = self._run(lambda: self._db.fetch_all(
            "SELECT * FROM property_values WHERE page_id = %s ORDER BY property_id", (page_id,)
        ))
        return [PropertyValue.from_row(row) for row in rows]

    def upsert_value(self, page_id: str, property_id: str, value_json: dict) -> PropertyValue:
        """INSERT ... ON DUPLICATE KEY UPDATE trên (page_id, property_id); đồng bộ val_date_start/end từ JSON."""
        def operation() -> PropertyValue:
            definition = self.get_definition(property_id)
            if definition is None:
                raise NotFoundError("Không tìm thấy thuộc tính.")
            value = normalize_property_value(definition.type, value_json)
            with self._db.transaction() as cursor:
                self._write_value(cursor, page_id, property_id, definition.type, value)
            row = self._db.fetch_one(
                "SELECT * FROM property_values WHERE page_id = %s AND property_id = %s", (page_id, property_id)
            )
            if not row:
                raise NotFoundError("Không thể đọc lại giá trị thuộc tính.")
            return PropertyValue.from_row(row)

        return self._run(operation)

    def list_values_by_property(self, property_id: str) -> list[PropertyValue]:
        """Dùng khi đổi kiểu cột để ánh xạ lại toàn bộ giá trị (UC-01.1 A1)."""
        rows = self._run(lambda: self._db.fetch_all(
            "SELECT * FROM property_values WHERE property_id = %s ORDER BY page_id", (property_id,)
        ))
        return [PropertyValue.from_row(row) for row in rows]

    @staticmethod
    def _normalize_migrated(kind: str, value: dict[str, Any]) -> dict[str, Any]:
        if kind in {"status", "select"} and value.get("option_id") and value.get("group") is None:
            # A legacy option that did not match remains visible under its original label.
            return value
        return normalize_property_value(kind, value)

    @classmethod
    def _write_value(
        cls,
        cursor: Any,
        page_id: str,
        property_id: str,
        kind: str,
        value: dict[str, Any],
        *,
        value_id: str | None = None,
    ) -> None:
        start = cls._date_datetime(value.get("start")) if kind == "date" else None
        end = cls._date_datetime(value.get("end")) if kind == "date" else None
        cursor.execute(
            "INSERT INTO property_values (id, page_id, property_id, value_json, val_date_start, val_date_end) "
            "VALUES (%s, %s, %s, %s, %s, %s) ON DUPLICATE KEY UPDATE "
            "value_json = VALUES(value_json), val_date_start = VALUES(val_date_start), "
            "val_date_end = VALUES(val_date_end)",
            (value_id or new_id(), page_id, property_id, cls._json(value), start, end),
        )

    @staticmethod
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

    @staticmethod
    def _decode(value: Any) -> Any:
        return json.loads(value) if isinstance(value, (str, bytes)) else value

    @staticmethod
    def _json(value: dict[str, Any]) -> str:
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
