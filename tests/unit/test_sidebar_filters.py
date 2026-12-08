"""ORG-03: fixed and multi-tag sidebar selections clear conflicting fields."""

import pytest

from notes_app.ui.sidebar_state import filter_changes_for_selection


@pytest.mark.parametrize(
    ("iid", "expected"),
    [
        ("fixed:all", {}),
        ("fixed:pinned", {"only_pinned": True}),
        ("fixed:inbox", {"uncategorized_only": True}),
        ("fixed:archived", {"archived": True}),
        ("fixed:trashed", {"trashed": True}),
        ("notebook:17", {"notebook_id": 17}),
    ],
)
def test_single_selection_sets_only_its_own_filter(iid, expected):
    changes = filter_changes_for_selection((iid,))
    for field, value in expected.items():
        assert changes[field] == value
    for field, value in changes.items():
        if field not in expected:
            assert value in (None, False, ())


def test_multi_tag_selection_supports_any_or_all_and_clears_other_organization_fields():
    changes = filter_changes_for_selection(("tag:3", "tag:8"), tag_match_all=True)

    assert changes["tag_ids"] == (3, 8)
    assert changes["tag_match_all"] is True
    assert changes["notebook_id"] is None
    assert not changes["uncategorized_only"]
    assert not changes["only_pinned"]
    assert not changes["archived"]
    assert not changes["trashed"]


def test_no_selection_resets_sidebar_fields():
    changes = filter_changes_for_selection(())

    assert all(value in (None, False, ()) for value in changes.values())
