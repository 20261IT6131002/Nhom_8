---
title: [ORG-01] Sổ tay (Notebook): repository + service
labels: owner:tv-04, area:organization, type:feature, priority:high
milestone: M1 - Nền tảng
---

**Người phụ trách:** TV-04 (Organization & Search) · **Ước lượng:** 2 ngày

## Công việc
- [ ] `NotebookRepository`: `insert` (trùng tên trong cùng user → `DuplicateError`), `get_by_id`, `list_all(with_counts)` (đếm ghi chú chưa xoá/chưa lưu trữ bằng `LEFT JOIN ... GROUP BY`, sắp theo `sort_order`, `name`), `update`, `delete`.
- [ ] `NotebookService`: chuẩn hoá tên (strip, gộp khoảng trắng thừa, 1–100 ký tự), `validate_hex_color`, đổi tên, xoá (ghi chú trong đó **về Inbox**, không bị xoá — dựa vào FK `ON DELETE SET NULL`, có test chứng minh).
- [ ] (Tuỳ chọn) đổi thứ tự sổ tay (`sort_order`).
- [ ] Mọi truy vấn lọc `user_id`; user B không đụng được sổ tay của user A.
- [ ] Unit test (mock/fake) + integration test.

## Tiêu chí hoàn thành
- [ ] Không còn `NotImplementedError("ORG-01")`; coverage `notebook_service.py` ≥ 85%.
- [ ] Test: tạo trùng tên khác hoa/thường bị từ chối; xoá sổ tay giữ nguyên số ghi chú; `note_count` đúng.

## Phụ thuộc
DB-01; DB-03 cho integration test; NOTE-01 cho kiểm thử "xoá sổ tay → ghi chú về Inbox".
