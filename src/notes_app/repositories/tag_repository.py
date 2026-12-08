"""Chủ sở hữu: TV-04 — nhiệm vụ ORG-02."""

from __future__ import annotations

from ..exceptions import NotFoundError, ValidationError
from ..models import Tag
from .base import BaseRepository


class TagRepository(BaseRepository):
    def insert(self, user_id: int, name: str, color: str | None = None) -> Tag:
        """Tạo thẻ; unique key `(user_id, name)` là nguồn sự thật cho tên trùng."""
        tag_id = self._db.execute(
            "INSERT INTO tags (user_id, name, color) VALUES (%s, %s, %s)",
            (user_id, name, color),
        )
        tag = self.get_by_id(user_id, tag_id)
        if tag is None:  # pragma: no cover - protects against a broken DB adapter
            raise NotFoundError("Không thể đọc lại thẻ vừa tạo.")
        return tag

    def get_by_id(self, user_id: int, tag_id: int) -> Tag | None:
        row = self._db.fetch_one(
            "SELECT id, user_id, name, color, created_at FROM tags WHERE user_id = %s AND id = %s",
            (user_id, tag_id),
        )
        return Tag.from_row(row) if row else None

    def get_by_name(self, user_id: int, name: str) -> Tag | None:
        """So sánh theo collation utf8mb4_0900_ai_ci của cột name."""
        row = self._db.fetch_one(
            "SELECT id, user_id, name, color, created_at FROM tags WHERE user_id = %s AND name = %s LIMIT 1",
            (user_id, name),
        )
        return Tag.from_row(row) if row else None

    def list_all(self, user_id: int, with_counts: bool = True) -> list[Tag]:
        count_column = "COUNT(DISTINCT n.id) AS note_count" if with_counts else "NULL AS note_count"
        rows = self._db.fetch_all(
            f"SELECT t.id, t.user_id, t.name, t.color, t.created_at, {count_column} "
            "FROM tags t "
            "LEFT JOIN note_tags nt ON nt.tag_id = t.id "
            "LEFT JOIN notes n ON n.id = nt.note_id AND n.user_id = t.user_id "
            "AND n.deleted_at IS NULL AND n.is_archived = 0 "
            "WHERE t.user_id = %s "
            "GROUP BY t.id, t.user_id, t.name, t.color, t.created_at "
            "ORDER BY t.name",
            (user_id,),
        )
        return [Tag.from_row(row) for row in rows]

    def rename(self, user_id: int, tag_id: int, name: str, color: str | None) -> Tag:
        self._db.execute(
            "UPDATE tags SET name = %s, color = %s WHERE user_id = %s AND id = %s",
            (name, color, user_id, tag_id),
        )
        tag = self.get_by_id(user_id, tag_id)
        if tag is None:
            raise NotFoundError("Không tìm thấy thẻ.")
        return tag

    def delete(self, user_id: int, tag_id: int) -> None:
        affected = self._db.execute("DELETE FROM tags WHERE user_id = %s AND id = %s", (user_id, tag_id))
        if not affected:
            raise NotFoundError("Không tìm thấy thẻ.")

    def merge(self, user_id: int, source_tag_id: int, target_tag_id: int) -> None:
        """Gộp thẻ nguồn vào thẻ đích (trong một transaction) rồi xoá thẻ nguồn."""
        if source_tag_id == target_tag_id:
            raise ValidationError("Không thể gộp thẻ vào chính nó.", field="target_tag_id")
        with self._db.transaction() as cursor:
            cursor.execute(
                "SELECT id FROM tags WHERE user_id = %s AND id IN (%s, %s) FOR UPDATE",
                (user_id, source_tag_id, target_tag_id),
            )
            found = {int(row["id"]) for row in cursor.fetchall()}
            if found != {source_tag_id, target_tag_id}:
                raise NotFoundError("Không tìm thấy một trong hai thẻ.")
            cursor.execute(
                "INSERT INTO note_tags (note_id, tag_id) "
                "SELECT nt.note_id, %s FROM note_tags nt "
                "JOIN notes n ON n.id = nt.note_id AND n.user_id = %s "
                "WHERE nt.tag_id = %s "
                "ON DUPLICATE KEY UPDATE note_id = VALUES(note_id)",
                (target_tag_id, user_id, source_tag_id),
            )
            cursor.execute("DELETE FROM tags WHERE user_id = %s AND id = %s", (user_id, source_tag_id))
