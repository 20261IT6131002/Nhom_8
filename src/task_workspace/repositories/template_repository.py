"""Bảng `database_templates` — chủ sở hữu: TV-05 (ENG-04)."""

from __future__ import annotations

import json

from ..exceptions import NotFoundError
from ..models import DatabaseTemplate
from .base import BaseRepository


class TemplateRepository(BaseRepository):
    _COLS = "id, database_id, name, icon, is_default, default_properties, template_blocks, created_by"

    def list_by_database(self, database_id: str) -> list[DatabaseTemplate]:
        rows = self._db.fetch_all(
            f"SELECT {self._COLS} FROM database_templates WHERE database_id = %s ORDER BY created_at ASC",
            (database_id,),
        )
        return [DatabaseTemplate.from_row(r) for r in rows]

    def get(self, template_id: str) -> DatabaseTemplate | None:
        row = self._db.fetch_one(
            f"SELECT {self._COLS} FROM database_templates WHERE id = %s",
            (template_id,),
        )
        return DatabaseTemplate.from_row(row) if row else None

    def get_default(self, database_id: str) -> DatabaseTemplate | None:
        """Mẫu `is_default = 1` — tự áp dụng khi bấm + New (UC-05.1 A1)."""
        row = self._db.fetch_one(
            f"SELECT {self._COLS} FROM database_templates WHERE database_id = %s AND is_default = 1 LIMIT 1",
            (database_id,),
        )
        return DatabaseTemplate.from_row(row) if row else None

    def insert(self, template: DatabaseTemplate) -> DatabaseTemplate:
        self._db.execute(
            """
            INSERT INTO database_templates
                (id, database_id, name, icon, is_default, default_properties, template_blocks, created_by)
            VALUES (%s, %s, %s, %s, %s, CAST(%s AS JSON), CAST(%s AS JSON), %s)
            """,
            (
                template.id,
                template.database_id,
                template.name,
                template.icon,
                int(bool(template.is_default)),
                json.dumps(template.default_properties or {}),
                json.dumps(template.template_blocks or []),
                template.created_by,
            ),
        )
        return template

    def update(self, template_id: str, **changes) -> DatabaseTemplate:
        if not changes:
            tpl = self.get(template_id)
            if tpl is None:
                raise NotFoundError(f"Không tìm thấy template {template_id}")
            return tpl
        fields, params = [], []
        for k, v in changes.items():
            if k in ("default_properties", "template_blocks"):
                fields.append(f"{k} = CAST(%s AS JSON)")
                params.append(json.dumps(v))
            elif k == "is_default":
                fields.append(f"{k} = %s")
                params.append(int(bool(v)))
            else:
                fields.append(f"{k} = %s")
                params.append(v)
        params.append(template_id)
        self._db.execute(
            f"UPDATE database_templates SET {', '.join(fields)} WHERE id = %s",
            tuple(params),
        )
        tpl = self.get(template_id)
        if tpl is None:
            raise NotFoundError(f"Không tìm thấy template {template_id}")
        return tpl

    def delete(self, template_id: str) -> None:
        self._db.execute("DELETE FROM database_templates WHERE id = %s", (template_id,))
