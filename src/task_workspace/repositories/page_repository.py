"""Bảng `pages` (+ cây Sub-items qua `parent_page_id`)"""

from __future__ import annotations

import json
from typing import Any

from ..exceptions import NotFoundError, ValidationError
from ..models import Page, PageWithValues, PropertyDefinition, PropertyValue, ViewQuery
from ..utils.ids import new_id
from .base import BaseRepository
from .property_repository import extract_date_bounds

_UPDATABLE_COLUMNS = frozenset(
    {"title", "parent_page_id", "icon", "cover_url", "sort_order", "is_archived", "updated_by"}
)


class PageRepository(BaseRepository):
    def get(self, page_id: str) -> Page | None:
        row = self._db.fetch_one("SELECT * FROM `pages` WHERE `id` = %s AND `is_deleted` = 0", (page_id,))
        return Page.from_row(row) if row is not None else None

    def get_with_values(self, page_id: str) -> PageWithValues | None:
        page = self.get(page_id)
        if page is None:
            return None
        rows = self._db.fetch_all("SELECT * FROM `property_values` WHERE `page_id` = %s", (page_id,))
        values = {pv.property_id: pv.value_json for pv in (PropertyValue.from_row(r) for r in rows)}
        return PageWithValues(page=page, values=values)

    def list_by_database(self, database_id: str) -> list[Page]:
        rows = self._db.fetch_all(
            "SELECT * FROM `pages` WHERE `database_id` = %s AND `is_deleted` = 0 ORDER BY `sort_order` ASC",
            (database_id,),
        )
        return [Page.from_row(row) for row in rows]

    def list_dashboards(self, workspace_id: str) -> list[Page]:
        rows = self._db.fetch_all(
            """
            SELECT * FROM `pages`
             WHERE `workspace_id` = %s AND `page_kind` = 'dashboard' AND `is_deleted` = 0
             ORDER BY `sort_order` ASC
            """,
            (workspace_id,),
        )
        return [Page.from_row(row) for row in rows]

    def insert(self, page: Page, values: dict[str, dict[str, Any]] | None = None) -> Page:
        """Tạo Page + giá trị thuộc tính trong MỘT transaction. `task_code` do trigger MySQL sinh (`TASK-N`)."""
        with self._db.transaction() as cur:
            cur.execute(
                """
                INSERT INTO `pages`
                  (`id`, `workspace_id`, `database_id`, `parent_page_id`, `page_kind`, `title`,
                   `task_code`, `task_seq`, `icon`, `sort_order`, `is_archived`, `is_deleted`, `created_by`)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    page.id,
                    page.workspace_id,
                    page.database_id,
                    page.parent_page_id,
                    page.page_kind,
                    page.title,
                    page.task_code,
                    page.task_seq,
                    page.icon,
                    page.sort_order,
                    int(page.is_archived),
                    int(page.is_deleted),
                    page.created_by,
                ),
            )
            for prop_id, val_json in (values or {}).items():
                if not val_json:
                    continue
                d_start, d_end = extract_date_bounds(val_json)
                cur.execute(
                    """
                    INSERT INTO `property_values`
                      (`id`, `page_id`, `property_id`, `value_json`, `val_date_start`, `val_date_end`)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                      `value_json` = VALUES(`value_json`),
                      `val_date_start` = VALUES(`val_date_start`),
                      `val_date_end` = VALUES(`val_date_end`)
                    """,
                    (new_id(), page.id, prop_id, json.dumps(val_json, ensure_ascii=False), d_start, d_end),
                )
            cur.execute("SELECT * FROM `pages` WHERE `id` = %s", (page.id,))
            row = cur.fetchone()
            return Page.from_row(row) if row is not None else page

    def update(self, page_id: str, **changes: Any) -> Page:
        invalid = set(changes) - _UPDATABLE_COLUMNS
        if invalid:
            raise ValidationError(f"Cột không hợp lệ khi cập nhật Page: {', '.join(sorted(invalid))}")
        if not changes:
            existing = self.get(page_id)
            if existing is None:
                raise NotFoundError(f"Không tìm thấy Page: {page_id}")
            return existing

        clauses: list[str] = []
        params: list[Any] = []
        for col, val in changes.items():
            clauses.append(f"`{col}` = %s")
            params.append(int(val) if isinstance(val, bool) else val)
        params.append(page_id)

        self._db.execute(
            f"UPDATE `pages` SET {', '.join(clauses)} WHERE `id` = %s AND `is_deleted` = 0",
            tuple(params),
        )
        updated = self.get(page_id)
        if updated is None:
            raise NotFoundError(f"Không tìm thấy Page: {page_id}")
        return updated

    def set_deleted(self, page_id: str, deleted: bool) -> None:
        flag = int(deleted)
        self._db.execute(
            """
            UPDATE `pages`
               SET `is_deleted` = %s,
                   `deleted_at` = CASE WHEN %s = 1 THEN NOW(3) ELSE NULL END
             WHERE `id` = %s
            """,
            (flag, flag, page_id),
        )

    def move(self, page_id: str, sort_order: float) -> None:
        """Cập nhật `sort_order` (fractional indexing) khi kéo thả."""
        self._db.execute(
            "UPDATE `pages` SET `sort_order` = %s WHERE `id` = %s AND `is_deleted` = 0",
            (sort_order, page_id),
        )

    def list_children(self, parent_page_id: str) -> list[Page]:
        """Sub-items trực tiếp; cây nhiều cấp dùng `WITH RECURSIVE` (xem `database/03_verify_queries_mysql.sql`)."""
        rows = self._db.fetch_all(
            "SELECT * FROM `pages` WHERE `parent_page_id` = %s AND `is_deleted` = 0 ORDER BY `sort_order` ASC",
            (parent_page_id,),
        )
        return [Page.from_row(row) for row in rows]

    def query(
        self,
        query: ViewQuery,
        *,
        compiled_sql: str = "",
        compiled_params: tuple[Any, ...] = (),
    ) -> list[PageWithValues]:
        """Chạy truy vấn đã biên dịch bởi Filter/Sort Engine."""
        if not compiled_sql and query.filter.conditions:
            from ..services.filter_engine import FilterEngine

            def_rows = self._db.fetch_all(
                "SELECT * FROM `property_definitions` WHERE `database_id` = %s",
                (query.database_id,),
            )
            defs = {d.id: d for d in (PropertyDefinition.from_row(r) for r in def_rows)}
            compiled = FilterEngine().compile(query.filter, defs, query.current_user_id)
            compiled_sql, compiled_params = compiled.sql, compiled.params

        sql = "SELECT p.* FROM `pages` p WHERE p.`database_id` = %s AND p.`is_deleted` = 0"
        params: list[Any] = [query.database_id]
        if compiled_sql:
            sql += f" AND ({compiled_sql})"
            params.extend(compiled_params)
        sql += " ORDER BY p.`sort_order` ASC, p.`created_at` ASC"

        page_rows = self._db.fetch_all(sql, tuple(params))
        pages = [Page.from_row(row) for row in page_rows]
        if not pages:
            return []

        page_ids = [p.id for p in pages]
        placeholders = ", ".join(["%s"] * len(page_ids))
        pv_rows = self._db.fetch_all(
            f"SELECT * FROM `property_values` WHERE `page_id` IN ({placeholders})",
            tuple(page_ids),
        )
        values_by_page: dict[str, dict[str, dict[str, Any]]] = {pid: {} for pid in page_ids}
        for row in pv_rows:
            pv = PropertyValue.from_row(row)
            values_by_page.setdefault(pv.page_id, {})[pv.property_id] = pv.value_json

        return [PageWithValues(page=p, values=values_by_page.get(p.id, {})) for p in pages]
