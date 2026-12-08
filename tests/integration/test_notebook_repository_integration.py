"""ORG-01 integration checks against a dedicated MySQL test database.

The tests become active after TV-01 completes the Database implementation and
NOTES_TEST_DB_* points at a disposable database with migration 001 applied.
"""

import uuid

import pytest

from notes_app.db import Database
from notes_app.exceptions import DuplicateError
from notes_app.repositories import NotebookRepository, UserRepository

pytestmark = pytest.mark.integration


@pytest.fixture
def records(test_db_config):
    db = Database(test_db_config)
    try:
        db.ping()
    except NotImplementedError:
        pytest.skip("DB-03 chưa triển khai Database.ping; cần cập nhật TV-01 trước khi chạy integration test.")

    suffix = uuid.uuid4().hex[:10]
    user = UserRepository(db).insert(f"org01_{suffix}", f"{suffix}@example.test", "test-only-hash", None)
    repo = NotebookRepository(db)
    try:
        yield db, user, repo
    finally:
        db.execute("DELETE FROM users WHERE id = %s", (user.id,))
        db.close()


def test_duplicate_notebook_names_are_rejected_case_insensitively(records):
    _, user, repo = records
    repo.insert(user.id, "Môn học")

    with pytest.raises(DuplicateError):
        repo.insert(user.id, "môn học")


def test_counts_exclude_archived_and_trashed_notes_and_delete_returns_notes_to_inbox(records):
    db, user, repo = records
    notebook = repo.insert(user.id, "Có ghi chú")
    for title, archived, deleted in (
        ("Đang dùng", 0, None),
        ("Đã lưu trữ", 1, None),
        ("Thùng rác", 0, "2026-01-01 00:00:00"),
    ):
        db.execute(
            "INSERT INTO notes (user_id, notebook_id, title, content, is_archived, deleted_at) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (user.id, notebook.id, title, "Nội dung", archived, deleted),
        )

    assert repo.list_all(user.id)[0].note_count == 1

    repo.delete(user.id, notebook.id)
    rows = db.fetch_all("SELECT notebook_id FROM notes WHERE user_id = %s", (user.id,))
    assert len(rows) == 3
    assert all(row["notebook_id"] is None for row in rows)


def test_users_cannot_read_or_count_each_others_notebooks(records):
    db, user_a, repo = records
    suffix = uuid.uuid4().hex[:10]
    user_b = UserRepository(db).insert(f"org01_b_{suffix}", f"b_{suffix}@example.test", "test-only-hash", None)
    try:
        notebook_b = repo.insert(user_b.id, "Riêng tư")

        assert repo.get_by_id(user_a.id, notebook_b.id) is None
        assert all(item.user_id == user_a.id for item in repo.list_all(user_a.id))
    finally:
        db.execute("DELETE FROM users WHERE id = %s", (user_b.id,))
