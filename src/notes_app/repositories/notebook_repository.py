"""Chủ sở hữu: TV-04 — nhiệm vụ ORG-01."""

from __future__ import annotations

from ..exceptions import NotFoundError
from ..models import Notebook
from .base import BaseRepository


class NotebookRepository(BaseRepository):
    def insert(self, user_id: int, name: str, color: str | None = None) -> Notebook:
        """Tạo sổ tay cho user; unique key của DB ánh xạ tên trùng thành DuplicateError."""
        notebook_id = self._db.execute(
            "INSERT INTO notebooks (user_id, name, color) VALUES (%s, %s, %s)",
            (user_id, name, color),
        )
        notebook = self.get_by_id(user_id, notebook_id)
        if notebook is None:  # pragma: no cover - protects against a broken DB adapter
            raise NotFoundError("Không thể đọc lại sổ tay vừa tạo.")
        return notebook

    def get_by_id(self, user_id: int, notebook_id: int) -> Notebook | None:
        """Lấy sổ tay chỉ khi nó thuộc về user đang yêu cầu."""
        row = self._db.fetch_one(
            "SELECT id, user_id, name, color, sort_order, created_at, updated_at "
            "FROM notebooks WHERE user_id = %s AND id = %s",
            (user_id, notebook_id),
        )
        return Notebook.from_row(row) if row else None

    def list_all(self, user_id: int, with_counts: bool = True) -> list[Notebook]:
        """Sắp theo `sort_order`, `name`; `note_count` chỉ đếm ghi chú chưa xoá/chưa lưu trữ."""
        count_column = (
            "COUNT(n.id) AS note_count"
            if with_counts
            else "NULL AS note_count"
        )
        rows = self._db.fetch_all(
            f"SELECT nb.id, nb.user_id, nb.name, nb.color, nb.sort_order, "
            f"nb.created_at, nb.updated_at, {count_column} "
            "FROM notebooks nb "
            "LEFT JOIN notes n ON n.notebook_id = nb.id AND n.user_id = nb.user_id "
            "AND n.deleted_at IS NULL AND n.is_archived = 0 "
            "WHERE nb.user_id = %s "
            "GROUP BY nb.id, nb.user_id, nb.name, nb.color, nb.sort_order, nb.created_at, nb.updated_at "
            "ORDER BY nb.sort_order, nb.name",
            (user_id,),
        )
        return [Notebook.from_row(row) for row in rows]

    def update(self, user_id: int, notebook_id: int, name: str, color: str | None) -> Notebook:
        """Đổi tên/màu trong phạm vi user và trả về bản ghi mới."""
        self._db.execute(
            "UPDATE notebooks SET name = %s, color = %s WHERE user_id = %s AND id = %s",
            (name, color, user_id, notebook_id),
        )
        notebook = self.get_by_id(user_id, notebook_id)
        if notebook is None:
            raise NotFoundError("Không tìm thấy sổ tay.")
        return notebook

    def delete(self, user_id: int, notebook_id: int) -> None:
        """Ghi chú bên trong chuyển về Inbox (FK ON DELETE SET NULL), không bị xoá."""
        affected = self._db.execute(
            "DELETE FROM notebooks WHERE user_id = %s AND id = %s",
            (user_id, notebook_id),
        )
        if not affected:
            raise NotFoundError("Không tìm thấy sổ tay.")
