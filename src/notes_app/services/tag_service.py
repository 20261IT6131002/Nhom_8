"""Chủ sở hữu: TV-04 — nhiệm vụ ORG-02."""

from __future__ import annotations

from ..exceptions import DuplicateError, ValidationError
from ..models import Tag
from ..repositories import TagRepository
from ..utils.validators import validate_hex_color
from .session import SessionManager


class TagService:
    def __init__(self, tags: TagRepository, session: SessionManager) -> None:
        self._tags = tags
        self._session = session

    def list_tags(self) -> list[Tag]:
        """Liệt kê thẻ của tài khoản hiện tại."""
        return self._tags.list_all(self._session.require_user().id)

    def get_or_create(self, name: str) -> Tag:
        """Chuẩn hoá tên (strip, bỏ '#' đầu, 1–50 ký tự) rồi tìm hoặc tạo."""
        user_id = self._session.require_user().id
        normalized = self._normalize_name(name)
        tag = self._tags.get_by_name(user_id, normalized)
        if tag is not None:
            return tag
        try:
            return self._tags.insert(user_id, normalized)
        except DuplicateError:
            # Another request may have inserted the same normalized tag after our first SELECT.
            tag = self._tags.get_by_name(user_id, normalized)
            if tag is not None:
                return tag
            raise

    def create_tag(self, name: str, color: str | None = None) -> Tag:
        """Create a new tag without silently returning an existing tag."""
        return self._tags.insert(
            self._session.require_user().id,
            self._normalize_name(name),
            validate_hex_color(color),
        )

    def rename_tag(self, tag_id: int, name: str, color: str | None = None) -> Tag:
        user_id = self._session.require_user().id
        normalized = self._normalize_name(name)
        try:
            return self._tags.rename(user_id, tag_id, normalized, validate_hex_color(color))
        except DuplicateError as exc:
            raise DuplicateError("Tên thẻ đã được dùng; hãy gộp hai thẻ thay vì đổi tên trùng.") from exc

    def delete_tag(self, tag_id: int) -> None:
        self._tags.delete(self._session.require_user().id, tag_id)

    def merge_tags(self, source_tag_id: int, target_tag_id: int) -> None:
        if source_tag_id == target_tag_id:
            raise ValidationError("Không thể gộp thẻ vào chính nó.", field="target_tag_id")
        self._tags.merge(self._session.require_user().id, source_tag_id, target_tag_id)

    @staticmethod
    def _normalize_name(name: str) -> str:
        """Bỏ dấu # đầu, gộp khoảng trắng và giới hạn tên thẻ còn 1–50 ký tự."""
        normalized = " ".join(name.strip().removeprefix("#").split())
        if not 1 <= len(normalized) <= 50:
            raise ValidationError("Tên thẻ cần từ 1 đến 50 ký tự.", field="name")
        return normalized
