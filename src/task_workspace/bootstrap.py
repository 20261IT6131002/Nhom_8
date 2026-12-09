"""Composition root: nơi DUY NHẤT khởi tạo và nối các đối tượng (repository → service → engine).

UI chỉ nhận `Container`, không tự `new` repository/service.
"""

from __future__ import annotations

from dataclasses import dataclass

from .config import AppConfig
from .db import Database
from .repositories import (
    AutomationRepository,
    BlockRepository,
    DatabaseRepository,
    DependencyRepository,
    PageRepository,
    PropertyRepository,
    RelationRepository,
    ScheduleRepository,
    TemplateRepository,
    ViewRepository,
)
from .services import (
    AutomationEngine,
    BlockService,
    DatabaseService,
    FilterEngine,
    GraphEngine,
    HookBus,
    PageService,
    QueryEngine,
    RecurringTaskWorker,
    RelationService,
    RollupEngine,
    SchemaService,
    SessionManager,
    ViewService,
)


@dataclass
class Container:
    config: AppConfig
    db: Database
    session: SessionManager
    hooks: HookBus
    # TV-04
    databases: DatabaseService
    pages: PageService
    blocks: BlockService
    schema: SchemaService
    views: ViewService
    filters: FilterEngine
    queries: QueryEngine
    # TV-05
    relations: RelationService
    rollups: RollupEngine
    graph: GraphEngine
    recurring: RecurringTaskWorker
    automations: AutomationEngine


def build_container(config: AppConfig) -> Container:
    db = Database(config.db)  # kết nối lười (lazy) — chưa chạm MySQL ở bước này
    session = SessionManager()
    hooks = HookBus()

    database_repo = DatabaseRepository(db)
    page_repo = PageRepository(db)
    block_repo = BlockRepository(db)
    property_repo = PropertyRepository(db)
    view_repo = ViewRepository(db)
    relation_repo = RelationRepository(db)
    dependency_repo = DependencyRepository(db)
    template_repo = TemplateRepository(db)
    schedule_repo = ScheduleRepository(db)
    automation_repo = AutomationRepository(db)

    filters = FilterEngine()
    page_service = PageService(page_repo, hooks, session)

    # Các engine của TV-05 tự đăng ký hook bằng `.attach()` — gọi ở đây khi ENG-0x hoàn thành.
    return Container(
        config=config,
        db=db,
        session=session,
        hooks=hooks,
        databases=DatabaseService(database_repo, property_repo, session),
        pages=page_service,
        blocks=BlockService(block_repo),
        schema=SchemaService(property_repo, session),
        views=ViewService(view_repo, database_repo, property_repo, session, page_repo),
        filters=filters,
        queries=QueryEngine(page_repo, property_repo, view_repo, filters, session, database_repo),
        relations=RelationService(relation_repo, property_repo, hooks),
        rollups=RollupEngine(relation_repo, property_repo, page_repo, hooks),
        graph=GraphEngine(dependency_repo, page_repo, property_repo, hooks),
        recurring=RecurringTaskWorker(schedule_repo, template_repo, page_service),
        automations=AutomationEngine(automation_repo, page_service, hooks),
    )
