"""Bảng `database_views` (View gốc và Linked View)"""

from __future__ import annotations

import json
from typing import Any

from ..exceptions import NotFoundError, ValidationError
from ..models import DatabaseView
from .base import BaseRepository

_JSON_COLUMNS = frozenset({"view_config", "filter_config", "sort_config", "group_config", "aggregate_config"})
_UPDATABLE_COLUMNS = frozenset({"name", "layout_type", "position", "is_default"}) | _JSON_COLUMNS


def _dump_json(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False)


class ViewRepository(BaseRepository):
    def list_by_database(self, database_id: str) -> list[DatabaseView]:
        """View gốc (`is_linked_view = 0`) của một Database, theo `position`."""
        rows = self._db.fetch_all(
            """
            SELECT * FROM `database_views`
             WHERE `database_id` = %s AND `is_linked_view` = 0
             ORDER BY `position` ASC, `created_at` ASC
            """,
            (database_id,),
        )
        return [DatabaseView.from_row(row) for row in rows]

    def list_by_host_page(self, host_page_id: str) -> list[DatabaseView]:
        """Linked View nhúng trên một Dashboard."""
        rows = self._db.fetch_all(
            """
            SELECT * FROM `database_views`
             WHERE `host_page_id` = %s AND `is_linked_view` = 1
             ORDER BY `position` ASC, `created_at` ASC
            """,
            (host_page_id,),
        )
        return [DatabaseView.from_row(row) for row in rows]

    def get(self, view_id: str) -> DatabaseView | None:
        row = self._db.fetch_one("SELECT * FROM `database_views` WHERE `id` = %s", (view_id,))
        return DatabaseView.from_row(row) if row is not None else None

    def insert(self, view: DatabaseView) -> DatabaseView:
        self._db.execute(
            """
            INSERT INTO `database_views`
              (`id`, `database_id`, `host_page_id`, `is_linked_view`, `name`, `layout_type`,
               `position`, `is_default`, `view_config`, `filter_config`, `sort_config`,
               `group_config`, `aggregate_config`, `created_by`)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                view.id,
                view.database_id,
                view.host_page_id,
                int(view.is_linked_view),
                view.name,
                view.layout_type,
                view.position,
                int(view.is_default),
                _dump_json(view.view_config) or "{}",
                _dump_json(view.filter_config),
                _dump_json(view.sort_config),
                _dump_json(view.group_config),
                _dump_json(view.aggregate_config),
                view.created_by,
            ),
        )
        return self.get(view.id) or view

    def update(self, view_id: str, **changes: Any) -> DatabaseView:
        invalid = set(changes) - _UPDATABLE_COLUMNS
        if invalid:
            raise ValidationError(f"Cột không hợp lệ khi cập nhật View: {', '.join(sorted(invalid))}")
        if not changes:
            existing = self.get(view_id)
            if existing is None:
                raise NotFoundError(f"Không tìm thấy View: {view_id}")
            return existing

        clauses: list[str] = []
        params: list[Any] = []
        for col, val in changes.items():
            clauses.append(f"`{col}` = %s")
            if col in _JSON_COLUMNS:
                params.append(_dump_json(val))
            elif isinstance(val, bool):
                params.append(int(val))
            else:
                params.append(val)
        params.append(view_id)

        self._db.execute(f"UPDATE `database_views` SET {', '.join(clauses)} WHERE `id` = %s", tuple(params))
        updated = self.get(view_id)
        if updated is None:
            raise NotFoundError(f"Không tìm thấy View: {view_id}")
        return updated

    def delete(self, view_id: str) -> None:
        self._db.execute("DELETE FROM `database_views` WHERE `id` = %s", (view_id,))

    def reorder(self, ordered_view_ids: list[str]) -> None:
        """Ghi lại `position` sau khi kéo thả tab."""
        with self._db.transaction() as cur:
            for idx, view_id in enumerate(ordered_view_ids, start=1):
                cur.execute("UPDATE `database_views` SET `position` = %s WHERE `id` = %s", (idx, view_id))
