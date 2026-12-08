---
title: [ORG-03] Sidebar: cây sổ tay, thẻ, Lưu trữ, Thùng rác
labels: owner:tv-04, area:ui, type:feature, priority:high
milestone: M2 - Tính năng lõi
---

**Người phụ trách:** TV-04 · **Ước lượng:** 2,5 ngày

## Bối cảnh
Cột trái của `MainView` (`ui/widgets/sidebar.py`). Mỗi lần người dùng chọn mục, Sidebar gọi **`ctx.filters.update(...)`** (`ui/filter_state.py`; hàm này giữ nguyên các trường khác như từ khoá của
SearchBar và tự phát `FILTER_CHANGED`); NoteList tự nạp lại. Sidebar **không** gọi NoteService để lấy ghi chú.

## Công việc
- [ ] Mục cố định: **Tất cả ghi chú**, **Ghim**, **Chưa phân loại (Inbox)**, **Lưu trữ**, **Thùng rác** — mỗi mục chuyển thành thay đổi `NoteQuery` đúng (`only_pinned`, `uncategorized_only`, `archived`, `trashed`, `notebook_id`, `tag_ids`) — nhớ **đặt lại** các trường loại trừ nhau về mặc định.
- [ ] Danh sách **Sổ tay** (kèm số ghi chú, chấm màu) và **Thẻ** (kèm số ghi chú); chọn nhiều thẻ + công tắc "Khớp tất cả/Một trong".
- [ ] Menu chuột phải/nút: Tạo, Đổi tên, Đổi màu, Xoá sổ tay/thẻ (xác nhận, nói rõ ghi chú sẽ về Inbox), Gộp thẻ; chặn tên rỗng/trùng với thông báo từ `ValidationError`/`DuplicateError`.
- [ ] Nghe `NOTEBOOKS_CHANGED`, `TAGS_CHANGED`, `NOTE_SAVED`, `NOTE_DELETED` để cập nhật số đếm; tự publish `NOTEBOOKS_CHANGED`/`TAGS_CHANGED` sau khi sửa.
- [ ] Ghi nhớ mục đang chọn khi nạp lại; mặc định chọn "Tất cả ghi chú" khi đăng nhập.
- [ ] Kéo-thả ghi chú vào sổ tay (tuỳ chọn, cộng điểm).

## Tiêu chí hoàn thành
- [ ] Mỗi mục cho đúng tập ghi chú với dữ liệu seed (đối chiếu bằng truy vấn SQL trong PR).
- [ ] Thao tác tạo/đổi tên/xoá phản ánh ngay trên Sidebar và editor (combobox sổ tay) không cần khởi động lại.
- [ ] Ảnh chụp + checklist kiểm thử thủ công trong PR.

## Phụ thuộc
ORG-01, ORG-02, APP-01; NOTE-03 để thấy kết quả lọc.
