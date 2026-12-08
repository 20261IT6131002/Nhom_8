---
title: [ORG-02] Thẻ (Tag): repository + service, gộp thẻ
labels: owner:tv-04, area:organization, type:feature, priority:high
milestone: M2 - Tính năng lõi
---

**Người phụ trách:** TV-04 · **Ước lượng:** 2 ngày

## Công việc
- [ ] `TagRepository`: `insert`, `get_by_id`, `get_by_name`, `list_all(with_counts)`, `rename`, `delete`, `merge(source, target)`.
- [ ] `merge` trong **một transaction**: chuyển liên kết `note_tags` sang thẻ đích, **bỏ qua liên kết sẽ trùng** (dùng `INSERT IGNORE`/`ON DUPLICATE KEY`), rồi xoá thẻ nguồn.
- [ ] `TagService.get_or_create(name)`: chuẩn hoá (strip, bỏ `#` đầu, thu gọn khoảng trắng, 1–50 ký tự; so sánh không phân biệt hoa/thường/dấu nhờ collation); tạo mới nếu chưa có — xử lý được **race** hai lần tạo cùng lúc (bắt `DuplicateError` rồi tra lại).
- [ ] `rename_tag` (đổi sang tên đã có → gợi ý gộp bằng lỗi rõ ràng), `delete_tag`, `merge_tags`; `merge_tags` chặn gộp thẻ vào chính nó.
- [ ] Cách ly theo `user_id`; test thẻ cùng tên ở 2 user khác nhau là hai thẻ độc lập.
- [ ] Unit test + integration test.

## Tiêu chí hoàn thành
- [ ] Không còn `NotImplementedError("ORG-02")`; coverage `tag_service.py` ≥ 85%.
- [ ] Test gộp thẻ khi một ghi chú đang có cả hai thẻ: kết quả còn đúng 1 liên kết.

## Phụ thuộc
DB-01, DB-03, NOTE-01 (để kiểm thử liên kết với ghi chú).
