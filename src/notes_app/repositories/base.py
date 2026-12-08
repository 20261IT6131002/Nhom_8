from __future__ import annotations

from ..db import Database


class BaseRepository:
    """Lớp cha của mọi repository. TV-01 bổ sung tiện ích dùng chung ở nhiệm vụ DB-04
    (vd. `_in_clause(ids)`, ánh xạ lỗi, `_now()`)."""

    def __init__(self, db: Database) -> None:
        self._db = db
