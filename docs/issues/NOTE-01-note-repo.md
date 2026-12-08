---
title: [NOTE-01] NoteRepository: CRUD, trạng thái, thẻ và danh sách có phân trang
labels: owner:tv-03, area:notes, type:feature, priority:high
milestone: M1 - Nền tảng
---

**Người phụ trách:** TV-03 (Notes Core) · **Ước lượng:** 2,5 ngày · **Chặn:** NOTE-02, ORG-04

## Bối cảnh
`repositories/note_repository.py` hiện chỉ có chữ ký. Đây là repository lớn nhất; **mọi truy vấn lọc theo `user_id`**
để một tài khoản không bao giờ thấy ghi chú của tài khoản khác.

## Công việc
- [ ] `insert`, `get_by_id` (kèm `tags`, `include_trashed`), `update` (whitelist cột — **không** ghép tên cột từ đầu vào), `set_deleted_at`, `hard_delete`, `purge_trashed_before`.
- [ ] `replace_tags`: trong **một transaction** xoá các liên kết cũ, thêm mới; từ chối `tag_id` không thuộc `user_id` (ném `NotFoundError`).
- [ ] `search(user_id, NoteQuery) -> Page[Note]`: xây `WHERE` từ `NoteQuery` (sổ tay, `uncategorized_only`, thẻ ANY/ALL, ghim, lưu trữ, thùng rác, khoảng ngày tạo), `ORDER BY is_pinned DESC, <sort_by> <dir>` (chỉ cho phép giá trị trong `SortField`), `LIMIT/OFFSET`, và `total` bằng truy vấn đếm riêng.
- [ ] Tránh N+1: nạp thẻ của cả trang bằng **một** truy vấn `WHERE note_id IN (...)` (dùng `_in_clause` của DB-04).
- [ ] Phần `keyword` để TV-04 hoàn thiện ở ORG-04 (FULLTEXT); ở đây dùng `LIKE` đã escape làm bản tạm.
- [ ] Unit test với mock `Database` kiểm tra SQL/tham số được sinh ra; integration test với MySQL thật cho phân trang, ghim lên đầu, lọc thẻ ALL vs ANY, cách ly giữa 2 user.

## Tiêu chí hoàn thành
- [ ] 2 user khác nhau: user B không thể `get_by_id`/`update`/`delete` ghi chú của user A (test chứng minh).
- [ ] `search` trên 1.000 ghi chú seed trả trang đầu < 100 ms (ghi kết quả đo).
- [ ] Không có chuỗi SQL nào ghép trực tiếp dữ liệu người dùng.
- [ ] Không còn `NotImplementedError("NOTE-01")`.

## Phụ thuộc
DB-01, DB-03 (cho integration test), DB-04 (`_in_clause`).

## Gợi ý kỹ thuật
Viết một hàm riêng `_build_where(user_id, query) -> tuple[str, list]` để test độc lập.
