---
title: TV04 - Core API & Query Engine
issue: 4
labels: owner:tv-04, type:assignment
milestone: Bài tập lớn
---

**Người phụ trách:** TV-04 · **Phạm vi:** Sổ tay, thẻ, sidebar, tìm kiếm toàn văn, lọc/sắp xếp, slide & demo.

> Đây là **issue duy nhất của TV-04**. Mỗi *nhiệm vụ* bên dưới có mã riêng (vd. `ORG-01`) — mã này xuất hiện trong tên nhánh,
> trong `TODO(...)`/`NotImplementedError("...")` của mã nguồn và trong tiêu đề PR. Cách nhận và làm việc: xem issue **#8 [HƯỚNG DẪN] Cách nhận và làm việc với issue**.
> Tiến độ của TV-04 = số ô đã tick / tổng số ô trong issue này (GitHub tự hiển thị).

## Danh sách nhiệm vụ

| Mã | Nhiệm vụ | Mốc | Ước lượng |
|---|---|---|---|
| `ORG-01` | Sổ tay (Notebook): repository + service | M1 - Nền tảng | 2 ngày |
| `ORG-02` | Thẻ (Tag): repository + service, gộp thẻ | M2 - Tính năng lõi | 2 ngày |
| `ORG-03` | Sidebar: cây sổ tay, thẻ, Lưu trữ, Thùng rác | M2 - Tính năng lõi | 2,5 ngày |
| `ORG-04` | Tìm kiếm toàn văn, lọc và sắp xếp (SearchBar) | M2 - Tính năng lõi | 3 ngày |
| `OPS-03` | Slide thuyết trình, kịch bản demo và dữ liệu demo | M4 - Báo cáo & bảo vệ | 3 ngày |

Nhiệm vụ thuộc **Stretch** chỉ làm khi các mốc M1–M3 đã ổn định.

---

### `ORG-01` — Sổ tay (Notebook): repository + service
_Mốc: M1 - Nền tảng · Ước lượng: 2 ngày_

#### Công việc
- [ ] `NotebookRepository`: `insert` (trùng tên trong cùng user → `DuplicateError`), `get_by_id`, `list_all(with_counts)` (đếm ghi chú chưa xoá/chưa lưu trữ bằng `LEFT JOIN ... GROUP BY`, sắp theo `sort_order`, `name`), `update`, `delete`.
- [ ] `NotebookService`: chuẩn hoá tên (strip, gộp khoảng trắng thừa, 1–100 ký tự), `validate_hex_color`, đổi tên, xoá (ghi chú trong đó **về Inbox**, không bị xoá — dựa vào FK `ON DELETE SET NULL`, có test chứng minh).
- [ ] (Tuỳ chọn) đổi thứ tự sổ tay (`sort_order`).
- [ ] Mọi truy vấn lọc `user_id`; user B không đụng được sổ tay của user A.
- [ ] Unit test (mock/fake) + integration test.

#### Tiêu chí hoàn thành
- [ ] Không còn `NotImplementedError("ORG-01")`; coverage `notebook_service.py` ≥ 85%.
- [ ] Test: tạo trùng tên khác hoa/thường bị từ chối; xoá sổ tay giữ nguyên số ghi chú; `note_count` đúng.

#### Phụ thuộc
DB-01; DB-03 cho integration test; NOTE-01 cho kiểm thử "xoá sổ tay → ghi chú về Inbox".

---

### `ORG-02` — Thẻ (Tag): repository + service, gộp thẻ
_Mốc: M2 - Tính năng lõi · Ước lượng: 2 ngày_

#### Công việc
- [ ] `TagRepository`: `insert`, `get_by_id`, `get_by_name`, `list_all(with_counts)`, `rename`, `delete`, `merge(source, target)`.
- [ ] `merge` trong **một transaction**: chuyển liên kết `note_tags` sang thẻ đích, **bỏ qua liên kết sẽ trùng** (dùng `INSERT IGNORE`/`ON DUPLICATE KEY`), rồi xoá thẻ nguồn.
- [ ] `TagService.get_or_create(name)`: chuẩn hoá (strip, bỏ `#` đầu, thu gọn khoảng trắng, 1–50 ký tự; so sánh không phân biệt hoa/thường/dấu nhờ collation); tạo mới nếu chưa có — xử lý được **race** hai lần tạo cùng lúc (bắt `DuplicateError` rồi tra lại).
- [ ] `rename_tag` (đổi sang tên đã có → gợi ý gộp bằng lỗi rõ ràng), `delete_tag`, `merge_tags`; `merge_tags` chặn gộp thẻ vào chính nó.
- [ ] Cách ly theo `user_id`; test thẻ cùng tên ở 2 user khác nhau là hai thẻ độc lập.
- [ ] Unit test + integration test.

#### Tiêu chí hoàn thành
- [ ] Không còn `NotImplementedError("ORG-02")`; coverage `tag_service.py` ≥ 85%.
- [ ] Test gộp thẻ khi một ghi chú đang có cả hai thẻ: kết quả còn đúng 1 liên kết.

#### Phụ thuộc
DB-01, DB-03, NOTE-01 (để kiểm thử liên kết với ghi chú).

---

### `ORG-03` — Sidebar: cây sổ tay, thẻ, Lưu trữ, Thùng rác
_Mốc: M2 - Tính năng lõi · Ước lượng: 2,5 ngày_

#### Bối cảnh
Cột trái của `MainView` (`ui/widgets/sidebar.py`). Mỗi lần người dùng chọn mục, Sidebar gọi **`ctx.filters.update(...)`** (`ui/filter_state.py`; hàm này giữ nguyên các trường khác như từ khoá của
SearchBar và tự phát `FILTER_CHANGED`); NoteList tự nạp lại. Sidebar **không** gọi NoteService để lấy ghi chú.

#### Công việc
- [ ] Mục cố định: **Tất cả ghi chú**, **Ghim**, **Chưa phân loại (Inbox)**, **Lưu trữ**, **Thùng rác** — mỗi mục chuyển thành thay đổi `NoteQuery` đúng (`only_pinned`, `uncategorized_only`, `archived`, `trashed`, `notebook_id`, `tag_ids`) — nhớ **đặt lại** các trường loại trừ nhau về mặc định.
- [ ] Danh sách **Sổ tay** (kèm số ghi chú, chấm màu) và **Thẻ** (kèm số ghi chú); chọn nhiều thẻ + công tắc "Khớp tất cả/Một trong".
- [ ] Menu chuột phải/nút: Tạo, Đổi tên, Đổi màu, Xoá sổ tay/thẻ (xác nhận, nói rõ ghi chú sẽ về Inbox), Gộp thẻ; chặn tên rỗng/trùng với thông báo từ `ValidationError`/`DuplicateError`.
- [ ] Nghe `NOTEBOOKS_CHANGED`, `TAGS_CHANGED`, `NOTE_SAVED`, `NOTE_DELETED` để cập nhật số đếm; tự publish `NOTEBOOKS_CHANGED`/`TAGS_CHANGED` sau khi sửa.
- [ ] Ghi nhớ mục đang chọn khi nạp lại; mặc định chọn "Tất cả ghi chú" khi đăng nhập.
- [ ] Kéo-thả ghi chú vào sổ tay (tuỳ chọn, cộng điểm).

#### Tiêu chí hoàn thành
- [ ] Mỗi mục cho đúng tập ghi chú với dữ liệu seed (đối chiếu bằng truy vấn SQL trong PR).
- [ ] Thao tác tạo/đổi tên/xoá phản ánh ngay trên Sidebar và editor (combobox sổ tay) không cần khởi động lại.
- [ ] Ảnh chụp + checklist kiểm thử thủ công trong PR.

#### Phụ thuộc
ORG-01, ORG-02, APP-01; NOTE-03 để thấy kết quả lọc.

---

### `ORG-04` — Tìm kiếm toàn văn, lọc và sắp xếp (SearchBar)
_Mốc: M2 - Tính năng lõi · Ước lượng: 3 ngày_

#### Bối cảnh
Tìm nhanh là giá trị cốt lõi của ứng dụng ghi chú. Hoàn thiện phần `keyword` trong `NoteRepository.search`
(NOTE-01 để bản `LIKE` tạm) và widget `SearchBar`.

#### Công việc
- [ ] **Backend:** với từ khoá ≥ `innodb_ft_min_token_size` (mặc định 3) dùng `MATCH(title, content) AGAINST (%s IN BOOLEAN MODE)` (tự thêm `*` hậu tố, escape ký tự đặc biệt của boolean mode: `+ - > < ( ) ~ * " @`); từ khoá ngắn hoặc kết quả FULLTEXT rỗng do từ dừng → rơi về `LIKE` đã escape. Mô tả quyết định trong docstring + `docs/database.md`.
- [ ] Sắp xếp theo độ liên quan khi có từ khoá (rồi mới đến `updated_at`), nhưng **ghim vẫn lên đầu**.
- [ ] Kết hợp được với mọi bộ lọc còn lại của `NoteQuery` (sổ tay, thẻ, ngày, trạng thái).
- [ ] **Tô sáng** từ khoá khớp trong trích đoạn của danh sách (hàm `make_snippet(content, keyword, width)` thuần, có test) — phối hợp TV-03 ở NoteList.
- [ ] **SearchBar (UI):** ô nhập có nút xoá, debounce ~300 ms (`after`/`after_cancel`; dùng `@debounce` của APP-04 nếu đã có), phím tắt Ctrl+F focus ô tìm, menu "Bộ lọc": khoảng ngày, chỉ ghim, sắp xếp theo (cập nhật/tạo/tiêu đề, tăng/giảm). Mỗi thay đổi gọi `ctx.filters.update(keyword=..., sort_by=..., ...)` (`FilterState` đã có sẵn trong khung: giữ bộ lọc sổ tay/thẻ của Sidebar, về trang 1, tự phát `FILTER_CHANGED`).
- [ ] Tìm trong dữ liệu seed 1.000+ ghi chú tiếng Việt: kiểm tra "ghi chu" tìm ra "Ghi chú", từ có dấu/không dấu, cụm từ, ký tự đặc biệt không gây lỗi SQL.
- [ ] Unit test cho hàm xây truy vấn/escape/snippet; integration test cho FULLTEXT và nhánh LIKE.

#### Tiêu chí hoàn thành
- [ ] Truy vấn có từ khoá trả trong < 200 ms trên 1.000 ghi chú (ghi kết quả đo + `EXPLAIN`).
- [ ] Gõ nhanh 10 ký tự chỉ phát sinh ~1 truy vấn (debounce), kết quả cũ không ghi đè kết quả mới (xử lý "kết quả về trễ").
- [ ] Nhập `"; DROP TABLE notes; --`, `%`, `_`, `\`, `+-*` không lỗi và không trả kết quả sai.

#### Phụ thuộc
NOTE-01, ORG-03, DB-02 (dữ liệu seed), APP-04 (decorator debounce — có thể tự viết tạm).

---

### `OPS-03` — Slide thuyết trình, kịch bản demo và dữ liệu demo
_Mốc: M4 - Báo cáo & bảo vệ · Ước lượng: 3 ngày_

#### Công việc
- [ ] Slide (≈ 15–20 trang cho ~15 phút): vấn đề & mục tiêu → kiến trúc → CSDL → **các kỹ thuật Python nâng cao** (mỗi kỹ thuật một ví dụ code ngắn) → demo → kiểm thử & chất lượng → bài học & hướng phát triển → phân công.
- [ ] **Kịch bản demo** `docs/demo-script.md`: 8–10 phút, từng bước kèm lời dẫn và thời lượng; có "kịch bản B" nếu MySQL/mạng hỏng (video/ảnh quay sẵn).
- [ ] Quay **video demo dự phòng** 3–5 phút (OBS/Game Bar), chữ rõ, không lộ mật khẩu/thông tin cá nhân.
- [ ] Chuẩn bị DB demo từ seed (DB-02): tài khoản demo, dữ liệu đẹp (ghi chú tiếng Việt thực tế, sổ tay/thẻ có màu); script một lệnh `scripts/reset_demo.py` đưa DB về trạng thái demo.
- [ ] Danh sách **câu hỏi dự kiến** giảng viên hỏi + câu trả lời (vì sao Repository pattern, vì sao PBKDF2, xử lý đa luồng với Tkinter thế nào, chống SQL injection, kiểm thử ra sao…); mỗi người chuẩn bị phần của mình.
- [ ] Tổng duyệt **2 lần** có bấm giờ trên máy sẽ dùng để trình bày (kiểm tra độ phân giải, cỡ chữ, theme phù hợp phòng chiếu).
- [ ] Đóng gói bản nộp: mã nguồn sạch (không `.env`/`logs`), báo cáo, slide, video, hướng dẫn chạy.

#### Tiêu chí hoàn thành
- [ ] Demo chạy trọn vẹn không lỗi trong thời lượng quy định, hai lần liên tiếp.
- [ ] Mỗi thành viên đều có phần trình bày và trả lời được câu hỏi về module của mình.

#### Phụ thuộc
OPS-01, OPS-02.
