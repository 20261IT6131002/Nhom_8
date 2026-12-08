"""Composition root: nơi DUY NHẤT khởi tạo và nối các đối tượng (repo → service).

UI chỉ nhận `Container`, không tự `new` repository/service.
"""

from __future__ import annotations

from dataclasses import dataclass

from .config import AppConfig
from .db import Database
from .repositories import NotebookRepository, NoteRepository, TagRepository, UserRepository
from .services import (
    AuthService,
    ExportService,
    NotebookService,
    NoteService,
    SessionManager,
    SettingsService,
    TagService,
)


@dataclass
class Container:
    config: AppConfig
    db: Database
    session: SessionManager
    auth: AuthService
    notes: NoteService
    notebooks: NotebookService
    tags: TagService
    settings: SettingsService
    export: ExportService


def build_container(config: AppConfig) -> Container:
    db = Database(config.db)  # kết nối lười (lazy) — chưa chạm MySQL ở bước này
    session = SessionManager()

    user_repo = UserRepository(db)
    note_repo = NoteRepository(db)
    notebook_repo = NotebookRepository(db)
    tag_repo = TagRepository(db)

    note_service = NoteService(note_repo, tag_repo, session)
    return Container(
        config=config,
        db=db,
        session=session,
        auth=AuthService(user_repo, session),
        notes=note_service,
        notebooks=NotebookService(notebook_repo, session),
        tags=TagService(tag_repo, session),
        settings=SettingsService(db, session),
        export=ExportService(note_service),
    )
