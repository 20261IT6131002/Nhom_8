"""Chủ sở hữu: TV-03 — nhiệm vụ NOTE-02 (lịch sử phiên bản: NOTE-05)."""

from __future__ import annotations

from collections.abc import Sequence

from ..models import Note, NoteQuery, NoteVersion, Page
from ..repositories import NoteRepository, TagRepository
from .session import SessionManager

TRASH_RETENTION_DAYS = 30


class NoteService:
    def __init__(self, notes: NoteRepository, tags: TagRepository, session: SessionManager) -> None:
        self._notes = notes
        self._tags = tags
        self._session = session

    # ---- CRUD ----
    def create_note(
        self,
        title: str = "",
        content: str = "",
        notebook_id: int | None = None,
        tag_ids: Sequence[int] = (),
        color: str | None = None,
    ) -> Note:
        raise NotImplementedError("NOTE-02")

    def get_note(self, note_id: int) -> Note:
        """Raises NotFoundError."""
        raise NotImplementedError("NOTE-02")

    def update_note(self, note_id: int, **changes) -> Note:
        """Chỉ nhận title, content, notebook_id, color, tag_ids. Tự ghi version khi nội dung đổi (NOTE-05)."""
        raise NotImplementedError("NOTE-02")

    def list_notes(self, query: NoteQuery) -> Page[Note]:
        raise NotImplementedError("NOTE-02")

    # ---- trạng thái ----
    def set_pinned(self, note_id: int, pinned: bool) -> Note:
        raise NotImplementedError("NOTE-02")

    def set_archived(self, note_id: int, archived: bool) -> Note:
        raise NotImplementedError("NOTE-02")

    def move_to_trash(self, note_id: int) -> None:
        raise NotImplementedError("NOTE-02")

    def restore(self, note_id: int) -> Note:
        raise NotImplementedError("NOTE-02")

    def delete_forever(self, note_id: int) -> None:
        raise NotImplementedError("NOTE-02")

    def empty_trash(self) -> int:
        """Xoá vĩnh viễn toàn bộ thùng rác của user hiện tại; trả về số ghi chú đã xoá."""
        raise NotImplementedError("NOTE-02")

    def purge_expired_trash(self) -> int:
        """Xoá ghi chú ở thùng rác quá TRASH_RETENTION_DAYS ngày (gọi lúc đăng nhập)."""
        raise NotImplementedError("NOTE-02")

    # ---- lịch sử ----
    def list_versions(self, note_id: int) -> list[NoteVersion]:
        raise NotImplementedError("NOTE-05")

    def restore_version(self, note_id: int, version_no: int) -> Note:
        raise NotImplementedError("NOTE-05")
