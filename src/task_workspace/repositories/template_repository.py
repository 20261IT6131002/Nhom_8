"""Bảng `database_templates`"""

from __future__ import annotations

import json
from typing import Any

from ..exceptions import NotFoundError, ValidationError
from ..models import DatabaseTemplate
from .base import BaseRepository

_UPDATABLE_COLUMNS = frozenset({"name", "icon", "is_default", "default_properties", "template_blocks"})


class TemplateRepository(BaseRepository):
    def list_by_database(self, database_id: str) -> list[DatabaseTemplate]:
        rows = self._db.fetch_all(
            "SELECT * FROM `database_templates` WHERE `database_id` = %s ORDER BY `is_default` DESC, `created_at` ASC",
            (database_id,),
        )
        return [DatabaseTemplate.from_row(row) for row in rows]

    def get(self, template_id: str) -> DatabaseTemplate | None:
        row = self._db.fetch_one("SELECT * FROM `database_templates` WHERE `id` = %s", (template_id,))
        return DatabaseTemplate.from_row(row) if row is not None else None

    def get_default(self, database_id: str) -> DatabaseTemplate | None:
        """Mẫu `is_default = 1` — tự áp dụng khi bấm + New."""
        row = self._db.fetch_one(
            "SELECT * FROM `database_templates` WHERE `database_id` = %s AND `is_default` = 1 LIMIT 1",
            (database_id,),
        )
        return DatabaseTemplate.from_row(row) if row is not None else None

    def insert(self, template: DatabaseTemplate) -> DatabaseTemplate:
        with self._db.transaction() as cur:
            if template.is_default:
                cur.execute(
                    "UPDATE `database_templates` SET `is_default` = 0 WHERE `database_id` = %s",
                    (template.database_id,),
                )
            cur.execute(
                """
                INSERT INTO `database_templates`
                  (`id`, `database_id`, `name`, `icon`, `is_default`,
                   `default_properties`, `template_blocks`, `created_by`)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    template.id,
                    template.database_id,
                    template.name,
                    template.icon,
                    int(template.is_default),
                    json.dumps(template.default_properties, ensure_ascii=False),
                    json.dumps(template.template_blocks, ensure_ascii=False),
                    template.created_by,
                ),
            )
        return self.get(template.id) or template

    def update(self, template_id: str, **changes: Any) -> DatabaseTemplate:
        invalid = set(changes) - _UPDATABLE_COLUMNS
        if invalid:
            raise ValidationError(f"Cột không hợp lệ khi cập nhật Template: {', '.join(sorted(invalid))}")
        existing = self.get(template_id)
        if existing is None:
            raise NotFoundError(f"Không tìm thấy Template: {template_id}")
        if not changes:
            return existing

        clauses: list[str] = []
        params: list[Any] = []
        for col, val in changes.items():
            clauses.append(f"`{col}` = %s")
            if col in ("default_properties", "template_blocks"):
                params.append(json.dumps(val, ensure_ascii=False))
            elif isinstance(val, bool):
                params.append(int(val))
            else:
                params.append(val)
        params.append(template_id)

        with self._db.transaction() as cur:
            if changes.get("is_default"):
                cur.execute(
                    "UPDATE `database_templates` SET `is_default` = 0 WHERE `database_id` = %s",
                    (existing.database_id,),
                )
            cur.execute(f"UPDATE `database_templates` SET {', '.join(clauses)} WHERE `id` = %s", tuple(params))
        return self.get(template_id) or existing

    def delete(self, template_id: str) -> None:
        self._db.execute("DELETE FROM `database_templates` WHERE `id` = %s", (template_id,))
