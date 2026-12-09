from __future__ import annotations

import pytest

from task_workspace.db import Database
from task_workspace.exceptions import ValidationError
from task_workspace.models import User
from task_workspace.repositories import BlockRepository, DatabaseRepository, PageRepository, PropertyRepository
from task_workspace.services.database_service import BlockService, DatabaseService, PageService
from task_workspace.services.hooks import HookBus
from task_workspace.services.session import SessionManager
from task_workspace.utils.ids import new_id


@pytest.mark.integration
def test_database_page_block_crud_and_atomic_page_creation(test_db_config):
    db = Database(test_db_config)
    user_id, workspace_id = new_id(), new_id()
    databases = DatabaseRepository(db)
    properties = PropertyRepository(db)
    pages = PageRepository(db)
    blocks = BlockRepository(db)
    session = SessionManager()
    session.start(User(id=user_id, full_name="TV04 integration", email=f"{user_id}@example.test"))
    database_service = DatabaseService(databases, properties, session)
    page_service = PageService(pages, HookBus(), session)
    block_service = BlockService(blocks)
    database_id: str | None = None

    try:
        with db.transaction() as cursor:
            cursor.execute(
                "INSERT INTO users (id, full_name, email, role) VALUES (%s, %s, %s, %s)",
                (user_id, "TV04 integration", f"{user_id}@example.test", "member"),
            )
            cursor.execute(
                "INSERT INTO workspaces (id, name, slug, owner_id) VALUES (%s, %s, %s, %s)",
                (workspace_id, "TV04 integration", f"tv04-{workspace_id}", user_id),
            )

        database = database_service.create_database(workspace_id, "TV04 Integration")
        database_id = database.id
        page = page_service.create_page(database_id, "Atomic task")
        assert page.task_code == "TASK-1"

        block = block_service.add_block(page.id, "to_do", {"text": "Verify integration", "checked": False})
        assert block_service.list_blocks(page.id)[0].id == block.id
        assert block_service.update_block(block.id, {"text": "Verified", "checked": True}).content["checked"]

        with pytest.raises(ValidationError):
            pages.insert(
                page.__class__(new_id(), page.workspace_id, page.created_by, database_id=database_id, title="Rollback"),
                {"not-a-property": {"text": "invalid"}},
            )
        assert len(database_service.list_pages(database_id)) == 1

        page_service.delete_page(page.id)
        assert database_service.list_pages(database_id) == []
    finally:
        with db.transaction() as cursor:
            if database_id:
                cursor.execute("DELETE FROM databases WHERE id = %s", (database_id,))
            cursor.execute("DELETE FROM workspaces WHERE id = %s", (workspace_id,))
            cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))
        db.close()
