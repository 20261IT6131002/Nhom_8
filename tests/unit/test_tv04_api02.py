from __future__ import annotations

import json
from contextlib import contextmanager

import pytest

from task_workspace.exceptions import NotFoundError, SchemaError, ValidationError
from task_workspace.models import PropertyDefinition, PropertyType
from task_workspace.repositories.property_repository import PropertyRepository
from task_workspace.services.schema_service import SchemaService
from task_workspace.utils.property_values import (
    convert_property_value,
    default_property_value,
    normalize_property_value,
)


class PropertyCursor:
    def __init__(self, db: PropertyDatabase) -> None:
        self.db = db
        self.rowcount = 1
        self._rows: list[dict] = []

    def execute(self, sql: str, params=None) -> None:
        self.db.statements.append((sql, params))
        if "SELECT id FROM `databases`" in sql:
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


def test_schema_service_crud_and_config_validation():
    class FakeProps:
        def __init__(self) -> None:
            self.items = {
                "p-title": PropertyDefinition("p-title", "db", "Name", "name", "title", is_system=True, position=0),
            }
            self.seq = 0

        def list_definitions(self, database_id):
            return list(self.items.values())

        def get_definition(self, property_id):
            return self.items.get(property_id)

        def insert_definition(self, definition):
            self.items[definition.id] = definition
            return definition

        def update_definition(self, property_id, **changes):
            prop = self.items[property_id]
            for k, v in changes.items():
                setattr(prop, k, v)
            return prop

        def change_type(self, property_id, new_type, new_config):
            prop = self.items[property_id]
            prop.type = new_type
            prop.config = new_config
            return prop

        def delete_definition(self, property_id):
            self.items.pop(property_id)

        def next_id_code(self, database_id):
            self.seq += 1
            return f"TASK-{self.seq}", self.seq

    props = FakeProps()
    schema = SchemaService(props, None)

    assert len(schema.list_properties("db")) == 1
    sel = schema.add_property(
        "db",
        "Priority",
        PropertyType.SELECT,
        {"options": [{"id": "hi", "label": "High"}]},
    )
    assert sel.position == 1
    rel = schema.add_property(
        "db",
        "Project",
        PropertyType.RELATION,
        {"target_database_id": "db-proj", "two_way": True},
    )
    assert rel.config["two_way"] is True
    rollup = schema.add_property(
        "db",
        "Done %",
        PropertyType.ROLLUP,
        {"relation_property_id": rel.id, "target_property_id": "st", "function": "percent_per_group"},
    )
    assert rollup.config["function"] == "percent_per_group"

    updated = schema.update_property(sel.id, name="Urgency")
    assert updated.name == "Urgency" and updated.slug == "urgency"
    assert schema.update_property(sel.id).id == sel.id

    changed = schema.change_type(sel.id, PropertyType.STATUS)
    assert changed.type == "status" and changed.config["groups"]["todo"][0]["id"] == "hi"
    assert schema.change_type(sel.id, PropertyType.STATUS).type == "status"
    back_to_select = schema.change_type(sel.id, PropertyType.SELECT)
    assert back_to_select.type == "select"

    notes = schema.add_property("db", "Notes", PropertyType.TEXT)
    assert notes.config == {}
    due = schema.add_property("db", "Due", PropertyType.DATE)
    assert due.config == {"include_time": False, "allow_end_date": True}
    default_status = schema.add_property("db", "Stage", PropertyType.STATUS)
    assert set(default_status.config["groups"]) == {"todo", "in_progress", "complete"}
    assert schema.change_type(notes.id, PropertyType.STATUS).type == "status"

    assert schema.next_task_code("db") == "TASK-1"
    schema.delete_property(sel.id)
    assert props.get_definition(sel.id) is None

    for bad_call in (
        lambda: schema.list_properties(""),
        lambda: schema.add_property("db", "Bad", "unknown"),  # type: ignore[arg-type]
        lambda: schema.add_property("db", "Second Title", PropertyType.TITLE),
        lambda: schema.add_property("db", "BadRel", PropertyType.RELATION, {}),
        lambda: schema.add_property("db", "BadRollup", PropertyType.ROLLUP, {"relation_property_id": "r"}),
        lambda: schema.add_property("db", "BadDate", PropertyType.DATE, {"include_time": "yes"}),
        lambda: schema.delete_property("p-title"),
        lambda: schema.change_type("p-title", PropertyType.TEXT),
    ):
        with pytest.raises((SchemaError, ValidationError)):
            bad_call()

    with pytest.raises(NotFoundError):
        schema.update_property("missing", name="X")
    with pytest.raises(NotFoundError):
        schema.delete_property("missing")
    with pytest.raises(NotFoundError):
        schema.change_type("missing", PropertyType.TEXT)


def test_property_values_normalization_defaults_and_conversions():
    assert normalize_property_value("title", {"text": "Hello"}) == {"text": "Hello"}
    assert normalize_property_value("number", 42) == {"number": 42}
    assert normalize_property_value("checkbox", True) == {"checked": True}
    assert normalize_property_value("date", "2026-12-09")["start"] == "2026-12-09"
    assert normalize_property_value("select", {"option_id": "o1", "label": "A"})["option_id"] == "o1"
    assert normalize_property_value("multi_select", {"option_ids": ["a"]}) == {"option_ids": ["a"]}
    assert normalize_property_value("person", {"user_id": "u1"}) == {"user_ids": ["u1"], "user_id": "u1"}

    for kind, bad in (
        ("text", 123),
        ("number", True),
        ("checkbox", "yes"),
        ("date", "not-a-date"),
        ("status", {}),
        ("multi_select", {"option_ids": "bad"}),
        ("person", {}),
        ("id", "TASK-1"),
    ):
        with pytest.raises(ValidationError):
            normalize_property_value(kind, bad)

    assert default_property_value("title") == {"text": ""}
    assert default_property_value("number") == {"number": 0}
    assert default_property_value("select", {"options": [{"id": "o1", "label": "One"}]}) == {
        "option_id": "o1",
        "label": "One",
    }

    assert convert_property_value({"number": 12}, "number", "text", {}) == {"text": "12"}
    assert convert_property_value({"text": "3.5"}, "text", "number", {}) == {"number": 3.5}
    assert convert_property_value({"text": "yes"}, "text", "checkbox", {}) == {"checked": True}
    assert convert_property_value({"text": "no"}, "text", "checkbox", {}) == {"checked": False}
    assert convert_property_value({"text": "2026-12-09"}, "text", "date", {})["start"] == "2026-12-09T00:00:00"
    assert convert_property_value({"option_id": "o1"}, "select", "multi_select", {}) == {"option_ids": ["o1"]}
    assert convert_property_value({"user_id": "u1"}, "person", "person", {}) == {"user_ids": ["u1"]}

    with pytest.raises(SchemaError):
        convert_property_value({"text": "abc"}, "text", "number", {})
    with pytest.raises(SchemaError):
        convert_property_value({"text": "maybe"}, "text", "checkbox", {})


def test_property_repository_update_delete_and_next_id():
    class RepoDB(ChangeTypeDatabase):
        def fetch_all(self, sql: str, params=None):
            if "SELECT slug FROM property_definitions" in sql:
                return [{"slug": "priority"}]
            if "FROM property_values WHERE page_id" in sql:
                return [
                    {"id": "v1", "page_id": "p1", "property_id": "prop", "value_json": {"text": "hi"}},
                ]
            return []

    class RepoCursor(ChangeTypeCursor):
        def execute(self, sql: str, params=None) -> None:
            super().execute(sql, params)
            if "SELECT slug FROM property_definitions" in sql:
                self._rows = [{"slug": "priority"}]
            elif "SELECT id_prefix, id_sequence FROM `databases`" in sql:
                self._rows = [{"id_prefix": "TASK", "id_sequence": 5}]
            elif "SELECT is_system, type FROM property_definitions" in sql:
                self._rows = [{"is_system": 0, "type": "select"}]

    db = RepoDB()
    db.transaction = contextmanager(lambda: (yield RepoCursor(db)))  # type: ignore[method-assign]
    repo = PropertyRepository(db)
    updated = repo.update_definition("prop", name="Priority", config={"options": []})
    assert updated.id == "prop"
    assert repo.next_id_code("db") == ("TASK-5", 5)
    assert len(repo.get_values("p1")) == 1
    repo.delete_definition("prop")
