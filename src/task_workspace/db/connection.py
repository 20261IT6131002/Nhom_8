"""Truy cập MySQL — chủ sở hữu: TV-01 (DB-05, hạng mục kỹ thuật kèm theo).

Đây là HỢP ĐỒNG (interface) để TV-04/TV-05 viết repository song song. Phần thân do TV-01 hiện thực;
chữ ký phương thức không được đổi nếu chưa báo nhóm.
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

        rows = db.fetch_all("SELECT ... WHERE database_id = %s", (database_id,))

    Mọi `mysql.connector.Error` phải được bọc thành `task_workspace.exceptions.DatabaseError`
    (lỗi 1062 duplicate entry → `DuplicateError`). Khoá chính là UUID (`CHAR(36)`) sinh ở Python bằng `uuid.uuid4()`.
    """

    def __init__(self, config: DatabaseConfig) -> None:
        self._config = config
        # TODO(DB-05): khởi tạo MySQLConnectionPool (lazy), charset utf8mb4, time_zone cố định +07:00.

    def ping(self) -> bool:
        """True nếu kết nối được MySQL (health check)."""
        raise NotImplementedError("DB-05")

    def close(self) -> None:
        raise NotImplementedError("DB-05")

    @contextmanager
    def connection(self) -> Iterator[Any]:
        """Mượn connection từ pool và tự trả lại."""
        raise NotImplementedError("DB-05")
        yield  # pragma: no cover

    @contextmanager
    def transaction(self) -> Iterator[Any]:
        """Trả về cursor(dictionary=True); commit khi thoát bình thường, rollback khi có exception."""
        raise NotImplementedError("DB-05")
        yield  # pragma: no cover

    def fetch_one(self, sql: str, params: Params = None) -> Row | None:
        raise NotImplementedError("DB-05")

    def fetch_all(self, sql: str, params: Params = None) -> list[Row]:
        raise NotImplementedError("DB-05")

    def execute(self, sql: str, params: Params = None) -> int:
        """Chạy INSERT/UPDATE/DELETE trong transaction riêng; trả về rowcount."""
        raise NotImplementedError("DB-05")
