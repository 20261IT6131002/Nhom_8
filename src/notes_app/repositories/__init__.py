"""Tầng repository: CHỈ chứa SQL, không chứa quy tắc nghiệp vụ, không import tkinter.

Quy tắc bắt buộc: mọi truy vấn dữ liệu của người dùng đều lọc theo `user_id` và dùng tham số `%s`
(không nối chuỗi SQL) để chống SQL injection và rò rỉ dữ liệu giữa các tài khoản.
"""

from .base import BaseRepository
from .note_repository import NoteRepository
from .notebook_repository import NotebookRepository
from .tag_repository import TagRepository
from .user_repository import UserRepository

__all__ = [
    "BaseRepository",
    "NoteRepository",
    "NotebookRepository",
    "TagRepository",
    "UserRepository",
]
