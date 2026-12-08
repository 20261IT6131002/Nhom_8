"""ORG-02: tag name normalization, race handling, and service delegation."""

from unittest.mock import create_autospec

import pytest

from notes_app.exceptions import AuthenticationError, DuplicateError, ValidationError
from notes_app.models import Tag, User
from notes_app.repositories import TagRepository
from notes_app.services import SessionManager, TagService


@pytest.fixture
def session():
    current = SessionManager()
    current.start(User(id=8, username="bob", email="b@example.com", password_hash="hash"))
    return current


@pytest.fixture
def tags():
    return create_autospec(TagRepository, instance=True)


@pytest.fixture
def service(tags, session):
    return TagService(tags, session)


def test_get_or_create_normalizes_hash_and_spacing(service, tags):
    expected = Tag(id=4, user_id=8, name="Python nâng cao")
    tags.get_by_name.return_value = None
    tags.insert.return_value = expected

    assert service.get_or_create("  # Python   nâng cao  ") == expected
    tags.get_by_name.assert_called_once_with(8, "Python nâng cao")
    tags.insert.assert_called_once_with(8, "Python nâng cao")


def test_get_or_create_returns_existing_case_from_database(service, tags):
    expected = Tag(id=4, user_id=8, name="Python")
    tags.get_by_name.return_value = expected

    assert service.get_or_create("#python") == expected
    tags.insert.assert_not_called()


def test_get_or_create_recovers_when_another_request_wins_the_insert_race(service, tags):
    expected = Tag(id=4, user_id=8, name="Python")
    tags.get_by_name.side_effect = [None, expected]
    tags.insert.side_effect = DuplicateError("duplicate")

    assert service.get_or_create("Python") == expected
    assert tags.get_by_name.call_count == 2


def test_create_tag_normalizes_name_and_color(service, tags):
    expected = Tag(id=8, user_id=8, name="Python", color="#AABBCC")
    tags.insert.return_value = expected

    assert service.create_tag(" #Python ", "#aabbcc") == expected

    tags.insert.assert_called_once_with(8, "Python", "#AABBCC")


def test_get_or_create_reraises_duplicate_if_race_winner_is_not_visible(service, tags):
    tags.get_by_name.side_effect = [None, None]
    tags.insert.side_effect = DuplicateError("duplicate")

    with pytest.raises(DuplicateError):
        service.get_or_create("Python")


@pytest.mark.parametrize("name", ["", "   ", "#", "x" * 51])
def test_tag_name_must_be_between_one_and_fifty_characters(service, tags, name):
    with pytest.raises(ValidationError):
        service.get_or_create(name)
    tags.get_by_name.assert_not_called()


def test_rename_validates_color_and_explains_duplicate_as_merge(service, tags):
    tags.rename.side_effect = DuplicateError("duplicate")

    with pytest.raises(DuplicateError, match="gộp hai thẻ"):
        service.rename_tag(4, "  Python  ", "#aabbcc")
    tags.rename.assert_called_once_with(8, 4, "Python", "#AABBCC")

    with pytest.raises(ValidationError):
        service.rename_tag(4, "Python", "blue")


def test_list_delete_and_merge_use_current_user(service, tags):
    tags.list_all.return_value = []
    assert service.list_tags() == []
    service.delete_tag(3)
    service.merge_tags(3, 4)
    tags.list_all.assert_called_once_with(8)
    tags.delete.assert_called_once_with(8, 3)
    tags.merge.assert_called_once_with(8, 3, 4)


def test_merge_rejects_self_merge(service, tags):
    with pytest.raises(ValidationError, match="chính nó"):
        service.merge_tags(4, 4)
    tags.merge.assert_not_called()


def test_tag_operations_require_login(tags):
    service = TagService(tags, SessionManager())

    for operation in (
        service.list_tags,
        lambda: service.get_or_create("Python"),
        lambda: service.rename_tag(1, "Python"),
        lambda: service.delete_tag(1),
        lambda: service.merge_tags(1, 2),
    ):
        with pytest.raises(AuthenticationError):
            operation()

    tags.list_all.assert_not_called()
    tags.get_by_name.assert_not_called()
    tags.insert.assert_not_called()
    tags.rename.assert_not_called()
    tags.delete.assert_not_called()
    tags.merge.assert_not_called()
