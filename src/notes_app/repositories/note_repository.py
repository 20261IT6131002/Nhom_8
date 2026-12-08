"""Chủ sở hữu: TV-03 — nhiệm vụ NOTE-01 (tìm kiếm FULLTEXT do TV-04 bổ sung ở ORG-04)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from ..models import Note, NoteQuery, NoteVersion, Page
from ..models.query import SortField
from ..utils.search import build_boolean_query, escape_like
from .base import BaseRepository


class NoteRepository(BaseRepository):
    # ---- CRUD ----
    def insert(
        self, user_id: int, title: str, content: str, notebook_id: int | None, color: str | None
    ) -> Note:
        raise NotImplementedError("NOTE-01")

    def get_by_id(self, user_id: int, note_id: int, include_trashed: bool = False) -> Note | None:
        """Trả về Note kèm `tags`. None nếu không tồn tại HOẶC không thuộc user_id."""
        raise NotImplementedError("NOTE-01")

    def update(self, user_id: int, note_id: int, **fields) -> Note:
        """Cập nhật các cột trong whitelist: title, content, notebook_id, color, is_pinned, is_archived.

        Tên cột lấy từ whitelist cố định — KHÔNG ghép key của `fields` vào SQL khi chưa kiểm tra.
        """
        raise NotImplementedError("NOTE-01")

    def set_deleted_at(self, user_id: int, note_id: int, when: datetime | None) -> None:
        """`when=None` = khôi phục khỏi thùng rác."""
        raise NotImplementedError("NOTE-01")

    def hard_delete(self, user_id: int, note_id: int) -> None:
        raise NotImplementedError("NOTE-01")

    def purge_trashed_before(self, user_id: int, before: datetime) -> int:
        """Xoá vĩnh viễn ghi chú trong thùng rác có `deleted_at < before`; trả về số dòng."""
        raise NotImplementedError("NOTE-01")

    # ---- danh sách / tìm kiếm ----
    def search(self, user_id: int, query: NoteQuery) -> Page[Note]:
        """Lọc + sắp xếp + phân trang theo `NoteQuery` (ghim luôn lên đầu).

        InnoDB ignores stop words and tokens shorter than `innodb_ft_min_token_size`
        (normally 3). A zero-result full-text query therefore falls back to LIKE so
        short Vietnamese fragments such as ``ghi chu`` still match. All predicates
        remain parameterized; the full-text Boolean operators are escaped separately.
        """
        page = max(1, int(query.page))
        page_size = min(200, max(1, int(query.page_size)))
        filters, params = self._search_filters(user_id, query)
        keyword = (query.keyword or "").strip()
        boolean_query = build_boolean_query(keyword)

        use_fulltext = bool(keyword and boolean_query)
        where_sql = list(filters)
        where_params = list(params)
        if use_fulltext:
            where_sql.append("MATCH(n.title, n.content) AGAINST (%s IN BOOLEAN MODE) > 0")
            where_params.append(boolean_query)
        elif keyword:
            like_pattern = f"%{escape_like(keyword)}%"
            where_sql.append("(n.title LIKE %s ESCAPE '!' OR n.content LIKE %s ESCAPE '!')")
            where_params.extend((like_pattern, like_pattern))

        where_clause = " AND ".join(where_sql) if where_sql else "1 = 1"
        count_row = self._db.fetch_one(
            f"SELECT COUNT(*) AS total FROM notes n WHERE {where_clause}",
            tuple(where_params),
        )
        total = int(count_row["total"]) if count_row else 0

        if use_fulltext and total == 0:
            # FULLTEXT returns no rows for stop words; retry the same filters using literal LIKE.
            like_pattern = f"%{escape_like(keyword)}%"
            where_sql = list(filters) + ["(n.title LIKE %s ESCAPE '!' OR n.content LIKE %s ESCAPE '!')"]
            where_params = list(params) + [like_pattern, like_pattern]
            where_clause = " AND ".join(where_sql)
            count_row = self._db.fetch_one(
                f"SELECT COUNT(*) AS total FROM notes n WHERE {where_clause}",
                tuple(where_params),
            )
            total = int(count_row["total"]) if count_row else 0
            use_fulltext = False

        order_clause = self._search_order(query, bool(keyword))
        if use_fulltext:
            select_relevance = "MATCH(n.title, n.content) AGAINST (%s IN BOOLEAN MODE) AS relevance"
            select_params: list = [boolean_query]
        elif keyword:
            like_pattern = f"%{escape_like(keyword)}%"
            select_relevance = "CASE WHEN n.title LIKE %s ESCAPE '!' THEN 2 ELSE 1 END AS relevance"
            select_params = [like_pattern]
        else:
            select_relevance = "0 AS relevance"
            select_params = []

        rows = self._db.fetch_all(
            f"SELECT n.id, n.user_id, n.title, n.content, n.notebook_id, n.color, n.is_pinned, "
            f"n.is_archived, n.deleted_at, n.created_at, n.updated_at, {select_relevance} "
            f"FROM notes n WHERE {where_clause} ORDER BY {order_clause} LIMIT %s OFFSET %s",
            tuple(select_params + where_params + [page_size, (page - 1) * page_size]),
        )
        return Page(
            items=[Note.from_row(row) for row in rows],
            total=total,
            page=page,
            page_size=page_size,
        )

    @staticmethod
    def _search_filters(user_id: int, query: NoteQuery) -> tuple[list[str], list]:
        """Build the non-keyword predicates; identifiers and SQL fragments are fixed constants."""
        filters = ["n.user_id = %s"]
        params: list = [user_id]
        if query.trashed:
            filters.append("n.deleted_at IS NOT NULL")
        else:
            filters.append("n.deleted_at IS NULL")
            filters.append("n.is_archived = %s")
            params.append(int(query.archived))
        if query.only_pinned:
            filters.append("n.is_pinned = 1")
        if query.notebook_id is not None:
            filters.append(
                "EXISTS (SELECT 1 FROM notebooks b WHERE b.id = n.notebook_id "
                "AND b.user_id = n.user_id AND b.id = %s)"
            )
            params.append(query.notebook_id)
        elif query.uncategorized_only:
            filters.append("n.notebook_id IS NULL")
        if query.tag_ids:
            tag_ids = tuple(dict.fromkeys(int(tag_id) for tag_id in query.tag_ids))
            placeholders = ", ".join("%s" for _ in tag_ids)
            if query.tag_match_all:
                filters.append(
                    "(SELECT COUNT(DISTINCT nt.tag_id) FROM note_tags nt "
                    "JOIN tags t ON t.id = nt.tag_id AND t.user_id = n.user_id "
                    f"WHERE nt.note_id = n.id AND nt.tag_id IN ({placeholders})) = %s"
                )
                params.extend((*tag_ids, len(tag_ids)))
            else:
                filters.append(
                    "EXISTS (SELECT 1 FROM note_tags nt JOIN tags t ON t.id = nt.tag_id "
                    f"AND t.user_id = n.user_id WHERE nt.note_id = n.id AND nt.tag_id IN ({placeholders}))"
                )
                params.extend(tag_ids)
        if query.created_from is not None:
            filters.append("n.created_at >= %s")
            params.append(query.created_from)
        if query.created_to is not None:
            filters.append("n.created_at <= %s")
            params.append(query.created_to)
        return filters, params

    @staticmethod
    def _search_order(query: NoteQuery, has_keyword: bool) -> str:
        sort_field = SortField(query.sort_by)
        columns = {
            SortField.UPDATED_AT: "n.updated_at",
            SortField.CREATED_AT: "n.created_at",
            SortField.TITLE: "n.title",
        }
        direction = "ASC" if query.ascending else "DESC"
        relevance = "relevance DESC, " if has_keyword else ""
        return f"n.is_pinned DESC, {relevance}{columns[sort_field]} {direction}, n.id DESC"

    # ---- thẻ của ghi chú ----
    def replace_tags(self, user_id: int, note_id: int, tag_ids: Sequence[int]) -> None:
        """Đặt lại toàn bộ thẻ của ghi chú trong MỘT transaction; chỉ chấp nhận tag thuộc user_id."""
        raise NotImplementedError("NOTE-01")

    # ---- lịch sử phiên bản (NOTE-05) ----
    def add_version(self, note_id: int, title: str, content: str) -> NoteVersion:
        raise NotImplementedError("NOTE-05")

    def list_versions(self, user_id: int, note_id: int, limit: int = 50) -> list[NoteVersion]:
        raise NotImplementedError("NOTE-05")

    def get_version(self, user_id: int, note_id: int, version_no: int) -> NoteVersion | None:
        raise NotImplementedError("NOTE-05")
