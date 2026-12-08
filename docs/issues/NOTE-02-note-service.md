---
title: [NOTE-02] NoteService: quy tắc nghiệp vụ, thùng rác, ghim, lưu trữ
labels: owner:tv-03, area:notes, type:feature, priority:high
milestone: M2 - Tính năng lõi
---

**Người phụ trách:** TV-03 · **Ước lượng:** 2 ngày

## Bối cảnh
`NoteService` là cửa duy nhất UI dùng để thao tác ghi chú. Mọi hàm bắt đầu bằng `user = session.require_user()`.

## Công việc
- [ ] `create_note`: chuẩn hoá (strip tiêu đề, giới hạn 255 ký tự, nội dung ≤ 1.000.000 ký tự), kiểm tra `notebook_id`/`tag_ids` thuộc về user, `validate_hex_color(color)`.
- [ ] `get_note`, `update_note` (chỉ nhận các khoá được phép; khoá lạ → `ValidationError`), `list_notes`.
- [ ] `set_pinned`, `set_archived` (idempotent), `move_to_trash`, `restore`, `delete_forever` (chỉ cho ghi chú **đã ở thùng rác**), `empty_trash`, `purge_expired_trash` (quá `TRASH_RETENTION_DAYS`).
- [ ] Ghi chú ở thùng rác không được sửa nội dung (muốn sửa phải khôi phục trước) → `ValidationError`.
- [ ] Chỉ ghi `note_versions` khi `title`/`content` **thực sự đổi** (phối hợp NOTE-05; tạm thời có thể để TODO).
- [ ] Tất cả thay đổi nhiều bước (cập nhật + thẻ + version) nằm trong **một transaction**.
- [ ] Unit test bằng fake `NoteRepository`/`TagRepository`/`SessionManager`: chưa đăng nhập, ghi chú của người khác, sổ tay/thẻ không thuộc user, thùng rác, hết hạn thùng rác (thời gian tiêm vào được).

## Tiêu chí hoàn thành
- [ ] Coverage `note_service.py` ≥ 85%.
- [ ] Không có chỗ nào ở UI phải biết cột DB; mọi lỗi nghiệp vụ là `NotesAppError`.
- [ ] Không còn `NotImplementedError("NOTE-02")`.

## Phụ thuộc
NOTE-01 (dùng fake để làm trước), AUTH-02 (`SessionManager` đã có sẵn trong khung).
