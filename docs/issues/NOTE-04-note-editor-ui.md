---
title: [NOTE-04] Widget soạn thảo ghi chú (NoteEditor)
labels: owner:tv-03, area:ui, type:feature, priority:high
milestone: M2 - Tính năng lõi
---

**Người phụ trách:** TV-03 · **Ước lượng:** 3 ngày

## Bối cảnh
Cột phải của `MainView`: nơi người dùng viết ghi chú. Thay `PlaceholderFrame` trong `ui/widgets/note_editor.py`.

## Công việc
- [ ] Bố cục: ô tiêu đề (`ttk.Entry`), `tk.Text` nội dung có thanh cuộn, hàng thông tin (sổ tay, thẻ, màu, thời điểm sửa/tạo, đếm từ/ký tự).
- [ ] Chọn sổ tay (`ttk.Combobox` từ `notebooks.list_notebooks()`), gắn/bỏ thẻ (nhập `#thẻ` + gợi ý từ thẻ có sẵn, tạo mới bằng `tags.get_or_create`), chọn màu từ `theme.NOTE_COLORS`.
- [ ] Định dạng cơ bản: đậm/nghiêng/gạch đầu dòng/tiêu đề (lưu dưới dạng **Markdown thuần** trong `content`, hiển thị bằng `Text.tag_config`) — chọn mức độ và ghi rõ trong PR.
- [ ] Hoàn tác/làm lại (`Text(undo=True)`, Ctrl+Z / Ctrl+Y), tìm trong ghi chú (Ctrl+F nội bộ), sao chép/dán đúng Unicode.
- [ ] Nhận `NOTE_SELECTED` → nạp ghi chú; ghi chú đã bị sửa mà chưa lưu → hỏi **Lưu / Bỏ / Huỷ** trước khi chuyển (cờ `dirty`).
- [ ] Nút Lưu (Ctrl+S) → `notes.update_note(...)` → `publish(NOTE_SAVED, note=...)`; nút Ghim, Lưu trữ, Xoá (vào thùng rác) gọi service tương ứng.
- [ ] Chế độ chỉ đọc khi ghi chú ở thùng rác (kèm nút Khôi phục); trạng thái "chưa chọn ghi chú" thân thiện.
- [ ] Xử lý ghi chú rất dài (50.000+ ký tự) không đơ.
- [ ] (Tự lưu + lịch sử: tách ở NOTE-05.)

## Tiêu chí hoàn thành
- [ ] Soạn → lưu → đóng/mở lại ứng dụng → nội dung giữ nguyên, kể cả tiếng Việt có dấu và emoji.
- [ ] Không mất dữ liệu khi chuyển ghi chú/đóng cửa sổ khi đang sửa dở (có hỏi).
- [ ] Mọi lỗi từ service hiển thị thân thiện; kèm ảnh chụp + checklist kiểm thử thủ công trong PR.

## Phụ thuộc
NOTE-02, ORG-01/02 (sổ tay, thẻ — dùng danh sách giả để làm trước), APP-01.
