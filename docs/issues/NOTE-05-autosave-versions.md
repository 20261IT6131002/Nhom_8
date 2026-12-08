---
title: [NOTE-05] Tự động lưu bằng luồng nền và lịch sử phiên bản
labels: owner:tv-03, area:notes, type:feature, priority:medium
milestone: M3 - Hoàn thiện & tích hợp
---

**Người phụ trách:** TV-03 · **Ước lượng:** 3 ngày · *Đây là issue thể hiện kỹ thuật Python nâng cao (threading/queue).*

## Bối cảnh
Người dùng không nên mất nội dung khi quên bấm Lưu. Lưu nền không được làm đơ giao diện và **không được chạm widget Tkinter từ luồng phụ**
(xem `docs/architecture.md` mục 3).

## Công việc
- [ ] `AutosaveWorker` (`services/autosave.py`): một luồng nền xử lý `queue.Queue` các yêu cầu lưu `(note_id, title, content)`; gộp các yêu cầu liên tiếp của cùng một ghi chú (chỉ giữ bản mới nhất); dừng sạch bằng `threading.Event` khi thoát.
- [ ] Debounce: editor gửi yêu cầu sau khi người dùng **ngừng gõ** `autosave_seconds` giây (đọc từ `SettingsService`, mặc định 5).
- [ ] Kết quả quay về luồng UI bằng `widget.after(0, ...)`/poll queue; thanh trạng thái hiện "Đang lưu…" → "Đã lưu lúc HH:MM:SS" hoặc "Lưu thất bại — thử lại".
- [ ] Lưu thất bại (mất mạng/DB): giữ bản nháp trong bộ nhớ, thử lại có giãn cách (dùng `@retry` của APP-04), **không** mất chữ; thoát ứng dụng khi còn bản nháp chưa lưu → cảnh báo.
- [ ] Phiên bản: `NoteRepository.add_version/list_versions/get_version`; chỉ tạo version khi nội dung đổi **và** cách version trước ≥ 10 phút hoặc khi lưu thủ công; giữ tối đa 50 phiên bản/ghi chú (xoá cũ nhất).
- [ ] `NoteService.list_versions`, `restore_version` (khôi phục = tạo version mới từ nội dung cũ, không xoá lịch sử).
- [ ] UI: nút "Lịch sử" trong editor mở hộp thoại danh sách phiên bản + xem trước + nút Khôi phục.
- [ ] Test: worker (gộp yêu cầu, dừng sạch, lỗi → thử lại) bằng fake service; không dùng `sleep` dài (tiêm đồng hồ/Event).

## Tiêu chí hoàn thành
- [ ] Gõ liên tục 30 giây: chỉ phát sinh số lần lưu hợp lý (không lưu mỗi phím), UI luôn mượt.
- [ ] Rút dây mạng/tắt MySQL giữa chừng → không văng lỗi, bật lại → nội dung được lưu.
- [ ] Không có thao tác Tkinter nào ngoài luồng chính (review kỹ trong PR).
- [ ] Khôi phục phiên bản cũ hoạt động và có test.

## Phụ thuộc
NOTE-02, NOTE-04, APP-02 (cài đặt), APP-04 (`@retry`).

## Báo cáo
Mục "Đa luồng trong ứng dụng GUI": mô hình producer–consumer, vì sao Tkinter không an toàn đa luồng, giải pháp `after()`.
