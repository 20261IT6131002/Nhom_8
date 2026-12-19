from __future__ import annotations

from ..db import Database


class BaseRepository:
    """Lớp cha của mọi repository: chỉ chứa SQL tham số hoá, không chứa quy tắc nghiệp vụ."""

    def __init__(self, db: Database) -> None:
        self._db = db
