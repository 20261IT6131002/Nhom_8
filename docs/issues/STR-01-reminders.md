---
title: [STR-01] (Mở rộng) Nhắc nhở theo thời gian cho ghi chú
labels: owner:tv-03, area:notes, type:feature, priority:low
milestone: Stretch - Mở rộng
---

**Người phụ trách:** TV-03 · **Chỉ làm khi M1–M3 đã ổn** · **Ước lượng:** 3 ngày

## Công việc
- [ ] Migration `00X_reminders.sql`: bảng `note_reminders(id, note_id, remind_at, is_done, created_at)` + chỉ mục `(is_done, remind_at)`.
- [ ] `NoteRepository`/`NoteService`: đặt/sửa/xoá nhắc nhở, lấy các nhắc nhở đến hạn của user hiện tại.
- [ ] Bộ lập lịch nền (`threading.Timer`/vòng lặp `Event.wait`) kiểm tra mỗi 30 giây, đẩy kết quả về UI bằng `after`; hiển thị thông báo (`Toplevel` nhỏ hoặc `messagebox`) kèm nút "Mở ghi chú"/"Nhắc lại sau 10 phút"/"Xong".
- [ ] UI: chọn ngày giờ trong editor (Spinbox/Combobox, không cần thư viện ngoài), biểu tượng chuông trong NoteList, mục "Sắp đến hạn" ở Sidebar.
- [ ] Test: logic tìm nhắc nhở đến hạn với đồng hồ tiêm vào; múi giờ nhất quán với UTC trong DB.

## Tiêu chí hoàn thành
- [ ] Đặt nhắc nhở sau 1 phút → thông báo hiện đúng hạn, không làm đơ UI, dừng sạch khi thoát ứng dụng.
- [ ] Migration mới không sửa file cũ; có test.

## Phụ thuộc
NOTE-04, NOTE-05, DB-04.
