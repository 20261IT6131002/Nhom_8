---
title: [APP-03] Xuất / Nhập ghi chú (JSON, Markdown, CSV)
labels: owner:tv-05, area:notes, type:feature, priority:medium
milestone: M3 - Hoàn thiện & tích hợp
---

**Người phụ trách:** TV-05 · **Ước lượng:** 3 ngày · *Thể hiện generator, xử lý file, ngoài luồng UI.*

## Công việc
- [ ] `ExportService.iter_all_notes()` là **generator** duyệt theo trang (gọi `list_notes` lặp, gồm cả lưu trữ; thùng rác tuỳ chọn) — không nạp toàn bộ vào RAM.
- [ ] `export_json(path)`: gồm sổ tay, thẻ, ghi chú (có `schema_version`, thời gian dạng ISO-8601 UTC); ghi qua file tạm rồi đổi tên (`os.replace`) để không hỏng file cũ nếu lỗi giữa chừng.
- [ ] `export_markdown(directory)`: mỗi ghi chú một `.md` có front matter YAML (tiêu đề, thẻ, ngày); tên file an toàn (loại ký tự cấm trên Windows, chống trùng, giới hạn độ dài, tên dành riêng như `CON`).
- [ ] `export_csv(path)`: UTF-8 **có BOM** để Excel đọc đúng tiếng Việt; escape đúng dấu phẩy/xuống dòng/ngoặc kép (dùng module `csv`).
- [ ] `import_json(path)`: kiểm tra `schema_version` và cấu trúc **trước khi ghi**; tạo sổ tay/thẻ còn thiếu (tái dùng bằng tên); bỏ qua bản trùng (cùng tiêu đề + nội dung + ngày tạo); toàn bộ trong **một transaction** — lỗi thì không nhập gì; trả về số liệu (nhập/bỏ qua).
- [ ] UI (menu Tệp → Xuất/Nhập): hộp thoại chọn định dạng/đường dẫn (`filedialog`), **thanh tiến trình** và nút Huỷ; chạy ở luồng nền, kết quả về `after`; thông báo tổng kết.
- [ ] Unit test: round-trip (xuất rồi nhập vào user khác cho kết quả y hệt), file hỏng, file cực lớn, tên file nguy hiểm (`../../x`, `a:b`, `CON`), tiếng Việt/emoji.

## Tiêu chí hoàn thành
- [ ] Xuất 1.000 ghi chú không tăng RAM đáng kể (đo bằng `tracemalloc`, ghi vào PR).
- [ ] Nhập file JSON do chính ứng dụng xuất ra vào tài khoản trống → dữ liệu giống hệt.
- [ ] File nhập sai định dạng không làm thay đổi CSDL; thông báo lỗi nói rõ lý do.

## Phụ thuộc
NOTE-02, ORG-01, ORG-02, APP-01.

## Báo cáo
Mục "Xử lý dữ liệu lớn": generator, tính nguyên tử khi ghi file, transaction khi nhập.
