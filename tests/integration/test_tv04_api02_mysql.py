from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest

from task_workspace.db import Database
from task_workspace.models import User
from task_workspace.repositories import DatabaseRepository, PageRepository, PropertyRepository
from task_workspace.services.database_service import DatabaseService, PageService
from task_workspace.services.hooks import HookBus
from task_workspace.services.session import SessionManager
from task_workspace.utils.ids import new_id


@pytest.mark.integration
def test_concurrent_task_creation_generates_unique_task_codes(test_db_config):
    db = Database(test_db_config)
    user_id, workspace_id = new_id(), new_id()
    session = SessionManager()
    session.start(User(id=user_id, full_name="TV04 concurrency", email=f"{user_id}@example.test"))
    databases = DatabaseRepository(db)
    properties = PropertyRepository(db)
    pages = PageRepository(db)
    database_service = DatabaseService(databases, properties, session)
    page_service = PageService(pages, HookBus(), session)
    database_id: str | None = None

    try:
        with db.transaction() as cursor:
            cursor.execute(
                "INSERT INTO users (id, full_name, email, role) VALUES (%s, %s, %s, %s)",
                (user_id, "TV04 concurrency", f"{user_id}@example.test", "member"),
            )
            cursor.execute(
                "INSERT INTO workspaces (id, name, slug, owner_id) VALUES (%s, %s, %s, %s)",
                (workspace_id, "TV04 concurrency", f"tv04-{workspace_id}", user_id),
            )
        database = database_service.create_database(workspace_id, "Concurrent Tasks", "CONC")
        database_id = database.id

        with ThreadPoolExecutor(max_workers=10) as executor:
            tasks = list(executor.map(lambda index: page_service.create_page(database_id, f"Task {index}"), range(50)))

        codes = [task.task_code for task in tasks]
        assert len(codes) == 50
        assert len(set(codes)) == 50
    finally:
        with db.transaction() as cursor:
            if database_id:
                cursor.execute("DELETE FROM databases WHERE id = %s", (database_id,))
            cursor.execute("DELETE FROM workspaces WHERE id = %s", (workspace_id,))
            cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))
        db.close()
