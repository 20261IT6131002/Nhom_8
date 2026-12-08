"""Chủ sở hữu: TV-04 — nhiệm vụ ORG-02."""

from __future__ import annotations

from ..models import Tag
from .base import BaseRepository


class TagRepository(BaseRepository):
    def insert(self, user_id: int, name: str, color: str | None = None) -> Tag:
        raise NotImplementedError("ORG-02")

    def get_by_id(self, user_id: int, tag_id: int) -> Tag | None:
        raise NotImplementedError("ORG-02")

    def get_by_name(self, user_id: int, name: str) -> Tag | None:
        raise NotImplementedError("ORG-02")

    def list_all(self, user_id: int, with_counts: bool = True) -> list[Tag]:
        raise NotImplementedError("ORG-02")

    def rename(self, user_id: int, tag_id: int, name: str, color: str | None) -> Tag:
        raise NotImplementedError("ORG-02")

    def delete(self, user_id: int, tag_id: int) -> None:
        raise NotImplementedError("ORG-02")

    def merge(self, user_id: int, source_tag_id: int, target_tag_id: int) -> None:
        """Gộp thẻ nguồn vào thẻ đích (trong một transaction) rồi xoá thẻ nguồn."""
        raise NotImplementedError("ORG-02")
