---
title: [NOTE-03] Widget danh sách ghi chú (NoteList)
labels: owner:tv-03, area:ui, type:feature, priority:high
milestone: M2 - Tính năng lõi
---

**Người phụ trách:** TV-03 · **Ước lượng:** 2,5 ngày

## Bối cảnh
Thay `PlaceholderFrame` trong `ui/widgets/note_list.py` bằng danh sách thật ở cột giữa của `MainView`.
Giao tiếp **chỉ qua EventBus** (xem `ui/events.py`).

## Công việc
- [ ] Hiển thị mỗi ghi chú: tiêu đề (`display_title`), 1–2 dòng trích nội dung, thẻ, ngày sửa tương đối ("2 giờ trước"), biểu tượng ghim, dải màu theo `color`. Dùng `ttk.Treeview` hoặc `Canvas` + frame cuộn — chọn và nêu lý do trong PR.
- [ ] Nạp dữ liệu qua `services.notes.list_notes(query)` khi nhận `FILTER_CHANGED`, `NOTES_CHANGED`, `NOTE_SAVED`; **phân trang** ("Tải thêm" hoặc cuộn tới cuối), không nạp hết.
- [ ] Click chọn → `publish(NOTE_SELECTED, note_id=...)`; giữ lựa chọn khi danh sách nạp lại.
- [ ] Menu chuột phải + phím tắt: Ghim/Bỏ ghim, Lưu trữ, Chuyển vào sổ tay…, Xoá (vào thùng rác); ở chế độ Thùng rác: Khôi phục, Xoá vĩnh viễn, Dọn thùng rác. **Xác nhận** trước khi xoá vĩnh viễn.
- [ ] Nút "＋ Ghi chú mới" (Ctrl+N) → `create_note()` rồi chọn nó.
- [ ] Trạng thái rỗng thân thiện ("Chưa có ghi chú nào") và trạng thái đang tải; lỗi service hiển thị trên thanh trạng thái, không văng traceback.
- [ ] Tải dữ liệu không làm đơ UI với danh sách lớn (nạp theo trang, cập nhật widget theo lô nhỏ).

## Tiêu chí hoàn thành
- [ ] Với dữ liệu seed ≥ 300 ghi chú, cuộn mượt, ghim luôn ở đầu, đổi bộ lọc ở Sidebar/SearchBar cập nhật danh sách đúng.
- [ ] Sửa ghi chú ở editor → dòng tương ứng cập nhật mà không nạp lại cả danh sách.
- [ ] Kèm ảnh chụp/GIF ngắn và danh sách kiểm thử thủ công trong PR.

## Phụ thuộc
NOTE-02, APP-01. Có thể làm trước với dữ liệu giả (fake service) rồi nối thật.
