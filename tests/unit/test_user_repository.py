"""AUTH-01: kiểm tra SQL/tham số của UserRepository bằng `Database` giả (không cần MySQL)."""

from contextlib import contextmanager
from datetime import datetime
from unittest.mock import MagicMock

import pytest

from notes_app.db import Database
from notes_app.exceptions import DuplicateError, NotFoundError
from notes_app.repositories import UserRepository

ROW = {
    "id": 7,
    "username": "an",
    "email": "an@x.vn",
    "password_hash": "h",
    "display_name": "An",
    "failed_login_attempts": 0,
    "locked_until": None,
    "last_login_at": None,
    "created_at": None,
    "updated_at": None,
}


@pytest.fixture
def db():
    return MagicMock(spec=Database)


@pytest.fixture
def repo(db):
    return UserRepository(db)


def _sql_and_params(call):
    return call.args[0], call.args[1]


def test_insert_returns_full_user_and_uses_parameters(db, repo):
    db.execute.return_value = 7
    db.fetch_one.return_value = ROW
    user = repo.insert("an", "an@x.vn", "h", "An")
    sql, params = _sql_and_params(db.execute.call_args)
    assert "%s" in sql and "an@x.vn" not in sql
    assert params == ("an", "an@x.vn", "h", "An")
    assert user.id == 7 and user.username == "an"


def test_insert_duplicate_username_names_the_field(db, repo):
    db.execute.side_effect = DuplicateError("1062")
    db.fetch_all.return_value = [{"id": 1, "username": "AN", "email": "khac@x.vn"}]
    with pytest.raises(DuplicateError, match="Tên đăng nhập"):
        repo.insert("an", "an@x.vn", "h", None)


def test_insert_duplicate_email_is_case_insensitive(db, repo):
    db.execute.side_effect = DuplicateError("1062")
    db.fetch_all.return_value = [{"id": 1, "username": "khac", "email": "AN@x.vn"}]
    with pytest.raises(DuplicateError, match="Email"):
        repo.insert("an", "an@X.vn", "h", None)


def test_insert_duplicate_unknown_field_falls_back_to_generic_message(db, repo):
    db.execute.side_effect = DuplicateError("1062")
    db.fetch_all.return_value = []
    with pytest.raises(DuplicateError, match="hoặc email"):
        repo.insert("an", "an@x.vn", "h", None)


def test_get_by_id_found_and_missing(db, repo):
    db.fetch_one.return_value = ROW
    assert repo.get_by_id(7).email == "an@x.vn"
    assert db.fetch_one.call_args.args[1] == (7,)
    db.fetch_one.return_value = None
    assert repo.get_by_id(8) is None


def test_get_by_username_or_email_passes_identifier_twice(db, repo):
    db.fetch_one.return_value = ROW
    assert repo.get_by_username_or_email("an@x.vn").id == 7
    sql, params = _sql_and_params(db.fetch_one.call_args)
    assert "username = %s OR email = %s" in sql and params == ("an@x.vn", "an@x.vn")
    db.fetch_one.return_value = None
    assert repo.get_by_username_or_email("khong-co") is None


def test_no_select_star(db, repo):
    db.fetch_one.return_value = None
    repo.get_by_id(1)
    repo.get_by_username_or_email("a")
    for call in db.fetch_one.call_args_list:
        assert "*" not in call.args[0]


def test_update_profile_returns_fresh_user(db, repo):
    db.fetch_one.return_value = {**ROW, "display_name": "Mới", "email": "moi@x.vn"}
    user = repo.update_profile(7, "Mới", "moi@x.vn")
    assert db.execute.call_args.args[1] == ("Mới", "moi@x.vn", 7)
    assert user.display_name == "Mới"


def test_update_profile_duplicate_email(db, repo):
    db.execute.side_effect = DuplicateError("1062")
    db.fetch_all.return_value = [{"id": 2, "username": "b", "email": "moi@x.vn"}]
    with pytest.raises(DuplicateError, match="Email"):
        repo.update_profile(7, None, "moi@x.vn")
    # loại chính mình khỏi phép kiểm tra trùng
    assert db.fetch_all.call_args.args[1][-1] == 7


def test_update_profile_missing_user(db, repo):
    db.fetch_one.return_value = None
    with pytest.raises(NotFoundError):
        repo.update_profile(99, None, "a@x.vn")


def test_update_password_hash(db, repo):
    repo.update_password_hash(7, "newhash")
    assert db.execute.call_args.args[1] == ("newhash", 7)


def _install_cursor(db, fetchone_value):
    cursor = MagicMock()
    cursor.fetchone.return_value = fetchone_value

    @contextmanager
    def transaction():
        yield cursor

    db.transaction.side_effect = transaction
    return cursor


def test_record_failed_login_increments_atomically_and_returns_new_count(db, repo):
    cursor = _install_cursor(db, {"failed_login_attempts": 3})
    until = datetime(2026, 1, 1, 12, 0)
    assert repo.record_failed_login(7, until) == 3
    update_sql, update_params = cursor.execute.call_args_list[0].args
    assert "failed_login_attempts + 1" in update_sql
    assert update_params == (until, 7)
    assert len(cursor.execute.call_args_list) == 2  # UPDATE + SELECT cùng một transaction


def test_record_failed_login_missing_user(db, repo):
    _install_cursor(db, None)
    with pytest.raises(NotFoundError):
        repo.record_failed_login(99, None)


def test_record_successful_login_resets_counters(db, repo):
    repo.record_successful_login(7)
    sql, params = _sql_and_params(db.execute.call_args)
    assert "failed_login_attempts = 0" in sql and "locked_until = NULL" in sql and "last_login_at" in sql
    assert params == (7,)


def test_clear_login_failures_keeps_last_login(db, repo):
    repo.clear_login_failures(7)
    sql = db.execute.call_args.args[0]
    assert "failed_login_attempts = 0" in sql and "last_login_at" not in sql
