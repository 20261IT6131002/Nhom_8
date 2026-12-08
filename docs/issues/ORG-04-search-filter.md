---
title: [ORG-04] Tìm kiếm toàn văn, lọc và sắp xếp (SearchBar)
labels: owner:tv-04, area:search, type:feature, priority:high
milestone: M2 - Tính năng lõi
---

**Người phụ trách:** TV-04 · **Ước lượng:** 3 ngày

## Bối cảnh
Tìm nhanh là giá trị cốt lõi của ứng dụng ghi chú. Hoàn thiện phần `keyword` trong `NoteRepository.search`
(NOTE-01 để bản `LIKE` tạm) và widget `SearchBar`.

## Công việc
- [ ] **Backend:** với từ khoá ≥ `innodb_ft_min_token_size` (mặc định 3) dùng `MATCH(title, content) AGAINST (%s IN BOOLEAN MODE)` (tự thêm `*` hậu tố, escape ký tự đặc biệt của boolean mode: `+ - > < ( ) ~ * " @`); từ khoá ngắn hoặc kết quả FULLTEXT rỗng do từ dừng → rơi về `LIKE` đã escape. Mô tả quyết định trong docstring + `docs/database.md`.
- [ ] Sắp xếp theo độ liên quan khi có từ khoá (rồi mới đến `updated_at`), nhưng **ghim vẫn lên đầu**.
- [ ] Kết hợp được với mọi bộ lọc còn lại của `NoteQuery` (sổ tay, thẻ, ngày, trạng thái).
- [ ] **Tô sáng** từ khoá khớp trong trích đoạn của danh sách (hàm `make_snippet(content, keyword, width)` thuần, có test) — phối hợp TV-03 ở NoteList.
- [ ] **SearchBar (UI):** ô nhập có nút xoá, debounce ~300 ms (`after`/`after_cancel`; dùng `@debounce` của APP-04 nếu đã có), phím tắt Ctrl+F focus ô tìm, menu "Bộ lọc": khoảng ngày, chỉ ghim, sắp xếp theo (cập nhật/tạo/tiêu đề, tăng/giảm). Mỗi thay đổi gọi `ctx.filters.update(keyword=..., sort_by=..., ...)` (`FilterState` đã có sẵn trong khung: giữ bộ lọc sổ tay/thẻ của Sidebar, về trang 1, tự phát `FILTER_CHANGED`).
- [ ] Tìm trong dữ liệu seed 1.000+ ghi chú tiếng Việt: kiểm tra "ghi chu" tìm ra "Ghi chú", từ có dấu/không dấu, cụm từ, ký tự đặc biệt không gây lỗi SQL.
- [ ] Unit test cho hàm xây truy vấn/escape/snippet; integration test cho FULLTEXT và nhánh LIKE.

## Tiêu chí hoàn thành
- [ ] Truy vấn có từ khoá trả trong < 200 ms trên 1.000 ghi chú (ghi kết quả đo + `EXPLAIN`).
- [ ] Gõ nhanh 10 ký tự chỉ phát sinh ~1 truy vấn (debounce), kết quả cũ không ghi đè kết quả mới (xử lý "kết quả về trễ").
- [ ] Nhập `"; DROP TABLE notes; --`, `%`, `_`, `\`, `+-*` không lỗi và không trả kết quả sai.

## Phụ thuộc
NOTE-01, ORG-03, DB-02 (dữ liệu seed), APP-04 (decorator debounce — có thể tự viết tạm).
