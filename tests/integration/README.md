# Integration test (cần MySQL thật)

- Dùng DB riêng `notes_app_test_db`, **không** dùng DB làm việc hằng ngày.
- Đặt `NOTES_TEST_DB_HOST/PORT/USER/PASSWORD/NAME`; thiếu `NOTES_TEST_DB_HOST` thì test tự bỏ qua (fixture `test_db_config`).
- Gắn `@pytest.mark.integration`. Mỗi test dọn dữ liệu của mình (hoặc chạy trong transaction rồi rollback).
- Fixture dựng schema từ `sql/migrations` do TV-01 cung cấp ở nhiệm vụ DB-04/APP-05.
