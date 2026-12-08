---
title: [DB-02] Tạo dữ liệu mẫu (seed) và truy vấn kiểm định
labels: owner:tv-01, area:database, type:feature, priority:medium
milestone: M2 - Tính năng lõi
---

**Người phụ trách:** TV-01 · **Ước lượng:** 1,5 ngày

## Bối cảnh
Cả nhóm cần dữ liệu thật để làm UI, phân trang, tìm kiếm và demo. Dữ liệu phải phản ánh các trường hợp biên
(tiếng Việt có dấu, ghi chú dài, tiêu đề rỗng, ghi chú trong thùng rác...).

## Công việc
- [ ] Viết `scripts/seed.py` (hoặc `sql/seed/seed_sample.sql`) tạo: 3 user (mật khẩu băm bằng `utils.security.hash_password`), 5–8 sổ tay/user, 15–20 thẻ/user, **≥ 300 ghi chú** trải trên 6 tháng, ~10% ghim, ~10% lưu trữ, ~5% trong thùng rác (một vài cái quá 30 ngày).
- [ ] Nội dung đa dạng: tiếng Việt có dấu, emoji, ghi chú rất dài (~50.000 ký tự), tiêu đề rỗng, ký tự đặc biệt (`'`, `"`, `%`, `\`, `<script>`), nhiều dòng.
- [ ] Gán thẻ ngẫu nhiên (0–4 thẻ/ghi chú), tạo vài `note_versions` cho một số ghi chú.
- [ ] Script **idempotent** và có cờ `--reset` (xoá dữ liệu mẫu rồi tạo lại); từ chối chạy `--reset` nếu tên DB không chứa `test` hoặc `dev` trừ khi có `--force`.
- [ ] Viết `sql/verify_queries.sql`: đếm theo bảng, ghi chú mồ côi, kiểm tra `note_tags` chéo user (phải bằng 0).
- [ ] Ghi tài khoản demo vào `docs/database.md` (username + mật khẩu demo — chỉ dùng cho dữ liệu mẫu).

## Tiêu chí hoàn thành
- [ ] Chạy lại script nhiều lần không lỗi, không nhân đôi dữ liệu.
- [ ] `verify_queries.sql` cho kết quả đúng như kỳ vọng được ghi trong file.
- [ ] Thống kê số bản ghi ghi trong README của thư mục `sql/seed/`.

## Phụ thuộc
DB-01 (schema), AUTH-02 (hàm băm mật khẩu — có thể dùng tạm hash cố định rồi thay sau).
