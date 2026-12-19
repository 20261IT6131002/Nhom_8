"""Truy cập MySQL"""

from __future__ import annotations

import logging
import threading
import uuid
from collections.abc import Iterator, Sequence
from contextlib import contextmanager, suppress
from typing import Any

import mysql.connector
from mysql.connector import errorcode, pooling

from ..config import DatabaseConfig
from ..exceptions import DatabaseError, DuplicateError

Params = Sequence[Any] | dict[str, Any] | None
Row = dict[str, Any]

SESSION_CHARSET = "utf8mb4"
SESSION_TIME_ZONE = "+07:00"

logger = logging.getLogger(__name__)


def _wrap_mysql_error(exc: mysql.connector.Error) -> DatabaseError | DuplicateError:
    """Chuyển `mysql.connector.Error` sang ngoại lệ nghiệp vụ dùng chung."""
    errno = getattr(exc, "errno", None)
    msg = getattr(exc, "msg", None) or str(exc)
    if errno == errorcode.ER_DUP_ENTRY:
        return DuplicateError(f"Dữ liệu bị trùng lặp: {msg}")
    return DatabaseError(f"Lỗi cơ sở dữ liệu MySQL: {msg}")


def _ensure_session_timezone(conn: Any) -> None:
    """Đảm bảo múi giờ phiên luôn là `+07:00` kể cả khi mượn lại connection sau `reset_session`."""
    raw_conn = getattr(conn, "_cnx", conn)
    cmd_query = getattr(raw_conn, "cmd_query", None)
    if callable(cmd_query):
        cmd_query(f"SET @@session.time_zone = '{SESSION_TIME_ZONE}'")


def _execute_cursor(cur: Any, sql: str, params: Params = None) -> None:
    if params is None:
        cur.execute(sql)
    else:
        cur.execute(sql, params)


def _open_dict_cursor(conn: Any) -> Any:
    """Mở cursor trả dict; bật buffered=True để tránh lỗi 'Unread result found' khi fetch_one."""
    try:
        return conn.cursor(dictionary=True, buffered=True)
    except TypeError:
        return conn.cursor(dictionary=True)


def _close_quietly(cur: Any) -> None:
    with suppress(mysql.connector.Error):
        cur.close()


class Database:
    """Bọc connection pool của mysql-connector-python."""

    def __init__(self, config: DatabaseConfig) -> None:
        self._config = config
        self._pool: pooling.MySQLConnectionPool | None = None
        self._lock = threading.Lock()
        self._pool_name = f"tw_{uuid.uuid4().hex[:12]}"

    def _get_pool(self) -> pooling.MySQLConnectionPool:
        """Khởi tạo lười `MySQLConnectionPool` (thread-safe, chỉ kết nối khi thật sự cần)."""
        if self._pool is not None:
            return self._pool
        with self._lock:
            if self._pool is None:
                try:
                    self._pool = pooling.MySQLConnectionPool(
                        pool_name=self._pool_name,
                        pool_size=self._config.pool_size,
                        pool_reset_session=True,
                        host=self._config.host,
                        port=self._config.port,
                        user=self._config.user,
                        password=self._config.password,
                        database=self._config.database,
                        charset=SESSION_CHARSET,
                        time_zone=SESSION_TIME_ZONE,
                        autocommit=False,
                    )
                    logger.debug(
                        "Đã khởi tạo MySQLConnectionPool %s (%s:%s/%s, size=%s)",
                        self._pool_name,
                        self._config.host,
                        self._config.port,
                        self._config.database,
                        self._config.pool_size,
                    )
                except mysql.connector.Error as exc:
                    raise _wrap_mysql_error(exc) from exc
            return self._pool

    def ping(self) -> bool:
        """True nếu kết nối được MySQL (health check)."""
        try:
            with self.connection() as conn:
                cur = _open_dict_cursor(conn)
                try:
                    cur.execute("SELECT 1 AS ok")
                    row = cur.fetchone()
                    return bool(row)
                finally:
                    _close_quietly(cur)
        except (DatabaseError, DuplicateError, mysql.connector.Error) as exc:
            logger.warning("Kiểm tra kết nối MySQL thất bại: %s", exc)
            return False

    def close(self) -> None:
        """Đóng toàn bộ kết nối đang rảnh trong pool và giải phóng pool (gọi lại nhiều lần vẫn an toàn)."""
        with self._lock:
            pool = self._pool
            self._pool = None
        if pool is None:
            return
        remove_fn = getattr(pool, "_remove_connections", None)
        if callable(remove_fn):
            try:
                remove_fn()
            except mysql.connector.Error as exc:
                logger.warning("Lỗi khi đóng các kết nối trong pool %s: %s", self._pool_name, exc)

    @contextmanager
    def connection(self) -> Iterator[Any]:
        """Mượn connection từ pool và tự trả lại."""
        conn: Any = None
        try:
            pool = self._get_pool()
            conn = pool.get_connection()
            _ensure_session_timezone(conn)
        except mysql.connector.Error as exc:
            if conn is not None:
                with suppress(mysql.connector.Error):
                    conn.close()
            raise _wrap_mysql_error(exc) from exc

        try:
            yield conn
        except mysql.connector.Error as exc:
            raise _wrap_mysql_error(exc) from exc
        finally:
            try:
                conn.close()
            except mysql.connector.Error as exc:
                logger.warning("Không thể trả kết nối về pool: %s", exc)

    @contextmanager
    def transaction(self) -> Iterator[Any]:
        """Trả về cursor(dictionary=True); commit khi thoát bình thường, rollback khi có exception."""
        with self.connection() as conn:
            cur = _open_dict_cursor(conn)
            try:
                yield cur
                conn.commit()
            except mysql.connector.Error as exc:
                try:
                    conn.rollback()
                except mysql.connector.Error as rb_exc:
                    logger.warning("Rollback giao dịch thất bại: %s", rb_exc)
                raise _wrap_mysql_error(exc) from exc
            except BaseException:
                try:
                    conn.rollback()
                except mysql.connector.Error as rb_exc:
                    logger.warning("Rollback giao dịch thất bại: %s", rb_exc)
                raise
            finally:
                _close_quietly(cur)

    def fetch_one(self, sql: str, params: Params = None) -> Row | None:
        """Chạy truy vấn SELECT và trả về bản ghi đầu tiên dạng dict (hoặc None)."""
        with self.connection() as conn:
            cur = _open_dict_cursor(conn)
            try:
                _execute_cursor(cur, sql, params)
                row = cur.fetchone()
                return dict(row) if row is not None else None
            finally:
                _close_quietly(cur)

    def fetch_all(self, sql: str, params: Params = None) -> list[Row]:
        """Chạy truy vấn SELECT và trả về toàn bộ danh sách bản ghi dạng dict."""
        with self.connection() as conn:
            cur = _open_dict_cursor(conn)
            try:
                _execute_cursor(cur, sql, params)
                return [dict(row) for row in cur.fetchall()]
            finally:
                _close_quietly(cur)

    def execute(self, sql: str, params: Params = None) -> int:
        """Chạy INSERT/UPDATE/DELETE trong transaction riêng; trả về rowcount."""
        with self.transaction() as cur:
            _execute_cursor(cur, sql, params)
            return int(cur.rowcount)
