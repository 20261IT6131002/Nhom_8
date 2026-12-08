"""ORG-01: notebook validation, session scoping, and service delegation."""

from unittest.mock import create_autospec

import pytest

from notes_app.exceptions import AuthenticationError, ValidationError
from notes_app.models import Notebook, User
from notes_app.repositories import NotebookRepository
from notes_app.services import NotebookService, SessionManager


@pytest.fixture
def session():
    current = SessionManager()
    current.start(User(id=7, username="alice", email="a@example.com", password_hash="hash"))
    return current


@pytest.fixture
def notebooks():
    return create_autospec(NotebookRepository, instance=True)


@pytest.fixture
def service(notebooks, session):
    return NotebookService(notebooks, session)


def test_create_normalizes_whitespace_and_color(service, notebooks):
    expected = Notebook(id=4, user_id=7, name="Môn học", color="#AABBCC")
    notebooks.insert.return_value = expected

    assert service.create_notebook("  Môn   học  ", "#aabbcc") == expected
    notebooks.insert.assert_called_once_with(7, "Môn học", "#AABBCC")


@pytest.mark.parametrize("name", ["", " \n \t", "x" * 101])
def test_create_rejects_empty_or_too_long_name(service, notebooks, name):
    with pytest.raises(ValidationError, match="Tên sổ tay"):
        service.create_notebook(name)
    notebooks.insert.assert_not_called()


@pytest.mark.parametrize("color", ["red", "#fff", "#1234567", "123456", 12])
def test_create_rejects_invalid_color(service, notebooks, color):
    with pytest.raises(ValidationError, match="#RRGGBB"):
        service.create_notebook("Môn học", color)
    notebooks.insert.assert_not_called()


def test_none_color_is_allowed_and_name_keeps_internal_single_spaces(service, notebooks):
    notebooks.insert.return_value = Notebook(id=4, user_id=7, name="Môn học")

    service.create_notebook(" Môn    học ")

    notebooks.insert.assert_called_once_with(7, "Môn học", None)


def test_list_uses_current_user(service, notebooks):
    notebooks.list_all.return_value = []

    assert service.list_notebooks() == []

    notebooks.list_all.assert_called_once_with(7)


def test_rename_validates_then_delegates(service, notebooks):
    notebooks.update.return_value = Notebook(id=9, user_id=7, name="Mới", color=None)

    service.rename_notebook(9, "  Mới  ")

    notebooks.update.assert_called_once_with(7, 9, "Mới", None)


def test_delete_uses_current_user(service, notebooks):
    service.delete_notebook(9)

    notebooks.delete.assert_called_once_with(7, 9)


def test_all_operations_require_an_authenticated_user(notebooks):
    service = NotebookService(notebooks, SessionManager())

    for operation in (
        service.list_notebooks,
        lambda: service.create_notebook("A"),
        lambda: service.rename_notebook(1, "A"),
        lambda: service.delete_notebook(1),
    ):
        with pytest.raises(AuthenticationError):
            operation()

    notebooks.list_all.assert_not_called()
    notebooks.insert.assert_not_called()
    notebooks.update.assert_not_called()
    notebooks.delete.assert_not_called()
