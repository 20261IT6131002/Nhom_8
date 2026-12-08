---
title: [DB-01] Hoàn thiện schema MySQL và tài liệu ERD
labels: owner:tv-01, area:database, type:feature, priority:high
milestone: M1 - Nền tảng
---

**Người phụ trách:** TV-01 (Database Architect) · **Ước lượng:** 2 ngày · **Chặn:** mọi repository (đã có bản nháp để làm song song)

## Bối cảnh
Khung xương đã có bản nháp `sql/migrations/001_init.sql` (7 bảng: `users`, `notebooks`, `notes`, `tags`, `note_tags`,
`note_versions`, `user_settings`). Đây là **hợp đồng dữ liệu** của cả nhóm nên cần được rà soát kỹ, chốt sớm trong
tuần 1, sau đó chỉ thay đổi bằng migration mới.

## Công việc
- [ ] Rà soát từng bảng/cột/kiểu dữ liệu/độ dài với yêu cầu của 4 thành viên còn lại (họp 30 phút, ghi biên bản vào PR).
- [ ] Chạy thử `00_create_database.sql` + `001_init.sql` trên MySQL 8.0 sạch, sửa mọi lỗi cú pháp/tương thích.
- [ ] Bổ sung ràng buộc `CHECK` hợp lý (vd. `color` đúng dạng `#RRGGBB`, `CHAR_LENGTH(TRIM(name)) > 0`, `version_no > 0`).
- [ ] Kiểm tra chỉ mục bằng `EXPLAIN` cho 4 truy vấn: danh sách ghi chú theo user, theo sổ tay, theo thẻ, tìm FULLTEXT; ghi kết quả vào `docs/database.md`.
- [ ] Xác nhận hành vi khoá ngoại: xoá user → xoá sạch dữ liệu; xoá sổ tay → ghi chú về Inbox; xoá thẻ → gỡ khỏi ghi chú.
- [ ] Cập nhật sơ đồ ERD (Mermaid) trong `docs/database.md` cho khớp schema cuối cùng; thêm từ điển dữ liệu (bảng: tên cột, kiểu, ý nghĩa).
- [ ] Thông báo cả nhóm khi "đóng băng schema v1" (gắn tag `schema-v1` trên commit).

## Tiêu chí hoàn thành
- [ ] Chạy 2 file SQL trên MySQL 8.0 sạch: không lỗi, không cảnh báo.
- [ ] Tìm "ghi chu" khớp "Ghi chú" (kiểm chứng bằng một truy vấn mẫu trong PR).
- [ ] `docs/database.md` có ERD + từ điển dữ liệu + kết quả `EXPLAIN`.
- [ ] Được ít nhất 2 thành viên khác approve PR.

## Phụ thuộc
Không. Phối hợp với TV-03 (notes), TV-04 (notebooks/tags, FULLTEXT), TV-02 (users).

## Báo cáo
Viết mục "Thiết kế cơ sở dữ liệu" (ERD, chuẩn hoá 3NF, lý do chọn collation/chỉ mục).
