"""Bảng `databases` — chủ sở hữu: TV-04 (API-01)."""

from __future__ import annotations

import json
from typing import Any

from ..exceptions import NotFoundError, ValidationError
from ..models import DatabaseDef, PropertyDefinition
from .base import BaseRepository


class DatabaseRepository(BaseRepository):
    def list_by_workspace(self, workspace_id: str, include_deleted: bool = False) -> list[DatabaseDef]:
        sql = "SELECT * FROM `databases` WHERE workspace_id = %s"
        if not include_deleted:
            sql += " AND is_deleted = 0"
        sql += " ORDER BY updated_at DESC, name"
        rows = self._run(lambda: self._db.fetch_all(sql, (workspace_id,)))
        return [DatabaseDef.from_row(row) for row in rows]

    def get(self, database_id: str, include_deleted: bool = False) -> DatabaseDef | None:
        sql = "SELECT * FROM `databases` WHERE id = %s"
        if not include_deleted:
            sql += " AND is_deleted = 0"
        row = self._run(lambda: self._db.fetch_one(sql, (database_id,)))
        return DatabaseDef.from_row(row) if row else None

    def insert(
        self, database: DatabaseDef, properties: list[PropertyDefinition] | None = None
    ) -> DatabaseDef:
        """Insert a database and its initial schema atomically."""
        definitions = properties or []

        def operation() -> DatabaseDef:
            with self._db.transaction() as cursor:
                cursor.execute(
                    "INSERT INTO `databases` (id, workspace_id, name, description, icon, id_prefix, created_by) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                    (database.id, database.workspace_id, database.name, database.description, database.icon,
                     database.id_prefix, database.created_by),
                )
                for prop in definitions:
                    cursor.execute(
                        "INSERT INTO property_definitions "
                        "(id, database_id, name, slug, type, is_system, is_required, position, config) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                        (prop.id, database.id, prop.name, prop.slug, prop.type, int(prop.is_system),
                         int(prop.is_required), prop.position, self._json(prop.config)),
                    )
            row = self._db.fetch_one("SELECT * FROM `databases` WHERE id = %s", (database.id,))
            return DatabaseDef.from_row(row or database.__dict__)

        return self._run(operation)

    def update(self, database_id: str, **changes: Any) -> DatabaseDef:
        allowed = {"name", "description", "icon", "cover_url", "id_prefix"}
        updates = {key: value for key, value in changes.items() if key in allowed}
        if not updates:
            raise ValidationError("Không có thông tin hợp lệ để cập nhật.")
        assignments = ", ".join(f"{key} = %s" for key in updates)

        def operation() -> DatabaseDef:
            count = self._db.execute(
                f"UPDATE `databases` SET {assignments} WHERE id = %s AND is_deleted = 0",
                (*updates.values(), database_id),
            )
            if count == 0:
                exists = self._db.fetch_one(
                    "SELECT id FROM `databases` WHERE id = %s AND is_deleted = 0", (database_id,)
                )
                if not exists:
                    raise NotFoundError("Không tìm thấy Database.")
            row = self._db.fetch_one("SELECT * FROM `databases` WHERE id = %s", (database_id,))
            if not row:
                raise NotFoundError("Không tìm thấy Database.")
            return DatabaseDef.from_row(row)

        return self._run(operation)

    def set_deleted(self, database_id: str, deleted: bool) -> None:
        """Xoá mềm / khôi phục (UC-02.2 E1: Linked View hiện nút khôi phục)."""
        def operation() -> None:
            count = self._db.execute(
                "UPDATE `databases` SET is_deleted = %s, deleted_at = "
                "CASE WHEN %s = 1 THEN CURRENT_TIMESTAMP(3) ELSE NULL END "
                "WHERE id = %s AND is_deleted <> %s",
                (int(deleted), int(deleted), database_id, int(deleted)),
            )
            if count == 0:
                row = self._db.fetch_one("SELECT id FROM `databases` WHERE id = %s", (database_id,))
                if not row:
                    raise NotFoundError("Không tìm thấy Database.")

        self._run(operation)

    @staticmethod
    def _json(value: dict[str, Any]) -> str:
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
