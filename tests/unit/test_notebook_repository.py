"""ORG-01: SQL contract and user isolation for NotebookRepository."""

from unittest.mock import MagicMock

import pytest

from notes_app.db import Database
from notes_app.exceptions import DuplicateError, NotFoundError
from notes_app.repositories import NotebookRepository


@pytest.fixture
def db():
    return MagicMock(spec=Database)


@pytest.fixture
def repo(db):
    return NotebookRepository(db)


def test_insert_is_parameterized_and_reads_created_notebook(db, repo):
    db.execute.return_value = 12
    db.fetch_one.return_value = {
        "id": 12,
        "user_id": 7,
        "name": "Môn học",
        "color": "#AABBCC",
        "sort_order": 0,
    }

    notebook = repo.insert(7, "Môn học", "#AABBCC")

    sql, params = db.execute.call_args.args
    assert "INSERT INTO notebooks" in sql
    assert "%s" in sql and "Môn học" not in sql
    assert params == (7, "Môn học", "#AABBCC")
    assert notebook.id == 12 and notebook.user_id == 7
    assert db.fetch_one.call_args.args[1] == (7, 12)


def test_insert_propagates_duplicate_error(db, repo):
    db.execute.side_effect = DuplicateError("Tên sổ tay đã tồn tại.")

    with pytest.raises(DuplicateError):
        repo.insert(7, "Trùng")


def test_get_by_id_always_scopes_to_user(db, repo):
    db.fetch_one.return_value = None

    assert repo.get_by_id(8, 12) is None
    sql, params = db.fetch_one.call_args.args
    assert "WHERE user_id = %s AND id = %s" in sql
    assert params == (8, 12)


def test_list_all_counts_only_active_notes_and_orders_notebooks(db, repo):
    db.fetch_all.return_value = [{"id": 12, "user_id": 7, "name": "A", "note_count": 3}]

    notebooks = repo.list_all(7)

    sql, params = db.fetch_all.call_args.args
    assert "LEFT JOIN notes" in sql
    assert "n.deleted_at IS NULL AND n.is_archived = 0" in sql
    assert "COUNT(n.id) AS note_count" in sql
    assert "ORDER BY nb.sort_order, nb.name" in sql
    assert params == (7,)
    assert notebooks[0].note_count == 3


def test_list_all_can_omit_counts(db, repo):
    db.fetch_all.return_value = []

    assert repo.list_all(7, with_counts=False) == []

    sql = db.fetch_all.call_args.args[0]
    assert "NULL AS note_count" in sql
    assert "COUNT(n.id)" not in sql


def test_update_scopes_to_user_and_returns_fresh_record(db, repo):
    db.fetch_one.return_value = {"id": 12, "user_id": 7, "name": "Mới", "color": None}

    result = repo.update(7, 12, "Mới", None)

    assert result.name == "Mới"
    sql, params = db.execute.call_args.args
    assert "WHERE user_id = %s AND id = %s" in sql
    assert params == ("Mới", None, 7, 12)


def test_update_missing_or_foreign_notebook_raises_not_found(db, repo):
    db.fetch_one.return_value = None

    with pytest.raises(NotFoundError):
        repo.update(8, 12, "Không thuộc user", None)


def test_delete_scopes_to_user_and_raises_when_missing(db, repo):
    db.execute.return_value = 0

    with pytest.raises(NotFoundError):
        repo.delete(8, 12)

    sql, params = db.execute.call_args.args
    assert sql == "DELETE FROM notebooks WHERE user_id = %s AND id = %s"
    assert params == (8, 12)


def test_delete_succeeds_when_a_notebook_is_deleted(db, repo):
    db.execute.return_value = 1

    assert repo.delete(7, 12) is None
