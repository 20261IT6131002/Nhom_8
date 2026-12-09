"""Persistence for database views and linked views (API-03)."""

from __future__ import annotations

import json
from typing import Any

from ..exceptions import NotFoundError, ValidationError
from ..models import DatabaseView, PropertyDefinition
from .base import BaseRepository


class ViewRepository(BaseRepository):
    def list_by_database(self, database_id: str) -> list[DatabaseView]:
        rows = self._run(lambda: self._db.fetch_all(
            "SELECT * FROM database_views WHERE database_id = %s AND host_page_id IS NULL "
            "ORDER BY position, created_at, id", (database_id,),
        ))
        return [DatabaseView.from_row(row) for row in rows]

    def list_by_host_page(self, host_page_id: str) -> list[DatabaseView]:
        rows = self._run(lambda: self._db.fetch_all(
            "SELECT * FROM database_views WHERE host_page_id = %s ORDER BY position, created_at, id",
            (host_page_id,),
        ))
        return [DatabaseView.from_row(row) for row in rows]

    def get(self, view_id: str) -> DatabaseView | None:
        row = self._run(lambda: self._db.fetch_one("SELECT * FROM database_views WHERE id = %s", (view_id,)))
        return DatabaseView.from_row(row) if row else None

    def insert(self, view: DatabaseView) -> DatabaseView:
        def operation() -> DatabaseView:
            with self._db.transaction() as cursor:
                cursor.execute("SELECT id FROM `databases` WHERE id = %s FOR UPDATE", (view.database_id,))
                if not cursor.fetchone():
                    raise NotFoundError("Không tìm thấy Database.")
                cursor.execute(
                    "SELECT COALESCE(MAX(position), -1) + 1 AS next_pos FROM database_views "
                    "WHERE database_id = %s AND host_page_id <=> %s",
                    (view.database_id, view.host_page_id),
                )
                row = cursor.fetchone()
                view.position = int(row["next_pos"] if row else view.position)
                self._insert(cursor, view)
            saved = self.get(view.id)
            if saved is None:
                raise NotFoundError("Không thể đọc lại View vừa tạo.")
            return saved

        return self._run(operation)

    def insert_with_date_property(self, view: DatabaseView, prop: PropertyDefinition) -> DatabaseView:
        """Create a Timeline/Calendar axis and its view atomically."""
        def operation() -> DatabaseView:
            with self._db.transaction() as cursor:
                cursor.execute(
                    "SELECT id FROM `databases` WHERE id = %s AND is_deleted = 0 FOR UPDATE", (view.database_id,)
                )
                if not cursor.fetchone():
                    raise NotFoundError("Không tìm thấy Database nguồn.")
                cursor.execute(
                    "SELECT COALESCE(MAX(position), -1) + 1 AS next_pos FROM database_views "
                    "WHERE database_id = %s AND host_page_id <=> %s",
                    (view.database_id, view.host_page_id),
                )
                row = cursor.fetchone()
                view.position = int(row["next_pos"] if row else view.position)
                cursor.execute(
                    "SELECT COALESCE(MAX(position), -1) + 1 AS next_pos FROM property_definitions "
                    "WHERE database_id = %s", (view.database_id,),
                )
                row = cursor.fetchone()
                prop.position = int(row["next_pos"] if row else prop.position)
                cursor.execute(
                    "INSERT INTO property_definitions "
                    "(id,database_id,name,slug,type,is_system,is_required,position,config) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (prop.id, prop.database_id, prop.name, prop.slug, prop.type, 0, 0, prop.position,
                     self._json(prop.config)),
                )
                self._insert(cursor, view)
            saved = self.get(view.id)
            if saved is None:
                raise NotFoundError("Không thể đọc lại View vừa tạo.")
            return saved

        return self._run(operation)

    def set_date_property(
        self, view_id: str, prop: PropertyDefinition, view_config: dict[str, Any]
    ) -> DatabaseView:
        """Create the Date axis if absent and update its View atomically."""
        def operation() -> DatabaseView:
            selected_config = dict(view_config)
            with self._db.transaction() as cursor:
                cursor.execute(
                    "SELECT database_id FROM database_views WHERE id = %s FOR UPDATE", (view_id,)
                )
                view_row = cursor.fetchone()
                if not view_row:
                    raise NotFoundError("Không tìm thấy View.")
                database_id = view_row["database_id"]
                cursor.execute(
                    "SELECT id FROM `databases` WHERE id = %s AND is_deleted = 0 FOR UPDATE", (database_id,)
                )
                if not cursor.fetchone():
                    raise NotFoundError("Không tìm thấy Database nguồn.")
                cursor.execute(
                    "SELECT id FROM property_definitions WHERE database_id = %s AND type = 'date' "
                    "ORDER BY position, created_at, id LIMIT 1 FOR UPDATE",
                    (database_id,),
                )
                existing = cursor.fetchone()
                if existing:
                    selected_config["date_property_id"] = existing["id"]
                else:
                    cursor.execute(
                        "SELECT COALESCE(MAX(position), -1) + 1 AS next_pos FROM property_definitions "
                        "WHERE database_id = %s", (database_id,),
                    )
                    position_row = cursor.fetchone()
                    prop.position = int(position_row["next_pos"] if position_row else prop.position)
                    cursor.execute(
                        "INSERT INTO property_definitions "
                        "(id,database_id,name,slug,type,is_system,is_required,position,config) "
                        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                        (prop.id, database_id, prop.name, prop.slug, prop.type, 0, 0, prop.position,
                         self._json(prop.config)),
                    )
                    selected_config["date_property_id"] = prop.id
                cursor.execute(
                    "UPDATE database_views SET view_config = %s WHERE id = %s",
                    (self._json(selected_config), view_id),
                )
            saved = self.get(view_id)
            if saved is None:
                raise NotFoundError("Không thể đọc lại View vừa cập nhật.")
            return saved

        return self._run(operation)

    @staticmethod
    def _insert(cursor: Any, view: DatabaseView) -> None:
        cursor.execute(
            "INSERT INTO database_views "
            "(id,database_id,host_page_id,is_linked_view,name,layout_type,position,is_default,view_config,"
            "filter_config,sort_config,group_config,aggregate_config,created_by) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (view.id, view.database_id, view.host_page_id, int(view.is_linked_view), view.name,
             view.layout_type, view.position, int(view.is_default), ViewRepository._json(view.view_config),
             ViewRepository._json(view.filter_config) if view.filter_config is not None else None,
             ViewRepository._json(view.sort_config) if view.sort_config is not None else None,
             ViewRepository._json(view.group_config) if view.group_config is not None else None,
             ViewRepository._json(view.aggregate_config) if view.aggregate_config is not None else None,
             view.created_by),
        )

    def update(self, view_id: str, **changes: Any) -> DatabaseView:
        allowed = {
            "name",
            "layout_type",
            "view_config",
            "filter_config",
            "sort_config",
            "group_config",
            "aggregate_config",
        }
        updates = {key: value for key, value in changes.items() if key in allowed}
        if not updates:
            current = self.get(view_id)
            if current is None:
                raise NotFoundError("Không tìm thấy View.")
            return current

        def operation() -> DatabaseView:
            with self._db.transaction() as cursor:
                cursor.execute("SELECT id FROM database_views WHERE id = %s FOR UPDATE", (view_id,))
                if not cursor.fetchone():
                    raise NotFoundError("Không tìm thấy View.")
                assignments, params = [], []
                for key, value in updates.items():
                    assignments.append(f"{key} = %s")
                    params.append(self._json(value) if key.endswith("_config") else value)
                cursor.execute(f"UPDATE database_views SET {', '.join(assignments)} WHERE id = %s", (*params, view_id))
            saved = self.get(view_id)
            if saved is None:
                raise NotFoundError("Không tìm thấy View.")
            return saved

        return self._run(operation)

    def delete(self, view_id: str) -> None:
        def operation() -> None:
            count = self._db.execute("DELETE FROM database_views WHERE id = %s", (view_id,))
            if not count and self.get(view_id) is None:
                raise NotFoundError("Không tìm thấy View.")
        self._run(operation)

    def reorder(self, ordered_view_ids: list[str]) -> None:
        if len(set(ordered_view_ids)) != len(ordered_view_ids):
            raise ValidationError("Danh sách View bị trùng ID.", "view_ids")

        def operation() -> None:
            with self._db.transaction() as cursor:
                for position, view_id in enumerate(ordered_view_ids):
                    cursor.execute("UPDATE database_views SET position = %s WHERE id = %s", (position, view_id))
                    if cursor.rowcount == 0:
                        cursor.execute("SELECT id FROM database_views WHERE id = %s", (view_id,))
                        if not cursor.fetchone():
                            raise NotFoundError(f"Không tìm thấy View {view_id}.")
        self._run(operation)

    @staticmethod
    def _json(value: Any) -> str:
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
