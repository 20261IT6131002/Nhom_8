---
title: [DB-03] Module kết nối MySQL: connection pool, transaction, bọc lỗi
labels: owner:tv-01, area:database, type:feature, priority:high
milestone: M1 - Nền tảng
---

**Người phụ trách:** TV-01 · **Ước lượng:** 2 ngày · **Chặn:** mọi integration test và chạy thật

## Bối cảnh
`src/notes_app/db/connection.py` hiện chỉ có **interface** (`NotImplementedError("DB-03")`). Cả nhóm đã viết repository
dựa trên chữ ký này nên **không đổi chữ ký** nếu chưa báo nhóm. Ưu tiên làm xong trong 3 ngày đầu.

## Công việc
- [ ] Hiện thực `Database` bằng `mysql.connector.pooling.MySQLConnectionPool` (khởi tạo **lười** ở lần dùng đầu — `build_container()` không được chạm MySQL).
- [ ] `connection()`: context manager mượn/trả connection; `transaction()`: trả `cursor(dictionary=True)`, commit khi thành công, rollback khi có exception (rồi ném lại).
- [ ] `fetch_one`, `fetch_all`, `execute` (trả `lastrowid`/`rowcount`), `ping`, `close`.
- [ ] Thiết lập mỗi connection: `charset=utf8mb4`, `collation=utf8mb4_0900_ai_ci`, `time_zone` cố định (khuyến nghị lưu UTC, chuyển múi giờ ở UI), `autocommit=False`.
- [ ] Bọc lỗi: `mysql.connector.Error` → `DatabaseError` (thông báo thân thiện, log chi tiết); errno 1062 → `DuplicateError`; lỗi mất kết nối → thử lại tối đa 2 lần (dùng/viết decorator `@retry` phối hợp APP-04).
- [ ] Không bao giờ log mật khẩu DB hoặc giá trị tham số nhạy cảm.
- [ ] Unit test với `unittest.mock` (không cần MySQL) + integration test (đánh dấu `@pytest.mark.integration`): commit, rollback, duplicate, pool cạn.

## Tiêu chí hoàn thành
- [ ] `python -c "from notes_app.bootstrap import build_container ..."` không kết nối MySQL; `db.ping()` trả `True/False` đúng.
- [ ] Test rollback chứng minh: lỗi giữa chừng không để lại dữ liệu nửa vời.
- [ ] Không rò rỉ connection: sau 100 vòng `with db.connection()` pool vẫn dùng được.
- [ ] Chữ ký trong `db/connection.py` giữ nguyên (hoặc đã thông báo + cập nhật mọi nơi dùng).

## Phụ thuộc
DB-01 (để chạy integration test).

## Gợi ý kỹ thuật
Dùng `contextlib.contextmanager`; `try/except/else/finally` rõ ràng để luôn trả connection về pool.
