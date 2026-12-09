"""Sinh định danh. Khoá chính của schema là UUID v4 dạng `CHAR(36)`."""

from __future__ import annotations

import uuid


def new_id() -> str:
    return str(uuid.uuid4())
