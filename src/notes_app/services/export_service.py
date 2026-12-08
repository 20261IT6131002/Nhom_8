"""Chủ sở hữu: TV-05 — nhiệm vụ APP-03. Xuất/nhập ghi chú: JSON, Markdown, CSV."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from ..models import Note
from .note_service import NoteService


class ExportService:
    def __init__(self, notes: NoteService) -> None:
        self._notes = notes

    def iter_all_notes(self) -> Iterator[Note]:
        """Generator duyệt toàn bộ ghi chú theo trang — KHÔNG nạp tất cả vào RAM một lần."""
        raise NotImplementedError("APP-03")

    def export_json(self, path: Path) -> int:
        """Trả về số ghi chú đã xuất."""
        raise NotImplementedError("APP-03")

    def export_markdown(self, directory: Path) -> int:
        """Mỗi ghi chú một file .md (tên file an toàn, không trùng)."""
        raise NotImplementedError("APP-03")

    def export_csv(self, path: Path) -> int:
        raise NotImplementedError("APP-03")

    def import_json(self, path: Path) -> int:
        """Nhập từ file JSON do `export_json` tạo ra; bỏ qua bản trùng; trả về số ghi chú đã nhập."""
        raise NotImplementedError("APP-03")
