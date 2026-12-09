from __future__ import annotations

from contextlib import contextmanager
import json

import pytest

from task_workspace.exceptions import SchemaError
from task_workspace.models import PropertyDefinition, PropertyType
from task_workspace.repositories.property_repository import PropertyRepository
from task_workspace.services.schema_service import SchemaService
from task_workspace.utils.property_values import convert_property_value, default_property_value


class PropertyCursor:
    def __init__(self, db: PropertyDatabase) -> None:
        self.db = db
        self.rowcount = 1
        self._rows: list[dict] = []

    def execute(self, sql: str, params=None) -> None:
        self.db.statements.append((sql, params))
        if "SELECT id FROM databases" in sql:
            self._rows = [{"id": params[0]}]
        elif "SELECT slug FROM property_definitions" in sql:
            self._rows = [{"slug": slug} for slug in self.db.used_slugs]
        elif "SELECT id FROM pages" in sql:
            self._rows = [{"id": page_id} for page_id in self.db.pages]
        elif "INSERT INTO property_definitions" in sql:
            self.db.inserted_definition = params
        elif "INSERT INTO property_values" in sql:
            self.db.inserted_values.append(params)

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)


class PropertyDatabase:
    def __init__(self) -> None:
        self.statements = []
        self.used_slugs = ["priority"]
        self.pages = ["page-1", "page-2"]
        self.inserted_definition = None
        self.inserted_values = []
        self.committed = False
        self.rolled_back = False

    @contextmanager
    def transaction(self):
        try:
            yield PropertyCursor(self)
        except Exception:
            self.rolled_back = True
            raise
        else:
            self.committed = True

    def fetch_one(self, sql: str, params=None):
        self.statements.append((sql, params))
        if "FROM property_definitions" in sql:
            return {
                "id": params[0], "database_id": "db", "name": "Priority", "slug": "priority_2",
                "type": "checkbox", "config": {"default": False}, "is_system": 0,
                "is_required": 0, "position": 1,
            }
        return None

    def fetch_all(self, sql: str, params=None):
        self.statements.append((sql, params))
        return []

    def execute(self, sql: str, params=None):
        self.statements.append((sql, params))
        return 1


def test_new_property_uses_unique_slug_and_populates_existing_pages_in_one_transaction():
    db = PropertyDatabase()
    repo = PropertyRepository(db)
    prop = PropertyDefinition(
        id="p-checkbox", database_id="db", name="Priority", slug="priority", type="checkbox", position=1,
        config={},
    )

    created = repo.insert_definition(prop)

    assert created.slug == "priority_2"
    assert db.committed and not db.rolled_back
    assert len(db.inserted_values) == 2
    assert all(json.loads(row[3]) == {"checked": False} for row in db.inserted_values)


def test_default_values_cover_status_and_empty_multi_select():
    status = default_property_value("status", {
        "groups": {
            "todo": [{"id": "t", "label": "To do"}],
            "in_progress": [],
            "complete": [],
        }
    })
    assert status == {"option_id": "t", "label": "To do", "group": "todo"}
    assert default_property_value("multi_select", {}) is None
    assert default_property_value("date", {}) is None


def test_select_to_status_maps_labels_and_retains_unmatched_values():
    target = {
        "groups": {
            "todo": [{"id": "st-doing", "label": "Doing"}],
            "in_progress": [],
            "complete": [],
        }
    }
    mapped = convert_property_value(
        {"option_id": "select-doing", "label": "Doing"}, "select", "status", target
    )
    legacy = convert_property_value(
        {"option_id": "select-legacy", "label": "Legacy label"}, "select", "status", target
    )

    assert mapped == {"option_id": "st-doing", "label": "Doing", "group": "todo"}
    assert legacy == {"option_id": "select-legacy", "label": "Legacy label", "group": None}


class ChangeTypeCursor:
    def __init__(self, db: ChangeTypeDatabase) -> None:
        self.db = db
        self._rows: list[dict] = []
        self.rowcount = 1

    def execute(self, sql: str, params=None) -> None:
        self.db.statements.append((sql, params))
        if "SELECT * FROM property_definitions" in sql:
            self._rows = [dict(self.db.definition)]
        elif "SELECT id, page_id, value_json FROM property_values" in sql:
            self._rows = list(self.db.values)
        elif "INSERT INTO property_values" in sql:
            self.db.migrated.append(params)
        elif "UPDATE property_definitions SET type" in sql:
            self.db.definition["type"] = params[0]
            self.db.definition["config"] = json.loads(params[1])

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)


class ChangeTypeDatabase(PropertyDatabase):
    def __init__(self) -> None:
        super().__init__()
        self.definition = {
            "id": "prop", "database_id": "db", "name": "State", "slug": "state", "type": "select",
            "config": {"options": [{"id": "s-do", "label": "Doing"}]}, "is_system": 0,
            "is_required": 0, "position": 1,
        }
        self.values = [
            {"id": "value-1", "page_id": "page-1", "value_json": {"option_id": "old-do", "label": "Doing"}},
            {"id": "value-2", "page_id": "page-2", "value_json": {"option_id": "legacy", "label": "Legacy label"}},
        ]
        self.migrated = []

    @contextmanager
    def transaction(self):
        try:
            yield ChangeTypeCursor(self)
        except Exception:
            self.rolled_back = True
            raise
        else:
            self.committed = True

    def fetch_one(self, sql: str, params=None):
        if "FROM property_definitions" in sql:
            return dict(self.definition)
        return super().fetch_one(sql, params)


def test_change_type_maps_existing_values_in_one_transaction_and_keeps_legacy_labels():
    db = ChangeTypeDatabase()
    repo = PropertyRepository(db)
    status_config = {
        "groups": {
            "todo": [{"id": "st-do", "label": "Doing"}],
            "in_progress": [],
            "complete": [],
        }
    }

    result = repo.change_type("prop", "status", status_config)

    migrated = [json.loads(params[3]) for params in db.migrated]
    assert migrated[0] == {"option_id": "st-do", "label": "Doing", "group": "todo"}
    assert migrated[1] == {"option_id": "legacy", "label": "Legacy label", "group": None}
    assert [params[0] for params in db.migrated] == ["value-1", "value-2"]
    assert db.committed and result.type == "status"


def test_status_config_requires_all_three_groups():
    class Properties:
        def get_definition(self, property_id):
            return None

    schema = SchemaService(Properties(), None)

    with pytest.raises(SchemaError, match="đủ ba nhóm"):
        schema.add_property("db", "State", PropertyType.STATUS, {"groups": {"todo": []}})

