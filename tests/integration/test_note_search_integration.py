"""ORG-04 full-text and LIKE fallback checks on a disposable MySQL database."""

import uuid

import pytest

from notes_app.db import Database
from notes_app.models import NoteQuery
from notes_app.repositories import NoteRepository, UserRepository

pytestmark = pytest.mark.integration


@pytest.fixture
def records(test_db_config):
    db = Database(test_db_config)
    try:
        db.ping()
    except NotImplementedError:
        pytest.skip("DB-03 chưa triển khai Database.ping; cần cập nhật TV-01 trước khi chạy integration test.")
    suffix = uuid.uuid4().hex[:10]
    user = UserRepository(db).insert(f"org04_{suffix}", f"{suffix}@example.test", "test-only-hash", None)
    try:
        yield db, user, NoteRepository(db)
    finally:
        db.execute("DELETE FROM users WHERE id = %s", (user.id,))
        db.close()


def test_unaccented_and_short_keywords_find_seeded_vietnamese_notes(records):
    db, user, repo = records
    db.execute(
        "INSERT INTO notes (user_id, title, content, is_pinned) VALUES (%s, %s, %s, %s)",
        (user.id, "Ghi chú học Python", "Lập trình nâng cao", 1),
    )
    db.execute(
        "INSERT INTO notes (user_id, title, content) VALUES (%s, %s, %s)",
        (user.id, "Việc khác", "Chuẩn bị bài tập"),
    )

    assert [note.title for note in repo.search(user.id, NoteQuery(keyword="ghi chu")).items] == ["Ghi chú học Python"]
    assert [note.title for note in repo.search(user.id, NoteQuery(keyword="bài")).items] == ["Việc khác"]


def test_fulltext_falls_back_for_literal_wildcards_and_backslash(records):
    db, user, repo = records
    db.execute(
        "INSERT INTO notes (user_id, title, content) VALUES (%s, %s, %s)",
        (user.id, "Ký tự đặc biệt", "Nội dung chứa %_\\ và +-*"),
    )

    result = repo.search(user.id, NoteQuery(keyword="%_\\"))

    assert [note.title for note in result.items] == ["Ký tự đặc biệt"]
