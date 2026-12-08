"""Pure mapping from Sidebar selections to shared NoteQuery fields (ORG-03)."""

from __future__ import annotations


def filter_changes_for_selection(selected_iids: tuple[str, ...], tag_match_all: bool = False) -> dict:
    """Return all organization fields required for one fixed/notebook/tag selection."""
    changes = {
        "notebook_id": None,
        "uncategorized_only": False,
        "tag_ids": (),
        "tag_match_all": False,
        "only_pinned": False,
        "archived": False,
        "trashed": False,
    }
    if not selected_iids:
        return changes
    if all(iid.startswith("tag:") for iid in selected_iids):
        changes["tag_ids"] = tuple(int(iid.split(":", 1)[1]) for iid in selected_iids)
        changes["tag_match_all"] = bool(tag_match_all)
        return changes

    iid = selected_iids[0]
    if iid == "fixed:pinned":
        changes["only_pinned"] = True
    elif iid == "fixed:inbox":
        changes["uncategorized_only"] = True
    elif iid == "fixed:archived":
        changes["archived"] = True
    elif iid == "fixed:trashed":
        changes["trashed"] = True
    elif iid.startswith("notebook:"):
        changes["notebook_id"] = int(iid.split(":", 1)[1])
    return changes
