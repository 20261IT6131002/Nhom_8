"""ORG-02: SQL contract, merge transaction, and user isolation for TagRepository."""

from unittest.mock import MagicMock

import pytest

from notes_app.db import Database
from notes_app.exceptions import NotFoundError, ValidationError
from notes_app.repositories import TagRepository


@pytest.fixture
def db():
    return MagicMock(spec=Database)


@pytest.fixture
def repo(db):
    return TagRepository(db)


def test_insert_is_parameterized_and_scoped(db, repo):
    db.execute.return_value = 5
    db.fetch_one.return_value = {"id": 5, "user_id": 9, "name": "Python", "color": "#ABCDEF"}

    tag = repo.insert(9, "Python", "#ABCDEF")

    sql, params = db.execute.call_args.args
    assert "INSERT INTO tags" in sql and "%s" in sql and "Python" not in sql
    assert params == (9, "Python", "#ABCDEF")
    assert tag.id == 5 and tag.user_id == 9
    assert db.fetch_one.call_args.args[1] == (9, 5)


def test_get_by_name_and_get_by_id_are_user_scoped(db, repo):
    db.fetch_one.return_value = None

    assert repo.get_by_name(2, "python") is None
    assert db.fetch_one.call_args.args[1] == (2, "python")
    assert "user_id = %s AND name = %s" in db.fetch_one.call_args.args[0]

    assert repo.get_by_id(3, 5) is None
    assert db.fetch_one.call_args.args[1] == (3, 5)


def test_list_counts_distinct_active_notes_and_can_omit_counts(db, repo):
    db.fetch_all.return_value = []

    repo.list_all(9)
    sql, params = db.fetch_all.call_args.args
    assert "COUNT(DISTINCT n.id) AS note_count" in sql
    assert "n.deleted_at IS NULL AND n.is_archived = 0" in sql
    assert "WHERE t.user_id = %s" in sql and params == (9,)

    repo.list_all(9, with_counts=False)
    sql = db.fetch_all.call_args.args[0]
    assert "NULL AS note_count" in sql
    assert "COUNT(DISTINCT n.id)" not in sql


def test_rename_returns_fresh_tag_and_delete_checks_ownership(db, repo):
    db.fetch_one.return_value = {"id": 5, "user_id": 9, "name": "Renamed"}
    assert repo.rename(9, 5, "Renamed", None).name == "Renamed"
    assert db.execute.call_args.args[1] == ("Renamed", None, 9, 5)

    db.execute.return_value = 0
    with pytest.raises(NotFoundError):
        repo.delete(8, 5)
    assert db.execute.call_args.args[1] == (8, 5)


def test_merge_moves_links_deduplicates_and_deletes_source_in_one_transaction(db, repo):
    cursor = MagicMock()
    db.transaction.return_value.__enter__.return_value = cursor
    cursor.fetchall.return_value = [{"id": 10}, {"id": 11}]

    repo.merge(7, 10, 11)

    assert cursor.execute.call_count == 3
    assert "FOR UPDATE" in cursor.execute.call_args_list[0].args[0]
    merge_sql, merge_params = cursor.execute.call_args_list[1].args
    assert "INSERT INTO note_tags" in merge_sql
    assert "ON DUPLICATE KEY UPDATE" in merge_sql
    assert merge_params == (11, 7, 10)
    assert "DELETE FROM tags WHERE user_id = %s AND id = %s" in cursor.execute.call_args_list[2].args[0]
    assert cursor.execute.call_args_list[2].args[1] == (7, 10)


def test_merge_rejects_same_or_foreign_tag(db, repo):
    with pytest.raises(ValidationError):
        repo.merge(7, 10, 10)
    db.transaction.assert_not_called()

    cursor = MagicMock()
    db.transaction.return_value.__enter__.return_value = cursor
    cursor.fetchall.return_value = [{"id": 10}]
    with pytest.raises(NotFoundError):
        repo.merge(7, 10, 11)
    cursor.execute.assert_called_once()
