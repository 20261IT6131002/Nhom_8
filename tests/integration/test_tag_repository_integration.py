"""ORG-02 integration checks against a disposable MySQL test database."""

import uuid

import pytest

from notes_app.db import Database
from notes_app.repositories import TagRepository, UserRepository

pytestmark = pytest.mark.integration


@pytest.fixture
def records(test_db_config):
    db = Database(test_db_config)
    try:
        db.ping()
    except NotImplementedError:
        pytest.skip("DB-03 chưa triển khai Database.ping; cần cập nhật TV-01 trước khi chạy integration test.")

    suffix = uuid.uuid4().hex[:10]
    user = UserRepository(db).insert(f"org02_{suffix}", f"{suffix}@example.test", "test-only-hash", None)
    repo = TagRepository(db)
    try:
        yield db, user, repo
    finally:
        db.execute("DELETE FROM users WHERE id = %s", (user.id,))
        db.close()


def test_tag_names_are_unique_per_user_and_user_scoped(records):
    db, user_a, repo = records
    suffix = uuid.uuid4().hex[:10]
    user_b = UserRepository(db).insert(f"org02_b_{suffix}", f"b_{suffix}@example.test", "test-only-hash", None)
    try:
        tag_a = repo.insert(user_a.id, "Python")
        tag_b = repo.insert(user_b.id, "Python")

        assert tag_a.id != tag_b.id
        assert repo.get_by_id(user_a.id, tag_b.id) is None
        assert [tag.id for tag in repo.list_all(user_a.id)] == [tag_a.id]
    finally:
        db.execute("DELETE FROM users WHERE id = %s", (user_b.id,))


def test_merge_deduplicates_a_note_that_already_has_both_tags(records):
    db, user, repo = records
    source = repo.insert(user.id, "nguồn")
    target = repo.insert(user.id, "đích")
    note_id = db.execute(
        "INSERT INTO notes (user_id, title, content) VALUES (%s, %s, %s)",
        (user.id, "Ghi chú", "Nội dung"),
    )
    db.execute("INSERT INTO note_tags (note_id, tag_id) VALUES (%s, %s), (%s, %s)",
               (note_id, source.id, note_id, target.id))

    repo.merge(user.id, source.id, target.id)

    assert db.fetch_all("SELECT tag_id FROM note_tags WHERE note_id = %s", (note_id,)) == [{"tag_id": target.id}]
    assert repo.get_by_id(user.id, source.id) is None
