---
title: [DB-04] Migration runner và BaseRepository dùng chung
labels: owner:tv-01, area:database, type:feature, priority:high
milestone: M1 - Nền tảng
---

**Người phụ trách:** TV-01 · **Ước lượng:** 1,5 ngày

## Bối cảnh
Cả nhóm sẽ thêm cột/bảng trong quá trình làm; cần cách áp dụng thay đổi schema có kiểm soát và thống nhất giữa các máy.
`BaseRepository` gom tiện ích chung để các repository của TV-02/03/04 không lặp code.

## Công việc
- [ ] Hiện thực `db/migrations.py`: tự tạo bảng `schema_migrations(version, description, applied_at)`, đọc `sql/migrations/NNN_*.sql`, chạy các file chưa áp dụng theo thứ tự, mỗi file trong một transaction nếu có thể (lưu ý DDL của MySQL tự commit → ghi nhận phiên bản **sau** khi chạy thành công và báo lỗi rõ ràng nếu dở dang).
- [ ] Tách file SQL thành từng câu lệnh an toàn (không cắt nhầm `;` trong chuỗi/comment) — có test.
- [ ] CLI: `python -m notes_app.db.migrations [status|up]` (in phiên bản hiện tại / danh sách còn chờ / áp dụng).
- [ ] `BaseRepository` bổ sung: `_in_clause(ids) -> (placeholders, params)` (chống IN rỗng), `_page(limit, page)`, `_like_escape(text)` (escape `%`, `_`, `\`).
- [ ] Cập nhật README: lệnh khởi tạo DB bằng một dòng.

## Tiêu chí hoàn thành
- [ ] Trên DB trống: `up` tạo đủ bảng; chạy lại `up` không làm gì; `status` đúng.
- [ ] Thêm file `002_test.sql` thử → chạy được; không sửa file đã áp dụng (phát hiện checksum đổi thì cảnh báo).
- [ ] Unit test cho tách câu lệnh và `_in_clause`/`_like_escape` ≥ 90% dòng.

## Phụ thuộc
DB-03.
