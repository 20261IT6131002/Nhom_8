"""AUTH-01 — cần MySQL thật đã áp dụng `sql/migrations/001_init.sql` (xem tests/integration/README.md).

Tự bỏ qua khi thiếu NOTES_TEST_DB_HOST. Chỉ chạy được sau khi TV-01 hoàn thành DB-03.
"""

import uuid

import pytest

from notes_app.db import Database
from notes_app.exceptions import DuplicateError
from notes_app.repositories import UserRepository

pytestmark = pytest.mark.integration


@pytest.fixture
def repo(test_db_config):
    db = Database(test_db_config)
    repo = UserRepository(db)
    created: list[int] = []
    repo._created = created  # noqa: SLF001 - để test dọn dữ liệu
    yield repo
    for user_id in created:
        db.execute("DELETE FROM users WHERE id = %s", (user_id,))
    db.close()


def _unique() -> str:
    return uuid.uuid4().hex[:10]


def test_insert_lookup_and_duplicate_email_case_insensitive(repo):
    tag = _unique()
    user = repo.insert(f"u_{tag}", f"{tag}@example.com", "hash", "Tên")
    repo._created.append(user.id)
    assert repo.get_by_id(user.id).username == f"u_{tag}"
    assert repo.get_by_username_or_email(f"{tag}@EXAMPLE.com").id == user.id
    with pytest.raises(DuplicateError):
        repo.insert(f"khac_{tag}", f"{tag}@EXAMPLE.COM", "hash", None)


def test_failed_login_counter_and_reset(repo):
    tag = _unique()
    user = repo.insert(f"u_{tag}", f"{tag}@example.com", "hash", None)
    repo._created.append(user.id)
    assert repo.record_failed_login(user.id, None) == 1
    assert repo.record_failed_login(user.id, None) == 2
    repo.record_successful_login(user.id)
    fresh = repo.get_by_id(user.id)
    assert fresh.failed_login_attempts == 0 and fresh.last_login_at is not None
