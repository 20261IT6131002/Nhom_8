from __future__ import annotations

from datetime import datetime
from typing import Any

import pytest
from test_tv04_core_api import MemBlockRepo, MemDatabaseRepo, MemPageRepo, MemPropertyRepo

from task_workspace.exceptions import CircularReferenceError, ValidationError
from task_workspace.models import (
    DatabaseAutomation,
    DatabaseDef,
    DatabaseTemplate,
    DependencyShiftMode,
    Page,
    PageRelation,
    PropertyDefinition,
    RecurringSchedule,
    TaskDependency,
    TriggerType,
    User,
)
from task_workspace.services import (
    AutomationEngine,
    GraphEngine,
    HookBus,
    PageService,
    RecurringTaskWorker,
    RelationService,
    RollupEngine,
    SessionManager,
    compute_next_run,
    would_create_cycle,
)
from task_workspace.utils.ids import new_id


class MemRelationRepo:
    def __init__(self) -> None:
        self.rows: list[PageRelation] = []

    def link(self, relation_property_id: str, source_page_id: str, target_page_id: str) -> PageRelation:
        for r in self.rows:
            if (r.relation_property_id, r.source_page_id, r.target_page_id) == (
                relation_property_id,
                source_page_id,
                target_page_id,
            ):
                return r
        rel = PageRelation(
            id=new_id(),
            relation_property_id=relation_property_id,
            source_page_id=source_page_id,
            target_page_id=target_page_id,
        )
        self.rows.append(rel)
        return rel

    def unlink(self, relation_property_id: str, source_page_id: str, target_page_id: str) -> None:
        self.rows = [
            r
            for r in self.rows
            if (r.relation_property_id, r.source_page_id, r.target_page_id)
            != (relation_property_id, source_page_id, target_page_id)
        ]

    def list_targets(self, relation_property_id: str, source_page_id: str) -> list[PageRelation]:
        return [
            r
            for r in self.rows
            if r.relation_property_id == relation_property_id and r.source_page_id == source_page_id
        ]

    def list_sources(self, relation_property_id: str, target_page_id: str) -> list[PageRelation]:
        return [
            r
            for r in self.rows
            if r.relation_property_id == relation_property_id and r.target_page_id == target_page_id
        ]

    def list_by_page(self, page_id: str) -> list[PageRelation]:
        return [r for r in self.rows if r.source_page_id == page_id or r.target_page_id == page_id]


class MemDependencyRepo:
    def __init__(self) -> None:
        self.deps: list[TaskDependency] = []

    def list_by_database(self, database_id: str) -> list[TaskDependency]:
        return [d for d in self.deps if d.database_id == database_id]

    def insert(self, dependency: TaskDependency) -> TaskDependency:
        self.deps.append(dependency)
        return dependency

    def delete(self, blocking_page_id: str, blocked_page_id: str) -> None:
        self.deps = [
            d for d in self.deps if (d.blocking_page_id, d.blocked_page_id) != (blocking_page_id, blocked_page_id)
        ]


class MemTemplateRepo:
    def __init__(self) -> None:
        self.items: dict[str, DatabaseTemplate] = {}

    def get(self, template_id: str) -> DatabaseTemplate | None:
        return self.items.get(template_id)

    def get_default(self, database_id: str) -> DatabaseTemplate | None:
        return next((t for t in self.items.values() if t.database_id == database_id and t.is_default), None)

    def insert(self, template: DatabaseTemplate) -> DatabaseTemplate:
        self.items[template.id] = template
        return template


class MemScheduleRepo:
    def __init__(self) -> None:
        self.items: dict[str, RecurringSchedule] = {}

    def list_due(self, now: datetime) -> list[RecurringSchedule]:
        return [s for s in self.items.values() if s.is_active and s.next_run_at <= now]

    def insert(self, schedule: RecurringSchedule) -> RecurringSchedule:
        self.items[schedule.id] = schedule
        return schedule

    def mark_ran(self, schedule_id: str, ran_at: datetime, next_run_at: datetime) -> None:
        s = self.items[schedule_id]
        s.last_run_at = ran_at
        s.next_run_at = next_run_at


class MemAutomationRepo:
    def __init__(self) -> None:
        self.rules: dict[str, DatabaseAutomation] = {}
        self.logs: list[dict[str, Any]] = []

    def list_active(self, database_id: str, trigger_type: TriggerType) -> list[DatabaseAutomation]:
        tt = trigger_type.value if isinstance(trigger_type, TriggerType) else str(trigger_type)
        return [r for r in self.rules.values() if r.database_id == database_id and r.is_active and r.trigger_type == tt]

    def insert(self, automation: DatabaseAutomation) -> DatabaseAutomation:
        self.rules[automation.id] = automation
        return automation

    def log_execution(
        self,
        automation_id: str,
        correlation_id: str,
        recursion_depth: int,
        status: str,
        trigger_page_id: str | None = None,
        error_message: str | None = None,
    ) -> None:
        self.logs.append(
            {
                "automation_id": automation_id,
                "correlation_id": correlation_id,
                "recursion_depth": recursion_depth,
                "status": status,
                "trigger_page_id": trigger_page_id,
                "error_message": error_message,
            }
        )


def _session() -> SessionManager:
    s = SessionManager()
    s.start(User(id="u-1", full_name="Khôi", email="khoi@test.vn"))
    return s


def test_eng01_and_eng02_two_way_relation_and_rollup_percent_per_group() -> None:
    db_repo = MemDatabaseRepo()
    prop_repo = MemPropertyRepo(db_repo)
    page_repo = MemPageRepo(db_repo, prop_repo)
    rel_repo = MemRelationRepo()
    hooks = HookBus()
    session = _session()

    db_repo.insert(DatabaseDef(id="db-proj", workspace_id="ws", name="Projects", id_prefix="PROJ", created_by="u-1"))
    db_repo.insert(DatabaseDef(id="db-task", workspace_id="ws", name="Tasks", id_prefix="TASK", created_by="u-1"))

    p_proj_tasks = prop_repo.insert_definition(
        PropertyDefinition(
            id="rel-proj-tasks",
            database_id="db-proj",
            name="Tasks",
            slug="tasks",
            type="relation",
            config={"target_database_id": "db-task", "two_way": True, "reverse_property_id": "rel-task-proj"},
        )
    )
    p_task_proj = prop_repo.insert_definition(
        PropertyDefinition(
            id="rel-task-proj",
            database_id="db-task",
            name="Project",
            slug="project",
            type="relation",
            config={"target_database_id": "db-proj", "two_way": True, "reverse_property_id": "rel-proj-tasks"},
        )
    )
    p_task_status = prop_repo.insert_definition(
        PropertyDefinition(id="p-status", database_id="db-task", name="Status", slug="status", type="status")
    )
    p_rollup = prop_repo.insert_definition(
        PropertyDefinition(
            id="p-progress",
            database_id="db-proj",
            name="Progress",
            slug="progress",
            type="rollup",
            config={
                "relation_property_id": p_proj_tasks.id,
                "target_property_id": p_task_status.id,
                "function": "percent_per_group",
                "group": "complete",
            },
        )
    )

    proj = page_repo.insert(Page(id="proj-1", workspace_id="ws", database_id="db-proj", title="P1", created_by="u-1"))
    tasks = [
        page_repo.insert(Page(id=f"t-{i}", workspace_id="ws", database_id="db-task", title=f"T{i}", created_by="u-1"))
        for i in range(5)
    ]

    rel_svc = RelationService(rel_repo, prop_repo, hooks)
    rollup = RollupEngine(rel_repo, prop_repo, page_repo, hooks)
    rollup.attach()
    page_svc = PageService(page_repo, hooks, session, properties=prop_repo, databases=db_repo)

    assert rollup.compute(p_rollup.id, proj.id) == {"number": 0}

    with pytest.raises(ValidationError):
        rel_svc.link(p_task_proj.id, proj.id, proj.id)

    # Liên kết 5 task (gọi trùng 2 lần vẫn idempotent) + kiểm tra 2 chiều
    for t in tasks:
        rel_svc.link(p_task_proj.id, t.id, proj.id)
    rel_svc.link(p_task_proj.id, tasks[0].id, proj.id)
    assert len(rel_svc.list_related(p_proj_tasks.id, proj.id)) == 5

    done_val = {"option_id": "st_done", "label": "Done", "group": "complete"}
    for t in tasks[:3]:
        page_svc.set_property_value(t.id, p_task_status.id, done_val)
    assert prop_repo.values[(proj.id, p_rollup.id)].value_json == {"number": 60.0}

    rel_svc.unlink(p_task_proj.id, tasks[4].id, proj.id)
    assert tasks[4].id not in rel_svc.list_related(p_proj_tasks.id, proj.id)
    assert prop_repo.values[(proj.id, p_rollup.id)].value_json == {"number": 75.0}


def test_eng03_cycle_detection_and_auto_shift_modes() -> None:
    assert would_create_cycle([], ("a", "a")) is True
    assert would_create_cycle([], ("a", "b")) is False
    # Diamond DAG không phải vòng lặp
    assert would_create_cycle([("a", "b"), ("a", "c"), ("b", "d")], ("c", "d")) is False
    # Chuỗi dài + cạnh ngược tạo vòng lặp
    assert would_create_cycle([("a", "b"), ("b", "c"), ("c", "d")], ("d", "a")) is True

    db_repo = MemDatabaseRepo()
    prop_repo = MemPropertyRepo(db_repo)
    page_repo = MemPageRepo(db_repo, prop_repo)
    dep_repo = MemDependencyRepo()
    hooks = HookBus()
    session = _session()

    db_def = db_repo.insert(
        DatabaseDef(
            id="db-g",
            workspace_id="ws",
            name="Gantt",
            created_by="u-1",
            dependency_shift_mode=DependencyShiftMode.SHIFT_ONLY_OVERLAP.value,
        )
    )
    p_due = prop_repo.insert_definition(
        PropertyDefinition(id="p-due", database_id=db_def.id, name="Due", slug="due", type="date")
    )
    a1 = page_repo.insert(
        Page(id="a1", workspace_id="ws", database_id=db_def.id, title="A.1", created_by="u-1"),
        {p_due.id: {"start": "2026-12-01", "end": "2026-12-03"}},
    )
    a2 = page_repo.insert(
        Page(id="a2", workspace_id="ws", database_id=db_def.id, title="A.2", created_by="u-1"),
        {p_due.id: {"start": "2026-12-04", "end": "2026-12-06"}},
    )
    a3 = page_repo.insert(
        Page(id="a3", workspace_id="ws", database_id=db_def.id, title="A.3", created_by="u-1"),
        {p_due.id: {"start": "2026-12-07", "end": "2026-12-08"}},
    )

    page_svc = PageService(page_repo, hooks, session, properties=prop_repo, databases=db_repo)
    graph = GraphEngine(dep_repo, page_repo, prop_repo, hooks, databases=db_repo, page_service=page_svc)
    graph.attach()

    graph.add_dependency(a1.id, a2.id, lag_days=1)
    graph.add_dependency(a2.id, a3.id, lag_days=0)
    with pytest.raises(CircularReferenceError):
        graph.add_dependency(a3.id, a1.id)

    page_svc.set_property_value(a1.id, p_due.id, {"start": "2026-12-01", "end": "2026-12-06"})
    assert prop_repo.values[(a2.id, p_due.id)].value_json["start"] == "2026-12-07"
    assert prop_repo.values[(a2.id, p_due.id)].value_json["end"] == "2026-12-09"
    assert prop_repo.values[(a3.id, p_due.id)].value_json["start"] == "2026-12-09"
    assert prop_repo.values[(a3.id, p_due.id)].value_json["end"] == "2026-12-10"

    db_def.dependency_shift_mode = DependencyShiftMode.DO_NOT_SHIFT.value
    page_svc.set_property_value(a1.id, p_due.id, {"start": "2026-12-01", "end": "2026-12-20"})
    assert prop_repo.values[(a2.id, p_due.id)].value_json["start"] == "2026-12-07"

    # Chặn vòng lặp Sub-items
    graph.add_subitem(a1.id, a2.id)
    with pytest.raises(CircularReferenceError):
        graph.add_subitem(a2.id, a1.id)


def test_eng04_compute_next_run_edge_cases_and_worker_idempotent() -> None:
    weekly = RecurringSchedule(
        id="s1",
        database_id="db-1",
        template_id="tpl-1",
        frequency="weekly",
        days_of_week=["MON"],
        run_time="08:30:00",
        next_run_at=datetime(2026, 12, 7, 8, 30),
        created_by="u-1",
    )
    assert compute_next_run(weekly, datetime(2026, 12, 7, 8, 30)) == datetime(2026, 12, 14, 8, 30)

    monthly = RecurringSchedule(
        id="s2",
        database_id="db-1",
        template_id="tpl-1",
        frequency="monthly",
        day_of_month=31,
        run_time="09:00:00",
        next_run_at=datetime(2026, 1, 31, 9, 0),
        created_by="u-1",
    )
    assert compute_next_run(monthly, datetime(2026, 1, 31, 9, 0)) == datetime(2026, 2, 28, 9, 0)

    yearly = RecurringSchedule(
        id="s3",
        database_id="db-1",
        template_id="tpl-1",
        frequency="yearly",
        month_of_year=2,
        day_of_month=29,
        run_time="09:00:00",
        next_run_at=datetime(2024, 2, 29, 9, 0),
        created_by="u-1",
    )
    assert compute_next_run(yearly, datetime(2024, 2, 29, 9, 0)) == datetime(2025, 2, 28, 9, 0)

    # Worker run_once nhân bản thuộc tính + block và idempotent
    db_repo = MemDatabaseRepo()
    prop_repo = MemPropertyRepo(db_repo)
    page_repo = MemPageRepo(db_repo, prop_repo)
    block_repo = MemBlockRepo()
    tpl_repo = MemTemplateRepo()
    sched_repo = MemScheduleRepo()
    hooks = HookBus()
    session = _session()

    db_repo.insert(DatabaseDef(id="db-1", workspace_id="ws", name="Tasks", created_by="u-1"))
    tpl_repo.insert(
        DatabaseTemplate(
            id="tpl-1",
            database_id="db-1",
            name="Họp đồng bộ Sprint",
            default_properties={"p-st": {"option_id": "st_todo", "group": "todo"}},
            template_blocks=[{"block_type": "to_do", "content": {"text": "Điểm danh", "checked": False}}],
            created_by="u-1",
        )
    )
    sched_repo.insert(weekly)

    page_svc = PageService(
        page_repo, hooks, session, properties=prop_repo, blocks=block_repo, templates=tpl_repo, databases=db_repo
    )
    worker = RecurringTaskWorker(sched_repo, tpl_repo, page_svc)

    created = worker.run_once(now=datetime(2026, 12, 7, 8, 30))
    assert len(created) == 1
    assert created[0].title == "Họp đồng bộ Sprint"
    assert len(block_repo.list_by_page(created[0].id)) == 1
    assert worker.run_once(now=datetime(2026, 12, 7, 8, 30)) == []


def test_eng05_automation_uc052_and_loop_breaker() -> None:
    db_repo = MemDatabaseRepo()
    prop_repo = MemPropertyRepo(db_repo)
    page_repo = MemPageRepo(db_repo, prop_repo)
    auto_repo = MemAutomationRepo()
    hooks = HookBus()
    session = _session()

    db_repo.insert(DatabaseDef(id="db-1", workspace_id="ws", name="Tasks", created_by="u-1"))
    p_status = prop_repo.insert_definition(
        PropertyDefinition(id="p-st", database_id="db-1", name="Status", slug="status", type="status")
    )
    p_done_at = prop_repo.insert_definition(
        PropertyDefinition(id="p-done-at", database_id="db-1", name="Completed At", slug="done_at", type="date")
    )
    p_prio = prop_repo.insert_definition(
        PropertyDefinition(id="p-prio", database_id="db-1", name="Priority", slug="prio", type="select")
    )

    page_svc = PageService(page_repo, hooks, session, properties=prop_repo, databases=db_repo)
    engine = AutomationEngine(auto_repo, page_svc, hooks)
    engine.attach()

    auto_repo.insert(
        DatabaseAutomation(
            id="rule-done",
            database_id="db-1",
            name="Set Completed At",
            trigger_type=TriggerType.PROPERTY_EDITED.value,
            trigger_config={"property_id": p_status.id, "operator": "group_is_set_to", "value": "complete"},
            actions_config=[{"action": "edit_property", "property_id": p_done_at.id, "value": "$NOW"}],
            created_by="u-1",
        )
    )

    task = page_svc.create_page("db-1", title="Test Auto")
    page_svc.set_property_value(task.id, p_status.id, {"option_id": "st_done", "label": "Done", "group": "complete"})
    assert (task.id, p_done_at.id) in prop_repo.values
    assert prop_repo.values[(task.id, p_done_at.id)].value_json["start"]

    # Cặp Automation A <-> B gây vòng lặp vô hạn -> phải ngắt mạch ở max_recursion_depth = 3
    auto_repo.rules.clear()
    auto_repo.logs.clear()
    auto_repo.insert(
        DatabaseAutomation(
            id="loop-a",
            database_id="db-1",
            name="Loop A",
            trigger_type=TriggerType.PROPERTY_EDITED.value,
            trigger_config={"property_id": p_status.id, "operator": "any_change"},
            actions_config=[{"action": "edit_property", "property_id": p_prio.id, "value": {"option_id": "p1"}}],
            max_recursion_depth=3,
            created_by="u-1",
        )
    )
    auto_repo.insert(
        DatabaseAutomation(
            id="loop-b",
            database_id="db-1",
            name="Loop B",
            trigger_type=TriggerType.PROPERTY_EDITED.value,
            trigger_config={"property_id": p_prio.id, "operator": "any_change"},
            actions_config=[
                {
                    "action": "edit_property",
                    "property_id": p_status.id,
                    "value": {"option_id": "st_review", "group": "in_progress"},
                }
            ],
            max_recursion_depth=3,
            created_by="u-1",
        )
    )
    engine.execute(auto_repo.rules["loop-a"], task.id, depth=3, correlation_id="corr-loop")
    assert any(log["status"] == "skipped_loop_limit" and log["correlation_id"] == "corr-loop" for log in auto_repo.logs)
