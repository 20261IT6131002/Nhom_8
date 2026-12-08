---
title: [AUTH-01] UserRepository: truy vấn người dùng và theo dõi đăng nhập sai
labels: owner:tv-02, area:auth, type:feature, priority:high
milestone: M1 - Nền tảng
---

**Người phụ trách:** TV-02 (Auth & Account) · **Ước lượng:** 1 ngày

## Bối cảnh
Hiện thực `repositories/user_repository.py` (đang `NotImplementedError("AUTH-01")`). Repository chỉ chứa SQL,
không băm mật khẩu, không quyết định khoá tài khoản (đó là việc của `AuthService`).

## Công việc
- [ ] `insert(...)`: INSERT tham số hoá, trả `User` đầy đủ; trùng username/email → `DuplicateError` (thông báo nói rõ trường nào trùng).
- [ ] `get_by_id`, `get_by_username_or_email` (một truy vấn, không phân biệt hoa/thường nhờ collation).
- [ ] `update_profile`, `update_password_hash`.
- [ ] `record_failed_login(user_id, locked_until)` (tăng bộ đếm **nguyên tử** bằng `SET n = n + 1`, trả giá trị mới) và `record_successful_login` (reset + `last_login_at`).
- [ ] Dùng `User.from_row`; không `SELECT *` ở chỗ không cần `password_hash`.
- [ ] Unit test với `Database` giả (mock) + integration test (`@pytest.mark.integration`).

## Tiêu chí hoàn thành
- [ ] Tất cả phương thức có test; không có SQL nối chuỗi.
- [ ] Hai lần `insert` cùng email khác hoa/thường → `DuplicateError`.
- [ ] Không thay đổi chữ ký public (nếu cần thêm hàm, thêm chứ không đổi).

## Phụ thuộc
DB-01 (schema, đã có bản nháp), DB-03 (chỉ để chạy integration test).
