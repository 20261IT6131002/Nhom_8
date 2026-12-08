"""Chủ sở hữu: TV-03 — nhiệm vụ NOTE-01 (tìm kiếm FULLTEXT do TV-04 bổ sung ở ORG-04)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from ..models import Note, NoteQuery, NoteVersion, Page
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
        """Lọc + sắp xếp + phân trang theo `NoteQuery` (ghim luôn lên đầu)."""
        raise NotImplementedError("NOTE-01 / ORG-04")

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
