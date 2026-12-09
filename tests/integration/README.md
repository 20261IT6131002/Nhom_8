# Integration test (cần MySQL thật)

- Dùng DB riêng `task_workspace_test_db`, **không** dùng DB làm việc hằng ngày.
- Đặt `TW_TEST_DB_HOST/PORT/USER/PASSWORD/NAME`; thiếu `TW_TEST_DB_HOST` thì test tự bỏ qua (fixture `test_db_config`).
- Gắn `@pytest.mark.integration`. Dựng schema bằng `database/01_schema_mysql.sql`, nạp dữ liệu mẫu bằng
  `database/02_seed_data_mysql.sql` (TV-01 bàn giao). Mỗi test dọn dữ liệu của mình hoặc chạy trong transaction rồi rollback.
