from notes_app.models import Note, NoteQuery, Page, User


def test_note_from_row_converts_flags_and_ignores_unknown_columns():
    note = Note.from_row({"id": 1, "user_id": 2, "title": "A", "content": "", "is_pinned": 1, "foo": "x"})
    assert note.is_pinned is True and note.is_archived is False
    assert not note.is_trashed


def test_note_display_title_fallback():
    assert Note(id=1, user_id=1, title="  ").display_title == "(Không có tiêu đề)"


def test_user_shown_name_prefers_display_name():
    user = User(id=1, username="an", email="a@x.vn", password_hash="h", display_name="Nguyễn An")
    assert user.shown_name == "Nguyễn An"


def test_page_total_pages_and_has_next():
    page = Page(items=[], total=101, page=1, page_size=50)
    assert page.total_pages == 3 and page.has_next
    assert not Page(total=0).has_next


def test_note_query_defaults_hide_archived_and_trashed():
    query = NoteQuery()
    assert not query.archived and not query.trashed and query.page == 1
