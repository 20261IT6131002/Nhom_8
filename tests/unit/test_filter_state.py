import pytest

from notes_app.ui.events import EventBus, Events
from notes_app.ui.filter_state import FilterState


def _state():
    bus, seen = EventBus(), []
    bus.subscribe(Events.FILTER_CHANGED, lambda query: seen.append(query))
    return FilterState(bus), seen


def test_updates_keep_other_fields_and_publish():
    state, seen = _state()
    state.update(notebook_id=3)
    state.update(keyword="họp")  # SearchBar không được xoá bộ lọc sổ tay của Sidebar
    assert state.query.notebook_id == 3 and state.query.keyword == "họp"
    assert len(seen) == 2 and seen[-1] is state.query


def test_changing_filter_resets_page_to_one():
    state, _ = _state()
    state.update(page=4)
    assert state.query.page == 4
    state.update(keyword="x")
    assert state.query.page == 1


def test_unknown_field_raises():
    state, _ = _state()
    with pytest.raises(TypeError):
        state.update(khong_co=1)


def test_reset_restores_defaults():
    state, seen = _state()
    state.update(only_pinned=True)
    state.reset()
    assert not state.query.only_pinned and len(seen) == 2
