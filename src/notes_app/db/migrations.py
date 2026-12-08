"""Bộ chạy migration — chủ sở hữu: TV-01 (nhiệm vụ DB-04).

Quy ước: các file `sql/migrations/NNN_ten.sql` được chạy tăng dần theo NNN, mỗi file đúng một lần;
bảng `schema_migrations(version, description, applied_at)` ghi lại phiên bản đã áp dụng.
"""

from __future__ import annotations

from pathlib import Path

from .connection import Database

MIGRATIONS_DIR = Path(__file__).resolve().parents[3] / "sql" / "migrations"


def current_version(db: Database) -> str | None:
    """Phiên bản migration mới nhất đã áp dụng (None nếu chưa có)."""
    raise NotImplementedError("DB-04")


def pending_migrations(db: Database, directory: Path = MIGRATIONS_DIR) -> list[Path]:
    raise NotImplementedError("DB-04")


def migrate(db: Database, directory: Path = MIGRATIONS_DIR) -> list[str]:
    """Áp dụng các migration còn thiếu, trả về danh sách phiên bản vừa chạy."""
    raise NotImplementedError("DB-04")
