"""Bảng `task_dependencies` — chủ sở hữu: TV-05 (ENG-03)."""

from __future__ import annotations

from ..models import TaskDependency
from .base import BaseRepository


class DependencyRepository(BaseRepository):
    def list_by_database(self, database_id: str) -> list[TaskDependency]:
        """Toàn bộ cạnh của đồ thị trong một Database (đủ cho DFS/BFS và vẽ mũi tên Timeline)."""
        raise NotImplementedError("ENG-03")

    def insert(self, dependency: TaskDependency) -> TaskDependency:
        raise NotImplementedError("ENG-03")

    def delete(self, blocking_page_id: str, blocked_page_id: str) -> None:
        raise NotImplementedError("ENG-03")
