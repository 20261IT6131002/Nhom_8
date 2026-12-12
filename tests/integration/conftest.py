from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Any

import mysql.connector
import pytest
from mysql.connector import pooling

from task_workspace.config import DatabaseConfig
from task_workspace.db import Database
from task_workspace.exceptions import DatabaseError, DuplicateError


class MySQLTestDatabase:
    """Test-only MySQL pool matching `Database` while DB-05 is still a stub."""

    def __init__(self, config: DatabaseConfig) -> None:
        self._config = config
        self._pool: pooling.MySQLConnectionPool | None = None

    def _get_pool(self) -> pooling.MySQLConnectionPool:
        if self._pool is None:
            self._pool = pooling.MySQLConnectionPool(
                pool_name="tw_test_pool",
                pool_size=max(self._config.pool_size, 12),
                host=self._config.host,
                port=self._config.port,
                user=self._config.user,
                password=self._config.password,
                database=self._config.database,
                charset="utf8mb4",
                use_unicode=True,
                autocommit=True,
            )
        return self._pool

    @staticmethod
    def _wrap_error(exc: mysql.connector.Error) -> DatabaseError:
        if getattr(exc, "errno", None) == 1062:
            return DuplicateError("Bản ghi đã tồn tại.")
        return DatabaseError(str(exc))

    def ping(self) -> bool:
        with self.connection() as conn:
            conn.ping(reconnect=True)
        return True

    def close(self) -> None:
        self._pool = None

    @contextmanager
    def connection(self) -> Iterator[Any]:
        try:
            conn = self._get_pool().get_connection()
        except mysql.connector.Error as exc:
            raise self._wrap_error(exc) from exc
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def transaction(self) -> Iterator[Any]:
        with self.connection() as conn:
            conn.start_transaction()
            cursor = conn.cursor(dictionary=True)
            try:
                yield cursor
            except mysql.connector.Error as exc:
                conn.rollback()
                raise self._wrap_error(exc) from exc
            except Exception:
                conn.rollback()
                raise
            else:
                conn.commit()
            finally:
                cursor.close()

    def fetch_one(self, sql: str, params: Sequence[Any] | dict[str, Any] | None = None) -> dict[str, Any] | None:
        with self.connection() as conn:
            cursor = conn.cursor(dictionary=True)
            try:
                cursor.execute(sql, params or ())
                return cursor.fetchone()
            except mysql.connector.Error as exc:
                raise self._wrap_error(exc) from exc
            finally:
                cursor.close()

    def fetch_all(self, sql: str, params: Sequence[Any] | dict[str, Any] | None = None) -> list[dict[str, Any]]:
        with self.connection() as conn:
            cursor = conn.cursor(dictionary=True)
            try:
                cursor.execute(sql, params or ())
                return list(cursor.fetchall())
            except mysql.connector.Error as exc:
                raise self._wrap_error(exc) from exc
            finally:
                cursor.close()

    def execute(self, sql: str, params: Sequence[Any] | dict[str, Any] | None = None) -> int:
        with self.transaction() as cursor:
            cursor.execute(sql, params or ())
            return int(cursor.rowcount)


@pytest.fixture
def mysql_db(test_db_config: DatabaseConfig) -> Iterator[Any]:
    db: Any = Database(test_db_config)
    try:
        db.ping()
    except NotImplementedError:
        db = MySQLTestDatabase(test_db_config)
        db.ping()
    try:
        yield db
    finally:
        db.close()
