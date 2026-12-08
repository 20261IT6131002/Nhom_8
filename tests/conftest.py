from __future__ import annotations

import os

import pytest

from notes_app.config import DatabaseConfig


@pytest.fixture
def test_db_config() -> DatabaseConfig:
    """Cấu hình MySQL dành riêng cho integration test (KHÔNG dùng DB thật của bạn!).

    Đặt NOTES_TEST_DB_HOST / _PORT / _USER / _PASSWORD / _NAME; thiếu HOST → test tự bỏ qua.
    """
    host = os.environ.get("NOTES_TEST_DB_HOST")
    if not host:
        pytest.skip("Chưa đặt NOTES_TEST_DB_HOST — bỏ qua integration test")
    return DatabaseConfig(
        host=host,
        port=int(os.environ.get("NOTES_TEST_DB_PORT", "3306")),
        user=os.environ.get("NOTES_TEST_DB_USER", "root"),
        password=os.environ.get("NOTES_TEST_DB_PASSWORD", ""),
        database=os.environ.get("NOTES_TEST_DB_NAME", "notes_app_test_db"),
        pool_size=2,
    )
