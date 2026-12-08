"""Tầng service: quy tắc nghiệp vụ + kiểm tra dữ liệu. Không chứa SQL, không import tkinter.

Service nhận repository qua constructor (Dependency Injection) để unit test bằng fake repository.
"""

from .auth_service import AuthService
from .export_service import ExportService
from .note_service import NoteService
from .notebook_service import NotebookService
from .session import SessionManager
from .settings_service import SettingsService
from .tag_service import TagService

__all__ = [
    "AuthService",
    "ExportService",
    "NoteService",
    "NotebookService",
    "SessionManager",
    "SettingsService",
    "TagService",
]
