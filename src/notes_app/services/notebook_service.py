"""Chủ sở hữu: TV-04 — nhiệm vụ ORG-01."""

from __future__ import annotations

from ..models import Notebook
from ..repositories import NotebookRepository
from .session import SessionManager


class NotebookService:
    def __init__(self, notebooks: NotebookRepository, session: SessionManager) -> None:
        self._notebooks = notebooks
        self._session = session

    def list_notebooks(self) -> list[Notebook]:
        raise NotImplementedError("ORG-01")

    def create_notebook(self, name: str, color: str | None = None) -> Notebook:
        """Chuẩn hoá tên (strip, 1–100 ký tự). Raises ValidationError, DuplicateError."""
        raise NotImplementedError("ORG-01")

    def rename_notebook(self, notebook_id: int, name: str, color: str | None = None) -> Notebook:
        raise NotImplementedError("ORG-01")

    def delete_notebook(self, notebook_id: int) -> None:
        raise NotImplementedError("ORG-01")
