"""Bảng `databases`"""

from __future__ import annotations

from ..exceptions import NotFoundError, ValidationError
from ..models import DatabaseDef
from .base import BaseRepository

_UPDATABLE_COLUMNS = frozenset(
    {
        "name",
        "description",
        "icon",
        "cover_url",
        "id_prefix",
        "sub_items_enabled",
        "dependencies_enabled",
        "dependency_shift_mode",
    }
)


class DatabaseRepository(BaseRepository):
    def list_by_workspace(self, workspace_id: str, include_deleted: bool = False) -> list[DatabaseDef]:
        sql = "SELECT * FROM `databases` WHERE `workspace_id` = %s"
        if not include_deleted:
            sql += " AND `is_deleted` = 0"
        sql += " ORDER BY `created_at` ASC"
        return [DatabaseDef.from_row(row) for row in self._db.fetch_all(sql, (workspace_id,))]

    def list_all(self, include_deleted: bool = False) -> list[DatabaseDef]:
        sql = "SELECT * FROM `databases`"
        if not include_deleted:
            sql += " WHERE `is_deleted` = 0"
        sql += " ORDER BY `created_at` ASC"
        return [DatabaseDef.from_row(row) for row in self._db.fetch_all(sql)]

    def get(self, database_id: str, include_deleted: bool = False) -> DatabaseDef | None:
        sql = "SELECT * FROM `databases` WHERE `id` = %s"
        if not include_deleted:
            sql += " AND `is_deleted` = 0"
        row = self._db.fetch_one(sql, (database_id,))
        return DatabaseDef.from_row(row) if row is not None else None

    def insert(self, database: DatabaseDef) -> DatabaseDef:
        self._db.execute(
            """
            INSERT INTO `databases`
              (`id`, `workspace_id`, `name`, `description`, `icon`, `id_prefix`, `id_sequence`,
               `sub_items_enabled`, `dependencies_enabled`, `dependency_shift_mode`, `is_deleted`, `created_by`)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                database.id,
                database.workspace_id,
                database.name,
                database.description,
                database.icon,
                database.id_prefix,
                database.id_sequence,
                int(database.sub_items_enabled),
                int(database.dependencies_enabled),
                database.dependency_shift_mode,
                int(database.is_deleted),
                database.created_by,
            ),
        )
        return self.get(database.id, include_deleted=True) or database

    def update(self, database_id: str, **changes) -> DatabaseDef:
        invalid = set(changes) - _UPDATABLE_COLUMNS
        if invalid:
            raise ValidationError(f"Cột không hợp lệ khi cập nhật Database: {', '.join(sorted(invalid))}")
        if not changes:
            existing = self.get(database_id)
            if existing is None:
                raise NotFoundError(f"Không tìm thấy Database: {database_id}")
            return existing

        clauses: list[str] = []
        params: list[object] = []
        for col, val in changes.items():
            clauses.append(f"`{col}` = %s")
            params.append(int(val) if isinstance(val, bool) else val)
        params.append(database_id)

        affected = self._db.execute(
            f"UPDATE `databases` SET {', '.join(clauses)} WHERE `id` = %s AND `is_deleted` = 0",
            tuple(params),
        )
        updated = self.get(database_id)
        if updated is None or affected == 0 and updated is None:
            raise NotFoundError(f"Không tìm thấy Database: {database_id}")
        return updated

    def set_deleted(self, database_id: str, deleted: bool) -> None:
        """Xoá mềm / khôi phục ( E1: Linked View hiện nút khôi phục)."""
        flag = int(deleted)
        self._db.execute(
            """
            UPDATE `databases`
               SET `is_deleted` = %s,
                   `deleted_at` = CASE WHEN %s = 1 THEN NOW(3) ELSE NULL END
             WHERE `id` = %s
            """,
            (flag, flag, database_id),
        )
