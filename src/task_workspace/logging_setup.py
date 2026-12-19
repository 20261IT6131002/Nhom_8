"""Cấu hình logging: console + file xoay vòng."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"


def setup_logging(level: str = "INFO", log_dir: Path | str = "logs") -> None:
    """Gọi đúng một lần ở `__main__`. Idempotent: gọi lại không nhân đôi handler."""
    root = logging.getLogger()
    if getattr(root, "_task_workspace_configured", False):
        root.setLevel(level)
        return
    root.setLevel(level)
    formatter = logging.Formatter(_FORMAT)

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    root.addHandler(console)

    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(
        log_path / "task_workspace.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    root.addHandler(file_handler)
    root._task_workspace_configured = True  # type: ignore[attr-defined]
