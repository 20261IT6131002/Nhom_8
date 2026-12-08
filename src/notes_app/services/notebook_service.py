"""Chủ sở hữu: TV-04 — nhiệm vụ ORG-01."""

from __future__ import annotations

import re

from ..exceptions import ValidationError
from ..models import Notebook
from ..repositories import NotebookRepository
from .session import SessionManager


class NotebookService:
    def __init__(self, notebooks: NotebookRepository, session: SessionManager) -> None:
        self._notebooks = notebooks
        self._session = session

    def list_notebooks(self) -> list[Notebook]:
        """Liệt kê sổ tay của tài khoản hiện tại."""
        user = self._session.require_user()
        return self._notebooks.list_all(user.id)

    def create_notebook(self, name: str, color: str | None = None) -> Notebook:
        """Chuẩn hoá tên (strip, 1–100 ký tự). Raises ValidationError, DuplicateError."""
        user = self._session.require_user()
        return self._notebooks.insert(user.id, self._normalize_name(name), self.validate_hex_color(color))

    def rename_notebook(self, notebook_id: int, name: str, color: str | None = None) -> Notebook:
        """Đổi tên/màu của sổ tay thuộc user hiện tại."""
        user = self._session.require_user()
        return self._notebooks.update(
            user.id,
            notebook_id,
            self._normalize_name(name),
            self.validate_hex_color(color),
        )

    def delete_notebook(self, notebook_id: int) -> None:
        """Xoá sổ tay; FK ON DELETE SET NULL chuyển ghi chú về Inbox."""
        user = self._session.require_user()
        self._notebooks.delete(user.id, notebook_id)

    @staticmethod
    def _normalize_name(name: str) -> str:
        """Gộp khoảng trắng và kiểm tra tên sổ tay dài 1–100 ký tự."""
        normalized = " ".join(name.split())
        if not 1 <= len(normalized) <= 100:
            raise ValidationError("Tên sổ tay cần từ 1 đến 100 ký tự.", field="name")
        return normalized

    @staticmethod
    def validate_hex_color(color: str | None) -> str | None:
        """Validate màu `#RRGGBB`, giữ None để dùng màu mặc định."""
        if color is None:
            return None
        if not isinstance(color, str) or re.fullmatch(r"#[0-9a-fA-F]{6}", color) is None:
            raise ValidationError("Màu sổ tay cần có dạng #RRGGBB.", field="color")
        return color.upper()
