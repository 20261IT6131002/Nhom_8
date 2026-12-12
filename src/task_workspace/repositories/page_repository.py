"""Bảng `pages` (+ cây Sub-items qua `parent_page_id`) — chủ sở hữu: TV-04 (API-01, API-04, API-05)."""

from __future__ import annotations

import json
from datetime import date, datetime, time
from typing import Any

from ..exceptions import NotFoundError, ValidationError
from ..models import Page, PageWithValues, ViewQuery
from ..utils.ids import new_id
from ..utils.property_values import default_property_value, normalize_property_value
from .base import BaseRepository


class PageRepository(BaseRepository):
    def get(self, page_id: str) -> Page | None:
        row = self._run(lambda: self._db.fetch_one(
            "SELECT * FROM pages WHERE id = %s AND is_deleted = 0", (page_id,)
        ))
        return Page.from_row(row) if row else None

    def database_context(self, database_id: str) -> dict[str, Any]:
        row = self._run(lambda: self._db.fetch_one(
            "SELECT id, workspace_id FROM `databases` WHERE id = %s AND is_deleted = 0", (database_id,)
        ))
        if not row:
            raise NotFoundError("Không tìm thấy Database.")
        return row

    def siblings(self, page_id: str) -> list[Page]:
        page = self.get(page_id)
        if page is None:
            raise NotFoundError("Không tìm thấy Task.")
        rows = self._run(lambda: self._db.fetch_all(
            "SELECT * FROM pages WHERE database_id = %s AND parent_page_id <=> %s AND is_deleted = 0 "
            "ORDER BY sort_order, created_at, id",
            (page.database_id, page.parent_page_id),
        ))
        return [Page.from_row(row) for row in rows]

    def insert(self, page: Page, values: dict[str, dict] | None = None) -> Page:
        """Tạo Page + giá trị thuộc tính trong MỘT transaction. `task_code` do trigger MySQL sinh (`TASK-N`)."""
        values = values or {}

        def operation() -> Page:
            with self._db.transaction() as cursor:
                cursor.execute(
                    "INSERT INTO pages "
                    "(id, workspace_id, database_id, parent_page_id, page_kind, title, created_by) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                    (page.id, page.workspace_id, page.database_id, page.parent_page_id,
                     page.page_kind, page.title, page.created_by),
                )
                cursor.execute(
                    "SELECT id, type, config FROM property_definitions WHERE database_id = %s",
                    (page.database_id,),
                )
                definition_rows = cursor.fetchall()
                definitions = {row["id"]: (row["type"], self._decode(row["config"])) for row in definition_rows}
                title_id = next((row["id"] for row in definition_rows if row["type"] == "title"), None)
                if title_id is None:
                    raise ValidationError("Database phải có thuộc tính Title gốc.", "database_id")
                prepared_values = {
                    prop_id: default
                    for prop_id, (kind, config) in definitions.items()
                    if (default := default_property_value(kind, config)) is not None
                }
                prepared_values.update(values)
                if title_id not in values:
                    prepared_values[title_id] = {"text": page.title}
                for property_id, raw in prepared_values.items():
                    if property_id not in definitions:
                        raise ValidationError("Thuộc tính không thuộc Database của Task.", "property_id")
                    kind = definitions[property_id][0]
                    value = normalize_property_value(kind, raw)
                    self._write_value(cursor, page.id, property_id, kind, value)
                    if property_id == title_id:
                        cursor.execute("UPDATE pages SET title = %s WHERE id = %s", (value["text"][:500], page.id))
            row = self._db.fetch_one("SELECT * FROM pages WHERE id = %s", (page.id,))
            if not row:
                raise NotFoundError("Không thể đọc lại Task vừa tạo.")
            return Page.from_row(row)

        return self._run(operation)

    def update(self, page_id: str, **changes: Any) -> Page:
        title = changes.get("title")
        if title is None:
            page = self.get(page_id)
            if page is None:
                raise NotFoundError("Không tìm thấy Task.")
            return page
        if not isinstance(title, str) or len(title) > 500:
            raise ValidationError("Tiêu đề phải là văn bản tối đa 500 ký tự.", "title")

        def operation() -> Page:
            with self._db.transaction() as cursor:
                cursor.execute(
                    "UPDATE pages SET title = %s WHERE id = %s AND is_deleted = 0",
                    (title, page_id),
                )
                if cursor.rowcount == 0:
                    cursor.execute("SELECT id FROM pages WHERE id = %s AND is_deleted = 0", (page_id,))
                    row = cursor.fetchone()
                    if not row:
                        raise NotFoundError("Không tìm thấy Task.")
                cursor.execute(
                    "SELECT id FROM property_definitions WHERE database_id = "
                    "(SELECT database_id FROM pages WHERE id = %s) AND type = 'title'",
                    (page_id,),
                )
                title_prop = cursor.fetchone()
                if title_prop:
                    self._write_value(cursor, page_id, title_prop["id"], "title", {"text": title})
            row = self._db.fetch_one("SELECT * FROM pages WHERE id = %s AND is_deleted = 0", (page_id,))
            if not row:
                raise NotFoundError("Không tìm thấy Task.")
            return Page.from_row(row)

        return self._run(operation)

    def set_deleted(self, page_id: str, deleted: bool) -> None:
        def operation() -> None:
            count = self._db.execute(
                "UPDATE pages SET is_deleted = %s, deleted_at = "
                "CASE WHEN %s = 1 THEN CURRENT_TIMESTAMP(3) ELSE NULL END "
                "WHERE id = %s AND is_deleted <> %s",
                (int(deleted), int(deleted), page_id, int(deleted)),
            )
            if count == 0:
                row = self._db.fetch_one("SELECT id FROM pages WHERE id = %s", (page_id,))
                if not row:
                    raise NotFoundError("Không tìm thấy Task.")

        self._run(operation)

    def move(self, page_id: str, sort_order: float) -> None:
        """Cập nhật `sort_order` (fractional indexing) khi kéo thả."""
        def operation() -> None:
            count = self._db.execute(
                "UPDATE pages SET sort_order = %s WHERE id = %s AND is_deleted = 0",
                (sort_order, page_id),
            )
            if count == 0 and self.get(page_id) is None:
                raise NotFoundError("Không tìm thấy Task.")

        self._run(operation)

    def list_children(self, parent_page_id: str) -> list[Page]:
        """Sub-items trực tiếp; cây nhiều cấp dùng `WITH RECURSIVE` (xem `database/03_verify_queries_mysql.sql`)."""
        rows = self._run(lambda: self._db.fetch_all(
            "SELECT * FROM pages WHERE parent_page_id = %s AND is_deleted = 0 "
            "ORDER BY sort_order, created_at, id",
            (parent_page_id,),
        ))
        return [Page.from_row(row) for row in rows]

    def list_by_database(self, database_id: str) -> list[Page]:
        """List active Tasks in display order."""
        rows = self._run(lambda: self._db.fetch_all(
            "SELECT * FROM pages WHERE database_id = %s AND is_deleted = 0 "
            "ORDER BY sort_order, created_at, id",
            (database_id,),
        ))
        return [Page.from_row(row) for row in rows]

    def require_active_page(self, page_id: str) -> Page:
        page = self.get(page_id)
        if page is None:
            raise NotFoundError("Không tìm thấy Task.")
        return page

    def get_with_values(self, page_id: str) -> PageWithValues:
        page = self.get(page_id)
        if page is None:
            raise NotFoundError("Không tìm thấy Task.")
        rows = self._run(lambda: self._db.fetch_all(
            "SELECT property_id, value_json FROM property_values WHERE page_id = %s",
            (page_id,),
        ))
        values = {row["property_id"]: self._decode(row["value_json"]) for row in rows}
        return PageWithValues(page=page, values=values)

    def get_property_definition(self, page_id: str, property_id: str) -> dict[str, Any]:
        row = self._run(lambda: self._db.fetch_one(
            "SELECT pd.id, pd.type, p.database_id FROM property_definitions pd "
            "JOIN pages p ON p.database_id = pd.database_id "
            "WHERE p.id = %s AND pd.id = %s AND p.is_deleted = 0",
            (page_id, property_id),
        ))
        if not row:
            raise NotFoundError("Không tìm thấy Task hoặc thuộc tính.")
        return row

    def set_property_value(
        self, page_id: str, property_id: str, raw_value: dict[str, Any]
    ) -> tuple[dict | None, dict, str, str]:
        """Upsert a normalized property value and return old/new values and scope."""
        def operation() -> tuple[dict | None, dict, str, str]:
            with self._db.transaction() as cursor:
                cursor.execute(
                    "SELECT p.database_id, pd.type FROM pages p JOIN property_definitions pd "
                    "ON pd.database_id = p.database_id WHERE p.id = %s AND pd.id = %s AND p.is_deleted = 0",
                    (page_id, property_id),
                )
                definition = cursor.fetchone()
                if not definition:
                    raise NotFoundError("Không tìm thấy Task hoặc thuộc tính.")
                kind = definition["type"]
                value = self.normalize_value(kind, raw_value)
                cursor.execute(
                    "SELECT value_json FROM property_values WHERE page_id = %s AND property_id = %s FOR UPDATE",
                    (page_id, property_id),
                )
                old_row = cursor.fetchone()
                old_value = self._decode(old_row["value_json"]) if old_row else None
                self._write_value(cursor, page_id, property_id, kind, value)
                if kind == "title":
                    cursor.execute("UPDATE pages SET title = %s WHERE id = %s", (value["text"][:500], page_id))
            return old_value, value, kind, definition["database_id"]

        return self._run(operation)

    @classmethod
    def normalize_value(cls, kind: str, value: Any) -> dict[str, Any]:
        """Normalize user input to the JSON contract and validate its basic shape."""
        return normalize_property_value(kind, value)

    @staticmethod
    def _date_string(value: Any) -> str | None:
        if value is None:
            return None
        if isinstance(value, (date, datetime)):
            return value.isoformat()
        return str(value)

    @staticmethod
    def _date_datetime(value: Any) -> datetime | None:
        if value in (None, ""):
            return None
        if isinstance(value, datetime):
            return value.replace(tzinfo=None)
        if isinstance(value, date):
            return datetime.combine(value, time.min)
        try:
            parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError as error:
            raise ValidationError("Ngày không hợp lệ.", "value") from error
        return parsed.replace(tzinfo=None)

    @classmethod
    def _write_value(cls, cursor: Any, page_id: str, property_id: str, kind: str, value: dict[str, Any]) -> None:
        start = cls._date_datetime(value.get("start")) if kind == "date" else None
        end = cls._date_datetime(value.get("end")) if kind == "date" else None
        cursor.execute(
            "INSERT INTO property_values (id, page_id, property_id, value_json, val_date_start, val_date_end) "
            "VALUES (%s, %s, %s, %s, %s, %s) ON DUPLICATE KEY UPDATE "
            "value_json = VALUES(value_json), val_date_start = VALUES(val_date_start), "
            "val_date_end = VALUES(val_date_end)",
            (new_id(), page_id, property_id, json.dumps(value, ensure_ascii=False, separators=(",", ":")), start, end),
        )

    @staticmethod
    def _decode(value: Any) -> dict[str, Any]:
        if isinstance(value, (str, bytes)):
            return json.loads(value)
        return value

    def query(self, query: ViewQuery, compiled_filter: Any | None = None) -> list[PageWithValues]:
        """Fetch filtered and sorted pages using generated property columns (API-04/API-05)."""
        where = ["p.database_id = %s", "p.is_deleted = 0", "p.is_archived = 0"]
        join_params: list[Any] = []
        joins = []
        order = []
        prop_types: dict[str, str] = {}
        if query.sorts:
            prop_rows = self._run(lambda: self._db.fetch_all(
                "SELECT id, type FROM property_definitions WHERE database_id = %s",
                (query.database_id,),
            ))
            prop_types = {row["id"]: row["type"] for row in prop_rows}
        for index, rule in enumerate(query.sorts):
            alias = f"pv_sort_{index}"
            joins.append(
                f"LEFT JOIN property_values {alias} ON {alias}.page_id = p.id AND {alias}.property_id = %s"
            )
            join_params.append(rule.property_id)
            direction = str(rule.direction).lower()
            if direction not in {"asc", "desc"}:
                raise ValidationError("Sort direction chỉ nhận asc hoặc desc.", "sort_config")
            kind = prop_types.get(rule.property_id)
            if kind is None:
                raise ValidationError("Sort tham chiếu thuộc tính không tồn tại.", "sort_config")
            column = {
                "title": "p.title",
                "id": "p.task_code",
                "number": f"{alias}.val_number",
                "checkbox": f"{alias}.val_bool",
                "date": f"{alias}.val_date_start",
                "status": f"{alias}.val_option_id",
                "select": f"{alias}.val_option_id",
                "person": f"{alias}.val_user_id",
                "text": f"{alias}.val_text",
                "url": f"{alias}.val_text",
                "multi_select": f"{alias}.val_text",
                "created_time": "p.created_at",
                "last_edited_time": "p.updated_at",
            }.get(kind, f"{alias}.val_text")
            if kind in {"number", "checkbox", "date", "created_time", "last_edited_time"}:
                order.append(f"({column} IS NULL) ASC")
            else:
                order.append(f"({column} IS NULL OR {column} = '') ASC")
            if kind == "status":
                order.append(
                    f"CASE {alias}.val_status_group WHEN 'todo' THEN 0 WHEN 'in_progress' THEN 1 "
                    f"WHEN 'complete' THEN 2 ELSE 3 END {direction.upper()}"
                )
            order.append(f"{column} {direction.upper()}")
        params: list[Any] = [*join_params, query.database_id]
        if compiled_filter is not None and compiled_filter.sql:
            where.append(compiled_filter.sql)
            params.extend(compiled_filter.params)
        sql = "SELECT p.* FROM pages p " + " ".join(joins) + " WHERE " + " AND ".join(where)
        order_clause = ", ".join(order) + ", " if order else ""
        sql += f" ORDER BY {order_clause}p.sort_order, p.created_at, p.id"
        rows = self._run(lambda: self._db.fetch_all(sql, tuple(params)))
        if not rows:
            return []
        pages = [Page.from_row(row) for row in rows]
        page_ids = [page.id for page in pages]
        placeholders = ", ".join(["%s"] * len(page_ids))
        value_rows = self._run(lambda: self._db.fetch_all(
            f"SELECT page_id, property_id, value_json FROM property_values WHERE page_id IN ({placeholders})",
            tuple(page_ids),
        ))
        by_page: dict[str, dict[str, Any]] = {page.id: {} for page in pages}
        for value in value_rows:
            by_page[value["page_id"]][value["property_id"]] = self._decode(value["value_json"])
        return [PageWithValues(page, by_page[page.id]) for page in pages]
