from __future__ import annotations

from datetime import datetime
from typing import Any

import pytest

from task_workspace.exceptions import FilterError, NotFoundError, SchemaError
from task_workspace.models import (
    AggregateFn,
    BoolOp,
    DatabaseDef,
    DatabaseView,
    FilterCondition,
    FilterGroup,
    GroupConfig,
    LayoutType,
    Page,
    PageBlock,
    PageWithValues,
    PropertyDefinition,
    PropertyType,
    PropertyValue,
    SortRule,
    User,
    ViewQuery,
)
from task_workspace.services import (
    BlockService,
    DatabaseService,
    FilterEngine,
    HookBus,
    Hooks,
    PageService,
    QueryEngine,
    SchemaService,
    SessionManager,
    ViewService,
)
from task_workspace.utils.ids import new_id


class MemDatabaseRepo:
    def __init__(self) -> None:
        self.items: dict[str, DatabaseDef] = {}

    def list_by_workspace(self, workspace_id: str, include_deleted: bool = False) -> list[DatabaseDef]:
        return [
            d
            for d in self.items.values()
            if d.workspace_id == workspace_id and (include_deleted or not d.is_deleted)
        ]

    def get(self, database_id: str, include_deleted: bool = False) -> DatabaseDef | None:
        d = self.items.get(database_id)
        if d is None or (d.is_deleted and not include_deleted):
            return None
        return d

    def insert(self, database: DatabaseDef) -> DatabaseDef:
        self.items[database.id] = database
        return database

    def update(self, database_id: str, **changes: Any) -> DatabaseDef:
        d = self.get(database_id)
        if d is None:
            raise NotFoundError(database_id)
        for k, v in changes.items():
            setattr(d, k, v)
        return d

    def set_deleted(self, database_id: str, deleted: bool) -> None:
        self.items[database_id].is_deleted = deleted


class MemPropertyRepo:
    def __init__(self, db_repo: MemDatabaseRepo | None = None) -> None:
        self.defs: dict[str, PropertyDefinition] = {}
        self.values: dict[tuple[str, str], PropertyValue] = {}
        self._db_repo = db_repo

    def list_definitions(self, database_id: str) -> list[PropertyDefinition]:
        return sorted([d for d in self.defs.values() if d.database_id == database_id], key=lambda d: d.position)

    def get_definition(self, property_id: str) -> PropertyDefinition | None:
        return self.defs.get(property_id)

    def insert_definition(self, definition: PropertyDefinition) -> PropertyDefinition:
        self.defs[definition.id] = definition
        return definition

    def update_definition(self, property_id: str, **changes: Any) -> PropertyDefinition:
        d = self.defs[property_id]
        for k, v in changes.items():
            setattr(d, k, v)
        return d

    def delete_definition(self, property_id: str) -> None:
        self.defs.pop(property_id, None)
        for key in [k for k in self.values if k[1] == property_id]:
            self.values.pop(key, None)

    def next_id_code(self, database_id: str) -> tuple[str, int]:
        assert self._db_repo is not None
        d = self._db_repo.get(database_id)
        if d is None:
            raise NotFoundError(database_id)
        d.id_sequence += 1
        return f"{d.id_prefix}-{d.id_sequence}", d.id_sequence

    def get_values(self, page_id: str) -> list[PropertyValue]:
        return [pv for (pid, _), pv in self.values.items() if pid == page_id]

    def upsert_value(self, page_id: str, property_id: str, value_json: dict[str, Any]) -> PropertyValue:
        pv = PropertyValue(id=new_id(), page_id=page_id, property_id=property_id, value_json=dict(value_json))
        self.values[(page_id, property_id)] = pv
        return pv

    def delete_value(self, page_id: str, property_id: str) -> None:
        self.values.pop((page_id, property_id), None)

    def list_values_by_property(self, property_id: str) -> list[PropertyValue]:
        return [pv for (_, prop_id), pv in self.values.items() if prop_id == property_id]


class MemPageRepo:
    def __init__(self, db_repo: MemDatabaseRepo, prop_repo: MemPropertyRepo) -> None:
        self.pages: dict[str, Page] = {}
        self._db_repo = db_repo
        self._prop_repo = prop_repo

    def get(self, page_id: str) -> Page | None:
        p = self.pages.get(page_id)
        return None if (p is None or p.is_deleted) else p

    def list_by_database(self, database_id: str) -> list[Page]:
        return sorted(
            [p for p in self.pages.values() if p.database_id == database_id and not p.is_deleted],
            key=lambda p: p.sort_order,
        )

    def insert(self, page: Page, values: dict[str, dict[str, Any]] | None = None) -> Page:
        if page.database_id and not page.task_code:
            code, seq = self._prop_repo.next_id_code(page.database_id)
            page.task_code, page.task_seq = code, seq
        self.pages[page.id] = page
        for prop_id, val in (values or {}).items():
            if val:
                self._prop_repo.upsert_value(page.id, prop_id, val)
        return page

    def update(self, page_id: str, **changes: Any) -> Page:
        p = self.get(page_id)
        if p is None:
            raise NotFoundError(page_id)
        for k, v in changes.items():
            setattr(p, k, v)
        return p

    def set_deleted(self, page_id: str, deleted: bool) -> None:
        self.pages[page_id].is_deleted = deleted

    def move(self, page_id: str, sort_order: float) -> None:
        self.pages[page_id].sort_order = sort_order

    def list_children(self, parent_page_id: str) -> list[Page]:
        return [p for p in self.pages.values() if p.parent_page_id == parent_page_id and not p.is_deleted]

    def query(self, query: ViewQuery) -> list[PageWithValues]:
        out: list[PageWithValues] = []
        for p in self.list_by_database(query.database_id):
            vals = {pv.property_id: pv.value_json for pv in self._prop_repo.get_values(p.id)}
            out.append(PageWithValues(page=p, values=vals))
        return out


class MemBlockRepo:
    def __init__(self) -> None:
        self.blocks: dict[str, PageBlock] = {}

    def list_by_page(self, page_id: str) -> list[PageBlock]:
        return sorted([b for b in self.blocks.values() if b.page_id == page_id], key=lambda b: b.position)

    def insert(self, block: PageBlock) -> PageBlock:
        self.blocks[block.id] = block
        return block

    def update(self, block_id: str, **changes: Any) -> PageBlock:
        b = self.blocks[block_id]
        for k, v in changes.items():
            setattr(b, k, v)
        return b

    def delete(self, block_id: str) -> None:
        self.blocks.pop(block_id, None)


class MemViewRepo:
    def __init__(self) -> None:
        self.views: dict[str, DatabaseView] = {}

    def list_by_database(self, database_id: str) -> list[DatabaseView]:
        return sorted(
            [v for v in self.views.values() if v.database_id == database_id and not v.is_linked_view],
            key=lambda v: v.position,
        )

    def list_by_host_page(self, host_page_id: str) -> list[DatabaseView]:
        return sorted(
            [v for v in self.views.values() if v.host_page_id == host_page_id and v.is_linked_view],
            key=lambda v: v.position,
        )

    def get(self, view_id: str) -> DatabaseView | None:
        return self.views.get(view_id)

    def insert(self, view: DatabaseView) -> DatabaseView:
        self.views[view.id] = view
        return view

    def update(self, view_id: str, **changes: Any) -> DatabaseView:
        v = self.views[view_id]
        for k, val in changes.items():
            setattr(v, k, val)
        return v

    def delete(self, view_id: str) -> None:
        self.views.pop(view_id, None)

    def reorder(self, ordered_view_ids: list[str]) -> None:
        for idx, vid in enumerate(ordered_view_ids, start=1):
            self.views[vid].position = idx


def _make_session() -> SessionManager:
    s = SessionManager()
    s.start(User(id="u-1", full_name="Khôi", email="khoi@test.vn"))
    return s


def test_api01_crud_and_hooks() -> None:
    db_repo = MemDatabaseRepo()
    prop_repo = MemPropertyRepo(db_repo)
    page_repo = MemPageRepo(db_repo, prop_repo)
    block_repo = MemBlockRepo()
    hooks = HookBus()
    session = _make_session()

    events: list[tuple[str, dict[str, Any]]] = []
    for name in (Hooks.PAGE_ADDED, Hooks.PROPERTY_EDITED, Hooks.DATES_CHANGED, Hooks.PAGE_DELETED):
        hooks.subscribe(name, lambda n=name, **kw: events.append((n, kw)))

    db_svc = DatabaseService(db_repo, prop_repo, session)
    page_svc = PageService(page_repo, hooks, session, properties=prop_repo, blocks=block_repo, databases=db_repo)
    blk_svc = BlockService(block_repo)

    db_def = db_svc.create_database("ws-1", "Tasks", id_prefix="TASK")
    props = prop_repo.list_definitions(db_def.id)
    assert any(p.type == PropertyType.TITLE.value and p.is_system for p in props)
    date_prop = next(p for p in props if p.type == PropertyType.DATE.value)

    p1 = page_svc.create_page(db_def.id, title="Task 1")
    p2 = page_svc.create_page(db_def.id, title="Task 2")
    assert (p1.task_code, p2.task_code) == ("TASK-1", "TASK-2")

    page_svc.set_property_value(p1.id, date_prop.id, {"start": "2026-12-04"})
    assert [e[0] for e in events] == [Hooks.PAGE_ADDED, Hooks.PAGE_ADDED, Hooks.PROPERTY_EDITED, Hooks.DATES_CHANGED]

    page_svc.move_page(p2.id, p1.id)
    ordered = page_repo.list_by_database(db_def.id)
    assert [p.id for p in ordered] == [p2.id, p1.id]

    b1 = blk_svc.add_block(p1.id, "to_do", {"text": "Checklist", "checked": False})
    blk_svc.update_block(b1.id, {"text": "Checklist", "checked": True})
    assert blk_svc.list_blocks(p1.id)[0].content["checked"] is True
    blk_svc.delete_block(b1.id)
    assert blk_svc.list_blocks(p1.id) == []

    page_svc.delete_page(p1.id)
    assert page_repo.get(p1.id) is None
    db_svc.delete_database(db_def.id)
    assert db_svc.list_databases("ws-1") == []
    restored = db_svc.restore_database(db_def.id)
    assert restored.is_deleted is False


def test_api02_schema_guards_and_select_to_status_remap() -> None:
    db_repo = MemDatabaseRepo()
    prop_repo = MemPropertyRepo(db_repo)
    session = _make_session()
    db_svc = DatabaseService(db_repo, prop_repo, session)
    schema = SchemaService(prop_repo, session)

    db_def = db_svc.create_database("ws-1", "Sprint", id_prefix="SPR")
    title_prop = next(p for p in schema.list_properties(db_def.id) if p.type == PropertyType.TITLE.value)

    with pytest.raises(SchemaError):
        schema.delete_property(title_prop.id)
    with pytest.raises(SchemaError):
        schema.change_type(title_prop.id, PropertyType.TEXT)
    with pytest.raises(SchemaError):
        schema.add_property(db_def.id, "Second Title", PropertyType.TITLE)

    sel = schema.add_property(
        db_def.id,
        "Giai đoạn",
        PropertyType.SELECT,
        {"options": [{"id": "o1", "label": "Đang làm"}, {"id": "o2", "label": "Chờ kiểm định"}]},
    )
    prop_repo.upsert_value("p1", sel.id, {"option_id": "o1", "label": "Đang làm"})
    prop_repo.upsert_value("p2", sel.id, {"option_id": "o2", "label": "Chờ kiểm định"})

    converted = schema.change_type(sel.id, PropertyType.STATUS)
    assert converted.type == PropertyType.STATUS.value
    v1 = prop_repo.values[("p1", sel.id)].value_json
    v2 = prop_repo.values[("p2", sel.id)].value_json
    assert v1["group"] == "in_progress" and v1["label"] == "Đang làm"
    assert v2["group"] == "todo" and v2["label"] == "Chờ kiểm định"
    assert schema.next_task_code(db_def.id) == "SPR-1"


def test_api03_timeline_auto_creates_date_and_linked_view_isolated() -> None:
    db_repo = MemDatabaseRepo()
    prop_repo = MemPropertyRepo(db_repo)
    view_repo = MemViewRepo()
    session = _make_session()
    db_def = db_repo.insert(DatabaseDef(id="db-no-date", workspace_id="ws", name="Notes", created_by="u-1"))
    views = ViewService(view_repo, db_repo, prop_repo, session)

    tl = views.create_view(db_def.id, "Timeline", LayoutType.TIMELINE)
    date_props = [p for p in prop_repo.list_definitions(db_def.id) if p.type == PropertyType.DATE.value]
    assert len(date_props) == 1
    assert tl.view_config["date_property_id"] == date_props[0].id

    lv = views.create_linked_view("dash-1", db_def.id, "My Notes", LayoutType.LIST)
    assert lv.is_linked_view is True and lv.database_id == db_def.id
    views.update_view_config(lv.id, filter_config={"operator": "AND", "conditions": []})
    assert view_repo.get(tl.id).filter_config is None

    db_repo.set_deleted(db_def.id, True)
    _v, available = views.resolve_linked_source(lv.id)
    assert available is False


def test_api04_nested_and_or_relative_date_me_and_sql_injection() -> None:
    engine = FilterEngine()
    defs = {
        "p_status": PropertyDefinition(id="p_status", database_id="db", name="Status", slug="status", type="status"),
        "p_prio": PropertyDefinition(id="p_prio", database_id="db", name="Priority", slug="prio", type="select"),
        "p_due": PropertyDefinition(id="p_due", database_id="db", name="Due", slug="due", type="date"),
        "p_asg": PropertyDefinition(id="p_asg", database_id="db", name="Assignee", slug="asg", type="person"),
        "p_tags": PropertyDefinition(id="p_tags", database_id="db", name="Tags", slug="tags", type="multi_select"),
        "p_title": PropertyDefinition(id="p_title", database_id="db", name="Title", slug="title", type="title"),
    }
    now = datetime(2026, 12, 4, 10, 0, 0)

    tree = FilterGroup(
        BoolOp.AND,
        (
            FilterCondition("p_status", "group_is_not", "complete"),
            FilterGroup(
                BoolOp.OR,
                (
                    FilterCondition("p_prio", "equals", "pri_high"),
                    FilterCondition("p_due", "on_or_before", "$TODAY"),
                ),
            ),
        ),
    )
    compiled = engine.compile(tree, defs, current_user_id="u-1", now=now)
    assert "val_status_group" in compiled.sql
    assert "val_option_id" in compiled.sql
    assert "`val_date_start` <=" in compiled.sql
    assert " OR " in compiled.sql and " AND (" in compiled.sql
    assert compiled.params[1] == "complete"
    assert compiled.params[3] == "pri_high"
    assert compiled.params[5].date().isoformat() == "2026-12-04"

    me_tree = FilterGroup(BoolOp.AND, (FilterCondition("p_asg", "equals", "$ME"),))
    assert "u-1" in engine.compile(me_tree, defs, current_user_id="u-1", now=now).params
    with pytest.raises(FilterError):
        engine.compile(me_tree, defs, current_user_id=None, now=now)

    tag_tree = FilterGroup(BoolOp.AND, (FilterCondition("p_tags", "contains", "tag_backend"),))
    assert "MEMBER OF" in engine.compile(tag_tree, defs, current_user_id="u-1", now=now).sql

    # SQL injection protection: giá trị không bao giờ lọt vào SQL
    evil = "' OR 1=1 --"
    inj = engine.compile(FilterGroup(BoolOp.AND, (FilterCondition("p_title", "equals", evil),)), defs, "u-1", now)
    assert evil not in inj.sql and evil in inj.params

    with pytest.raises(FilterError):
        engine.compile(FilterGroup(BoolOp.AND, (FilterCondition("p_due", "gt", "2026-12-04"),)), defs, "u-1", now)
    with pytest.raises(FilterError):
        engine.compile(FilterGroup(BoolOp.AND, (FilterCondition("unknown", "equals", "x"),)), defs, "u-1", now)


def test_api05_sort_group_aggregate_and_defaults() -> None:
    db_repo = MemDatabaseRepo()
    prop_repo = MemPropertyRepo(db_repo)
    page_repo = MemPageRepo(db_repo, prop_repo)
    view_repo = MemViewRepo()
    session = _make_session()

    db_def = db_repo.insert(DatabaseDef(id="db-1", workspace_id="ws", name="Tasks", created_by="u-1"))
    p_prio = prop_repo.insert_definition(
        PropertyDefinition(
            id="p_prio",
            database_id=db_def.id,
            name="Priority",
            slug="prio",
            type="select",
            config={"options": [{"id": "high", "label": "High", "rank": 2}, {"id": "low", "label": "Low", "rank": 1}]},
        )
    )
    p_asg = prop_repo.insert_definition(
        PropertyDefinition(id="p_asg", database_id=db_def.id, name="Assignee", slug="asg", type="person")
    )
    p_hrs = prop_repo.insert_definition(
        PropertyDefinition(id="p_hrs", database_id=db_def.id, name="Hours", slug="hrs", type="number")
    )

    page_repo.insert(
        Page(id="t1", workspace_id="ws", database_id=db_def.id, title="A", created_by="u-1"),
        {p_prio.id: {"option_id": "low", "label": "Low"}, p_asg.id: {"user_id": "u-1"}, p_hrs.id: {"number": 4}},
    )
    page_repo.insert(
        Page(id="t2", workspace_id="ws", database_id=db_def.id, title="B", created_by="u-1"),
        {p_prio.id: {"option_id": "high", "label": "High"}, p_asg.id: {"user_id": "u-1"}, p_hrs.id: {"number": 8}},
    )
    page_repo.insert(
        Page(id="t3", workspace_id="ws", database_id=db_def.id, title="C", created_by="u-1"),
        {p_asg.id: {"user_id": "u-2"}},
    )

    qe = QueryEngine(page_repo, prop_repo, view_repo, FilterEngine(), session)
    res = qe.run(
        ViewQuery(
            database_id=db_def.id,
            sorts=(SortRule(p_prio.id, "desc"),),
            group=GroupConfig(p_asg.id, hide_empty_groups=True),
            aggregates={p_hrs.id: AggregateFn.SUM, p_prio.id: AggregateFn.PERCENT_NOT_EMPTY},
            current_user_id="u-1",
        )
    )
    assert res.total_aggregates[p_hrs.id] == 12
    assert res.total_aggregates[p_prio.id] == 66.7
    by_key = {g.key: g for g in res.groups}
    assert [pwv.page.id for pwv in by_key["u-1"].pages] == ["t2", "t1"]
    assert by_key["u-1"].aggregates[p_hrs.id] == 12
    assert by_key["u-2"].aggregates[p_hrs.id] == 0

    defs = {p.id: p for p in prop_repo.list_definitions(db_def.id)}
    flt = FilterGroup(
        BoolOp.AND,
        (FilterCondition(p_prio.id, "equals", "high"), FilterCondition(p_asg.id, "equals", "$ME")),
    )
    defaults = qe.defaults_for_new_page(flt, defs)
    assert defaults[p_prio.id]["option_id"] == "high"
    assert defaults[p_asg.id]["user_id"] == "u-1"
