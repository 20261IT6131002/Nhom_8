"""Truy cập MySQL — chủ sở hữu: TV-01 (nhiệm vụ DB-03).

Đây là HỢP ĐỒNG (interface) để các thành viên khác viết repository song song.
Phần thân sẽ được TV-01 hiện thực; chữ ký phương thức không được đổi nếu chưa báo nhóm.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Any

from ..config import DatabaseConfig

Params = Sequence[Any] | dict[str, Any] | None
Row = dict[str, Any]


class Database:
    """Bọc connection pool của mysql-connector-python.

    Cách dùng mong muốn (repository):

        with db.transaction() as cur:          # tự commit / rollback
            cur.execute("INSERT ...", params)
            new_id = cur.lastrowid

        rows = db.fetch_all("SELECT ... WHERE user_id = %s", (user_id,))

    Mọi `mysql.connector.Error` phải được bọc thành `notes_app.exceptions.DatabaseError`
    (lỗi 1062 duplicate entry → `DuplicateError`).
    """

    def __init__(self, config: DatabaseConfig) -> None:
        self._config = config
        # TODO(DB-03): khởi tạo MySQLConnectionPool (lazy), charset utf8mb4, time_zone cố định.

    # ---- vòng đời ----
    def ping(self) -> bool:
        """True nếu kết nối được MySQL (dùng cho màn hình khởi động/health check)."""
        raise NotImplementedError("DB-03")

    def close(self) -> None:
        raise NotImplementedError("DB-03")

    # ---- context managers ----
    @contextmanager
    def connection(self) -> Iterator[Any]:
        """Mượn connection từ pool và tự trả lại."""
        raise NotImplementedError("DB-03")
        yield  # pragma: no cover

    @contextmanager
    def transaction(self) -> Iterator[Any]:
        """Trả về cursor(dictionary=True); commit khi thoát bình thường, rollback khi có exception."""
        raise NotImplementedError("DB-03")
        yield  # pragma: no cover

    # ---- tiện ích truy vấn đơn giản (tự mở/đóng connection) ----
    def fetch_one(self, sql: str, params: Params = None) -> Row | None:
        raise NotImplementedError("DB-03")

    def fetch_all(self, sql: str, params: Params = None) -> list[Row]:
        raise NotImplementedError("DB-03")

    def execute(self, sql: str, params: Params = None) -> int:
        """Chạy INSERT/UPDATE/DELETE trong transaction riêng; trả về lastrowid (INSERT) hoặc rowcount."""
        raise NotImplementedError("DB-03")
