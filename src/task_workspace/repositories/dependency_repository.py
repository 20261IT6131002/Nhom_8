"""Bảng `task_dependencies` — chủ sở hữu: TV-05 (ENG-03)."""

from __future__ import annotations

from ..models import TaskDependency
from .base import BaseRepository


class DependencyRepository(BaseRepository):
    def list_by_database(self, database_id: str) -> list[TaskDependency]:
        """Toàn bộ cạnh của đồ thị trong một Database (đủ cho DFS/BFS và vẽ mũi tên Timeline)."""
        rows = self._db.fetch_all(
            """
            SELECT id, database_id, blocking_page_id, blocked_page_id, dependency_type, lag_days
            FROM task_dependencies
            WHERE database_id = %s
            """,
            (database_id,),
        )
        return [TaskDependency.from_row(r) for r in rows]

    def insert(self, dependency: TaskDependency) -> TaskDependency:
        self._db.execute(
            """
            INSERT INTO task_dependencies
                (id, database_id, blocking_page_id, blocked_page_id, dependency_type, lag_days)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                dependency.id,
                dependency.database_id,
                dependency.blocking_page_id,
                dependency.blocked_page_id,
                dependency.dependency_type,
                dependency.lag_days,
            ),
        )
        return dependency

    def delete(self, blocking_page_id: str, blocked_page_id: str) -> None:
        self._db.execute(
            "DELETE FROM task_dependencies WHERE blocking_page_id = %s AND blocked_page_id = %s",
            (blocking_page_id, blocked_page_id),
        )
