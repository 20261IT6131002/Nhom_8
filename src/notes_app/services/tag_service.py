"""Chủ sở hữu: TV-04 — nhiệm vụ ORG-02."""

from __future__ import annotations

from ..models import Tag
from ..repositories import TagRepository
from .session import SessionManager


class TagService:
    def __init__(self, tags: TagRepository, session: SessionManager) -> None:
        self._tags = tags
        self._session = session

    def list_tags(self) -> list[Tag]:
        raise NotImplementedError("ORG-02")

    def get_or_create(self, name: str) -> Tag:
        """Chuẩn hoá tên (strip, bỏ '#' đầu, 1–50 ký tự) rồi tìm hoặc tạo."""
        raise NotImplementedError("ORG-02")

    def rename_tag(self, tag_id: int, name: str, color: str | None = None) -> Tag:
        raise NotImplementedError("ORG-02")

    def delete_tag(self, tag_id: int) -> None:
        raise NotImplementedError("ORG-02")

    def merge_tags(self, source_tag_id: int, target_tag_id: int) -> None:
        raise NotImplementedError("ORG-02")
