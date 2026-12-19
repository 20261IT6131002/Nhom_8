"""Điểm vào: `python -m task_workspace` (hoặc `python main.py` ở thư mục gốc)."""

from __future__ import annotations

import logging
import sys

from .bootstrap import build_container
from .config import load_config
from .exceptions import ConfigError
from .logging_setup import setup_logging


def main() -> int:
    try:
        config = load_config()
    except ConfigError as exc:
        print(f"Lỗi cấu hình: {exc}", file=sys.stderr)
        return 2

    setup_logging(config.log_level, config.log_dir)
    logging.getLogger(__name__).info("Khởi động ứng dụng")

    from .ui.app import TaskWorkspaceApp  # import muộn: test/CLI không cần Tk

    app = TaskWorkspaceApp(build_container(config))
    app.start()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
