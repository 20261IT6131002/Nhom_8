import pytest

from notes_app.exceptions import AuthenticationError
from notes_app.models import User
from notes_app.services import SessionManager


def test_require_user_raises_when_logged_out():
    with pytest.raises(AuthenticationError):
        SessionManager().require_user()


def test_start_and_end():
    session = SessionManager()
    user = User(id=1, username="an", email="a@x.vn", password_hash="h")
    session.start(user)
    assert session.is_authenticated and session.require_user() is user
    session.end()
    assert not session.is_authenticated
