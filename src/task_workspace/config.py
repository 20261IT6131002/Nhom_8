"""Đọc cấu hình từ biến môi trường / file `.env` (tiền tố `TW_`)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .exceptions import ConfigError

try:  # python-dotenv là tuỳ chọn khi chạy test
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None


@dataclass(frozen=True)
class DatabaseConfig:
    host: str
    port: int
    user: str
    password: str
    database: str
    pool_size: int = 5


@dataclass(frozen=True)
class AppConfig:
    db: DatabaseConfig
    log_level: str = "INFO"
    log_dir: Path = Path("logs")
    current_user_id: str | None = None  # UUID trong bảng `users`; dùng cho biến động "Me" (US-02.2, UC-03.1)


def _int(env: dict[str, str], key: str, default: int) -> int:
    raw = env.get(key)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ConfigError(f"Biến {key} phải là số nguyên, nhận được: {raw!r}") from exc


def load_config(env_file: str | Path | None = ".env", environ: dict[str, str] | None = None) -> AppConfig:
    """Tạo `AppConfig`.

    Args:
        env_file: đường dẫn `.env` (bỏ qua nếu không tồn tại hoặc thiếu python-dotenv).
        environ: truyền dict để test; mặc định dùng `os.environ`.
    """
    if environ is None:
        if env_file and load_dotenv is not None and Path(env_file).is_file():
            load_dotenv(env_file, override=False)
        environ = dict(os.environ)

    db = DatabaseConfig(
        host=environ.get("TW_DB_HOST", "127.0.0.1"),
        port=_int(environ, "TW_DB_PORT", 3306),
        user=environ.get("TW_DB_USER", "root"),
        password=environ.get("TW_DB_PASSWORD", ""),
        database=environ.get("TW_DB_NAME", "task_workspace_db"),
        pool_size=_int(environ, "TW_DB_POOL_SIZE", 5),
    )
    level = environ.get("TW_LOG_LEVEL", "INFO").upper()
    if level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
        raise ConfigError(f"TW_LOG_LEVEL không hợp lệ: {level}")
    return AppConfig(
        db=db,
        log_level=level,
        log_dir=Path(environ.get("TW_LOG_DIR", "logs")),
        current_user_id=environ.get("TW_CURRENT_USER_ID") or None,
    )
