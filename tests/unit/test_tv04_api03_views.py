from __future__ import annotations

from task_workspace.exceptions import FilterError
from task_workspace.models import DatabaseDef, DatabaseView, LayoutType, Page, PropertyDefinition, User
from task_workspace.services.session import SessionManager
from task_workspace.services.view_service import ViewService


class Views:
    def __init__(self): self.rows = {}
    def insert(self, view): self.rows[view.id] = view; return view
    def insert_with_date_property(self, view, prop): self.rows[view.id] = view; self.created_property = prop; return view
    def get(self, view_id): return self.rows.get(view_id)
    def update(self, view_id, **changes):
        for key, value in changes.items(): setattr(self.rows[view_id], key, value)
        return self.rows[view_id]
    def delete(self, view_id): self.rows.pop(view_id)
    def reorder(self, ids): self.reordered = ids
    def list_by_database(self, database_id): return [row for row in self.rows.values() if row.database_id == database_id and not row.host_page_id]


class Databases:
    def __init__(self): self.rows = {"db": DatabaseDef("db", "ws", "Tasks", "u")}
    def get(self, database_id, include_deleted=False): return self.rows.get(database_id)


class Properties:
    def __init__(self): self.rows = []
    def list_definitions(self, database_id): return self.rows


class Pages:
    def get(self, page_id): return Page("dash", "ws", "u", page_kind="dashboard") if page_id == "dash" else None


def service():
    session = SessionManager()
    session.start(User("u", "Thao", "thao@example.test"))
    repos = Views()
    return ViewService(repos, Databases(), Properties(), session, Pages()), repos


def test_timeline_without_date_creates_axis_property_and_view_together():
    api, repo = service()
    view = api.create_view("db", "Timeline", LayoutType.TIMELINE)
    assert view.view_config["date_property_id"] == repo.created_property.id
    assert repo.created_property.type == "date"
    assert repo.created_property.config["allow_end_date"] is True


def test_linked_view_points_at_source_database_and_rejects_nonexistent_filter_properties():
    api, repo = service()
    linked = api.create_linked_view("dash", "db", "Tasks on dashboard", LayoutType.TABLE)
    assert linked.database_id == "db" and linked.host_page_id == "dash" and linked.is_linked_view
    assert api.resolve_linked_source(linked.id)[1] is True
    repo.rows["bad"] = DatabaseView("bad", "db", "Bad", "u")
    try:
        api.update_view_config("bad", filter_config={"operator": "AND", "conditions": [{"property_id": "missing", "op": "equals", "value": "x"}]})
    except FilterError:
        pass
    else:
        raise AssertionError("Filter with an unknown property must be rejected")
