"""ORG-04: NoteRepository search SQL contract using a fake Database."""

from unittest.mock import MagicMock

import pytest

from notes_app.db import Database
from notes_app.models import NoteQuery, SortField
from notes_app.repositories import NoteRepository


@pytest.fixture
def db():
    return MagicMock(spec=Database)


@pytest.fixture
def repo(db):
    return NoteRepository(db)


def test_fulltext_search_is_parameterized_combines_filters_and_pins_first(db, repo):
    db.fetch_one.return_value = {"total": 2}
    db.fetch_all.return_value = [{"id": 1, "user_id": 7, "title": "Python", "is_pinned": 1}]
    query = NoteQuery(
        keyword="Python nâng cao",
        notebook_id=4,
        tag_ids=(2, 3),
        tag_match_all=True,
        only_pinned=True,
        created_from=None,
        sort_by=SortField.UPDATED_AT,
    )

    page = repo.search(7, query)

    count_sql, count_params = db.fetch_one.call_args.args
    assert "MATCH(n.title, n.content) AGAINST (%s IN BOOLEAN MODE) > 0" in count_sql
    assert "n.user_id = %s" in count_sql and "n.is_pinned = 1" in count_sql
    assert "EXISTS (SELECT 1 FROM notebooks b" in count_sql  # checks the notebook belongs to the same user
    assert "JOIN tags t ON t.id = nt.tag_id AND t.user_id = n.user_id" in count_sql
    assert count_params[0] == 7 and count_params[-1] == "Python* nâng* cao*"

    rows_sql, rows_params = db.fetch_all.call_args.args
    assert "n.is_pinned DESC, relevance DESC, n.updated_at DESC" in rows_sql
    assert "LIMIT %s OFFSET %s" in rows_sql
    assert rows_params[0] == "Python* nâng* cao*"
    assert rows_params[-2:] == (50, 0)
    assert page.total == 2 and page.items[0].id == 1


def test_short_keyword_uses_escaped_like_and_safe_sort_whitelist(db, repo):
    db.fetch_one.return_value = {"total": 1}
    db.fetch_all.return_value = []

    repo.search(5, NoteQuery(keyword="%_\\", sort_by=SortField.TITLE, ascending=True))

    count_sql, count_params = db.fetch_one.call_args.args
    assert "LIKE %s ESCAPE '!'" in count_sql
    assert count_params[-2:] == (r"%!%!_!\%", r"%!%!_!\%")
    rows_sql = db.fetch_all.call_args.args[0]
    assert "n.is_pinned DESC, relevance DESC, n.title ASC, n.id DESC" in rows_sql


def test_fulltext_zero_results_fall_back_to_like_for_stop_words(db, repo):
    db.fetch_one.side_effect = [{"total": 0}, {"total": 3}]
    db.fetch_all.return_value = []

    result = repo.search(5, NoteQuery(keyword="ghi chu"))

    assert db.fetch_one.call_count == 2
    fallback_sql, fallback_params = db.fetch_one.call_args.args
    assert "MATCH(" not in fallback_sql and "LIKE %s ESCAPE '!'" in fallback_sql
    assert fallback_params[-2:] == ("%ghi chu%", "%ghi chu%")
    assert result.total == 3


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        (NoteQuery(archived=True), "n.is_archived = %s"),
        (NoteQuery(trashed=True), "n.deleted_at IS NOT NULL"),
        (NoteQuery(uncategorized_only=True), "n.notebook_id IS NULL"),
        (NoteQuery(tag_ids=(2, 3)), "EXISTS (SELECT 1 FROM note_tags"),
    ],
)
def test_non_keyword_filters_are_combined(query, expected, repo, db):
    db.fetch_one.return_value = {"total": 0}
    db.fetch_all.return_value = []

    repo.search(5, query)

    assert expected in db.fetch_one.call_args.args[0]
