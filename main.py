"""Tiện ích chạy nhanh từ thư mục gốc mà không cần `pip install -e .`."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from task_workspace.__main__ import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
