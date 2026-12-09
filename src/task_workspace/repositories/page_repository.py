"""Bảng `pages` (+ cây Sub-items qua `parent_page_id`) — chủ sở hữu: TV-04 (API-01, API-04, API-05)."""

from __future__ import annotations

import json
from datetime import date, datetime, time
from math import isfinite
from typing import Any

from ..exceptions import NotFoundError, ValidationError
from ..models import Page, PageWithValues, ViewQuery
from ..utils.ids import new_id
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
                    "SELECT id, type FROM property_definitions WHERE database_id = %s",
                    (page.database_id,),
                )
                definition_rows = cursor.fetchall()
                definitions = {row["id"]: row["type"] for row in definition_rows}
                title_id = next((row["id"] for row in definition_rows if row["type"] == "title"), None)
                if title_id is None:
                    raise ValidationError("Database phải có thuộc tính Title gốc.", "database_id")
                prepared_values = dict(values)
                if title_id and title_id not in prepared_values:
                    prepared_values[title_id] = {"text": page.title}
                for property_id, raw in prepared_values.items():
                    if property_id not in definitions:
                        raise ValidationError("Thuộc tính không thuộc Database của Task.", "property_id")
                    value = self.normalize_value(definitions[property_id], raw)
                    self._write_value(cursor, page.id, property_id, definitions[property_id], value)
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
        if kind in {"title", "text", "url"}:
            if isinstance(value, dict):
                value = value.get("text", value.get("url", ""))
            if not isinstance(value, str):
                raise ValidationError("Giá trị phải là văn bản.", "value")
            return {"text": value}
        if kind == "number":
            if isinstance(value, dict):
                value = value.get("number")
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
                raise ValidationError("Giá trị phải là số.", "value")
            return {"number": value}
        if kind == "checkbox":
            if isinstance(value, dict):
                value = value.get("checked")
            if not isinstance(value, bool):
                raise ValidationError("Giá trị phải là đúng/sai.", "value")
            return {"checked": value}
        if kind == "date":
            if not isinstance(value, dict):
                value = {"start": value}
            start, end = value.get("start"), value.get("end")
            cls._date_datetime(start)
            cls._date_datetime(end)
            normalized = {"start": cls._date_string(start), "end": cls._date_string(end)}
            if "include_time" in value:
                normalized["include_time"] = bool(value["include_time"])
            return normalized
        if kind in {"status", "select"}:
            if not isinstance(value, dict) or not value.get("option_id"):
                raise ValidationError("Giá trị cần có option_id.", "value")
            return dict(value)
        if kind == "multi_select":
            if not isinstance(value, dict) or not isinstance(value.get("option_ids", []), list):
                raise ValidationError("Giá trị cần có danh sách option_ids.", "value")
            return {"option_ids": list(value.get("option_ids", []))}
        if kind == "person":
            if not isinstance(value, dict):
                raise ValidationError("Giá trị Person phải là JSON object.", "value")
            ids = value.get("user_ids")
            if ids is None and value.get("user_id"):
                ids = [value["user_id"]]
            if not isinstance(ids, list):
                raise ValidationError("Giá trị Person cần user_id hoặc user_ids.", "value")
            result = {"user_ids": ids}
            if ids:
                result["user_id"] = value.get("user_id", ids[0])
            return result
        if kind in {"id", "created_time", "last_edited_time", "rollup", "relation"}:
            raise ValidationError(f"Thuộc tính {kind} được quản lý tự động hoặc qua API chuyên biệt.", "value")
        raise ValidationError("Kiểu thuộc tính không được hỗ trợ.", "value")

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

    def query(self, query: ViewQuery) -> list[PageWithValues]:
        """Chạy truy vấn đã biên dịch bởi Filter/Sort Engine (API-04, API-05)."""
        raise NotImplementedError("API-04")
