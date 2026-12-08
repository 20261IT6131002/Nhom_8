---
title: TV03 - Detail Page & Property Components
issue: 3
labels: owner:tv-03, type:assignment
milestone: Bài tập lớn
---

**Người phụ trách:** TV-03 · **Phạm vi:** Tạo/sửa/xoá ghi chú, thùng rác, danh sách, soạn thảo, tự lưu & lịch sử phiên bản.

> Đây là **issue duy nhất của TV-03**. Mỗi *nhiệm vụ* bên dưới có mã riêng (vd. `NOTE-01`) — mã này xuất hiện trong tên nhánh,
> trong `TODO(...)`/`NotImplementedError("...")` của mã nguồn và trong tiêu đề PR. Cách nhận và làm việc: xem issue **#8 [HƯỚNG DẪN] Cách nhận và làm việc với issue**.
> Tiến độ của TV-03 = số ô đã tick / tổng số ô trong issue này (GitHub tự hiển thị).

## Danh sách nhiệm vụ

| Mã | Nhiệm vụ | Mốc | Ước lượng |
|---|---|---|---|
| `NOTE-01` | NoteRepository: CRUD, trạng thái, thẻ và danh sách có phân trang | M1 - Nền tảng | 2,5 ngày |
| `NOTE-02` | NoteService: quy tắc nghiệp vụ, thùng rác, ghim, lưu trữ | M2 - Tính năng lõi | 2 ngày |
| `NOTE-03` | Widget danh sách ghi chú (NoteList) | M2 - Tính năng lõi | 2,5 ngày |
| `NOTE-04` | Widget soạn thảo ghi chú (NoteEditor) | M2 - Tính năng lõi | 3 ngày |
| `NOTE-05` | Tự động lưu bằng luồng nền và lịch sử phiên bản | M3 - Hoàn thiện & tích hợp | 3 ngày |
| `STR-01` | (Mở rộng) Nhắc nhở theo thời gian cho ghi chú | Stretch - Mở rộng | 3 ngày |

Nhiệm vụ thuộc **Stretch** chỉ làm khi các mốc M1–M3 đã ổn định.

---

### `NOTE-01` — NoteRepository: CRUD, trạng thái, thẻ và danh sách có phân trang
_Mốc: M1 - Nền tảng · Ước lượng: 2,5 ngày_

#### Bối cảnh
`repositories/note_repository.py` hiện chỉ có chữ ký. Đây là repository lớn nhất; **mọi truy vấn lọc theo `user_id`**
để một tài khoản không bao giờ thấy ghi chú của tài khoản khác.

#### Công việc
- [ ] `insert`, `get_by_id` (kèm `tags`, `include_trashed`), `update` (whitelist cột — **không** ghép tên cột từ đầu vào), `set_deleted_at`, `hard_delete`, `purge_trashed_before`.
- [ ] `replace_tags`: trong **một transaction** xoá các liên kết cũ, thêm mới; từ chối `tag_id` không thuộc `user_id` (ném `NotFoundError`).
- [ ] `search(user_id, NoteQuery) -> Page[Note]`: xây `WHERE` từ `NoteQuery` (sổ tay, `uncategorized_only`, thẻ ANY/ALL, ghim, lưu trữ, thùng rác, khoảng ngày tạo), `ORDER BY is_pinned DESC, <sort_by> <dir>` (chỉ cho phép giá trị trong `SortField`), `LIMIT/OFFSET`, và `total` bằng truy vấn đếm riêng.
- [ ] Tránh N+1: nạp thẻ của cả trang bằng **một** truy vấn `WHERE note_id IN (...)` (dùng `_in_clause` của DB-04).
- [ ] Phần `keyword` để TV-04 hoàn thiện ở ORG-04 (FULLTEXT); ở đây dùng `LIKE` đã escape làm bản tạm.
- [ ] Unit test với mock `Database` kiểm tra SQL/tham số được sinh ra; integration test với MySQL thật cho phân trang, ghim lên đầu, lọc thẻ ALL vs ANY, cách ly giữa 2 user.

#### Tiêu chí hoàn thành
- [ ] 2 user khác nhau: user B không thể `get_by_id`/`update`/`delete` ghi chú của user A (test chứng minh).
- [ ] `search` trên 1.000 ghi chú seed trả trang đầu < 100 ms (ghi kết quả đo).
- [ ] Không có chuỗi SQL nào ghép trực tiếp dữ liệu người dùng.
- [ ] Không còn `NotImplementedError("NOTE-01")`.

#### Phụ thuộc
DB-01, DB-03 (cho integration test), DB-04 (`_in_clause`).

#### Gợi ý kỹ thuật
Viết một hàm riêng `_build_where(user_id, query) -> tuple[str, list]` để test độc lập.

---

### `NOTE-02` — NoteService: quy tắc nghiệp vụ, thùng rác, ghim, lưu trữ
_Mốc: M2 - Tính năng lõi · Ước lượng: 2 ngày_

#### Bối cảnh
`NoteService` là cửa duy nhất UI dùng để thao tác ghi chú. Mọi hàm bắt đầu bằng `user = session.require_user()`.

#### Công việc
- [ ] `create_note`: chuẩn hoá (strip tiêu đề, giới hạn 255 ký tự, nội dung ≤ 1.000.000 ký tự), kiểm tra `notebook_id`/`tag_ids` thuộc về user, `validate_hex_color(color)`.
- [ ] `get_note`, `update_note` (chỉ nhận các khoá được phép; khoá lạ → `ValidationError`), `list_notes`.
- [ ] `set_pinned`, `set_archived` (idempotent), `move_to_trash`, `restore`, `delete_forever` (chỉ cho ghi chú **đã ở thùng rác**), `empty_trash`, `purge_expired_trash` (quá `TRASH_RETENTION_DAYS`).
- [ ] Ghi chú ở thùng rác không được sửa nội dung (muốn sửa phải khôi phục trước) → `ValidationError`.
- [ ] Chỉ ghi `note_versions` khi `title`/`content` **thực sự đổi** (phối hợp NOTE-05; tạm thời có thể để TODO).
- [ ] Tất cả thay đổi nhiều bước (cập nhật + thẻ + version) nằm trong **một transaction**.
- [ ] Unit test bằng fake `NoteRepository`/`TagRepository`/`SessionManager`: chưa đăng nhập, ghi chú của người khác, sổ tay/thẻ không thuộc user, thùng rác, hết hạn thùng rác (thời gian tiêm vào được).

#### Tiêu chí hoàn thành
- [ ] Coverage `note_service.py` ≥ 85%.
- [ ] Không có chỗ nào ở UI phải biết cột DB; mọi lỗi nghiệp vụ là `NotesAppError`.
- [ ] Không còn `NotImplementedError("NOTE-02")`.

#### Phụ thuộc
NOTE-01 (dùng fake để làm trước), AUTH-02 (`SessionManager` đã có sẵn trong khung).

---

### `NOTE-03` — Widget danh sách ghi chú (NoteList)
_Mốc: M2 - Tính năng lõi · Ước lượng: 2,5 ngày_

#### Bối cảnh
Thay `PlaceholderFrame` trong `ui/widgets/note_list.py` bằng danh sách thật ở cột giữa của `MainView`.
Giao tiếp **chỉ qua EventBus** (xem `ui/events.py`).

#### Công việc
- [ ] Hiển thị mỗi ghi chú: tiêu đề (`display_title`), 1–2 dòng trích nội dung, thẻ, ngày sửa tương đối ("2 giờ trước"), biểu tượng ghim, dải màu theo `color`. Dùng `ttk.Treeview` hoặc `Canvas` + frame cuộn — chọn và nêu lý do trong PR.
- [ ] Nạp dữ liệu qua `services.notes.list_notes(query)` khi nhận `FILTER_CHANGED`, `NOTES_CHANGED`, `NOTE_SAVED`; **phân trang** ("Tải thêm" hoặc cuộn tới cuối), không nạp hết.
- [ ] Click chọn → `publish(NOTE_SELECTED, note_id=...)`; giữ lựa chọn khi danh sách nạp lại.
- [ ] Menu chuột phải + phím tắt: Ghim/Bỏ ghim, Lưu trữ, Chuyển vào sổ tay…, Xoá (vào thùng rác); ở chế độ Thùng rác: Khôi phục, Xoá vĩnh viễn, Dọn thùng rác. **Xác nhận** trước khi xoá vĩnh viễn.
- [ ] Nút "＋ Ghi chú mới" (Ctrl+N) → `create_note()` rồi chọn nó.
- [ ] Trạng thái rỗng thân thiện ("Chưa có ghi chú nào") và trạng thái đang tải; lỗi service hiển thị trên thanh trạng thái, không văng traceback.
- [ ] Tải dữ liệu không làm đơ UI với danh sách lớn (nạp theo trang, cập nhật widget theo lô nhỏ).

#### Tiêu chí hoàn thành
- [ ] Với dữ liệu seed ≥ 300 ghi chú, cuộn mượt, ghim luôn ở đầu, đổi bộ lọc ở Sidebar/SearchBar cập nhật danh sách đúng.
- [ ] Sửa ghi chú ở editor → dòng tương ứng cập nhật mà không nạp lại cả danh sách.
- [ ] Kèm ảnh chụp/GIF ngắn và danh sách kiểm thử thủ công trong PR.

#### Phụ thuộc
NOTE-02, APP-01. Có thể làm trước với dữ liệu giả (fake service) rồi nối thật.

---

### `NOTE-04` — Widget soạn thảo ghi chú (NoteEditor)
_Mốc: M2 - Tính năng lõi · Ước lượng: 3 ngày_

#### Bối cảnh
Cột phải của `MainView`: nơi người dùng viết ghi chú. Thay `PlaceholderFrame` trong `ui/widgets/note_editor.py`.

#### Công việc
- [ ] Bố cục: ô tiêu đề (`ttk.Entry`), `tk.Text` nội dung có thanh cuộn, hàng thông tin (sổ tay, thẻ, màu, thời điểm sửa/tạo, đếm từ/ký tự).
- [ ] Chọn sổ tay (`ttk.Combobox` từ `notebooks.list_notebooks()`), gắn/bỏ thẻ (nhập `#thẻ` + gợi ý từ thẻ có sẵn, tạo mới bằng `tags.get_or_create`), chọn màu từ `theme.NOTE_COLORS`.
- [ ] Định dạng cơ bản: đậm/nghiêng/gạch đầu dòng/tiêu đề (lưu dưới dạng **Markdown thuần** trong `content`, hiển thị bằng `Text.tag_config`) — chọn mức độ và ghi rõ trong PR.
- [ ] Hoàn tác/làm lại (`Text(undo=True)`, Ctrl+Z / Ctrl+Y), tìm trong ghi chú (Ctrl+F nội bộ), sao chép/dán đúng Unicode.
- [ ] Nhận `NOTE_SELECTED` → nạp ghi chú; ghi chú đã bị sửa mà chưa lưu → hỏi **Lưu / Bỏ / Huỷ** trước khi chuyển (cờ `dirty`).
- [ ] Nút Lưu (Ctrl+S) → `notes.update_note(...)` → `publish(NOTE_SAVED, note=...)`; nút Ghim, Lưu trữ, Xoá (vào thùng rác) gọi service tương ứng.
- [ ] Chế độ chỉ đọc khi ghi chú ở thùng rác (kèm nút Khôi phục); trạng thái "chưa chọn ghi chú" thân thiện.
- [ ] Xử lý ghi chú rất dài (50.000+ ký tự) không đơ.
- [ ] (Tự lưu + lịch sử: tách ở NOTE-05.)

#### Tiêu chí hoàn thành
- [ ] Soạn → lưu → đóng/mở lại ứng dụng → nội dung giữ nguyên, kể cả tiếng Việt có dấu và emoji.
- [ ] Không mất dữ liệu khi chuyển ghi chú/đóng cửa sổ khi đang sửa dở (có hỏi).
- [ ] Mọi lỗi từ service hiển thị thân thiện; kèm ảnh chụp + checklist kiểm thử thủ công trong PR.

#### Phụ thuộc
NOTE-02, ORG-01/02 (sổ tay, thẻ — dùng danh sách giả để làm trước), APP-01.

---

### `NOTE-05` — Tự động lưu bằng luồng nền và lịch sử phiên bản
_Mốc: M3 - Hoàn thiện & tích hợp · Ước lượng: 3 ngày_

#### Bối cảnh
Người dùng không nên mất nội dung khi quên bấm Lưu. Lưu nền không được làm đơ giao diện và **không được chạm widget Tkinter từ luồng phụ**
(xem `docs/architecture.md` mục 3).

#### Công việc
- [ ] `AutosaveWorker` (`services/autosave.py`): một luồng nền xử lý `queue.Queue` các yêu cầu lưu `(note_id, title, content)`; gộp các yêu cầu liên tiếp của cùng một ghi chú (chỉ giữ bản mới nhất); dừng sạch bằng `threading.Event` khi thoát.
- [ ] Debounce: editor gửi yêu cầu sau khi người dùng **ngừng gõ** `autosave_seconds` giây (đọc từ `SettingsService`, mặc định 5).
- [ ] Kết quả quay về luồng UI bằng `widget.after(0, ...)`/poll queue; thanh trạng thái hiện "Đang lưu…" → "Đã lưu lúc HH:MM:SS" hoặc "Lưu thất bại — thử lại".
- [ ] Lưu thất bại (mất mạng/DB): giữ bản nháp trong bộ nhớ, thử lại có giãn cách (dùng `@retry` của APP-04), **không** mất chữ; thoát ứng dụng khi còn bản nháp chưa lưu → cảnh báo.
- [ ] Phiên bản: `NoteRepository.add_version/list_versions/get_version`; chỉ tạo version khi nội dung đổi **và** cách version trước ≥ 10 phút hoặc khi lưu thủ công; giữ tối đa 50 phiên bản/ghi chú (xoá cũ nhất).
- [ ] `NoteService.list_versions`, `restore_version` (khôi phục = tạo version mới từ nội dung cũ, không xoá lịch sử).
- [ ] UI: nút "Lịch sử" trong editor mở hộp thoại danh sách phiên bản + xem trước + nút Khôi phục.
- [ ] Test: worker (gộp yêu cầu, dừng sạch, lỗi → thử lại) bằng fake service; không dùng `sleep` dài (tiêm đồng hồ/Event).

#### Tiêu chí hoàn thành
- [ ] Gõ liên tục 30 giây: chỉ phát sinh số lần lưu hợp lý (không lưu mỗi phím), UI luôn mượt.
- [ ] Rút dây mạng/tắt MySQL giữa chừng → không văng lỗi, bật lại → nội dung được lưu.
- [ ] Không có thao tác Tkinter nào ngoài luồng chính (review kỹ trong PR).
- [ ] Khôi phục phiên bản cũ hoạt động và có test.

#### Phụ thuộc
NOTE-02, NOTE-04, APP-02 (cài đặt), APP-04 (`@retry`).

#### Báo cáo
Mục "Đa luồng trong ứng dụng GUI": mô hình producer–consumer, vì sao Tkinter không an toàn đa luồng, giải pháp `after()`.

---

### `STR-01` — (Mở rộng) Nhắc nhở theo thời gian cho ghi chú
_Mốc: Stretch - Mở rộng · Ước lượng: 3 ngày_

#### Công việc
- [ ] Migration `00X_reminders.sql`: bảng `note_reminders(id, note_id, remind_at, is_done, created_at)` + chỉ mục `(is_done, remind_at)`.
- [ ] `NoteRepository`/`NoteService`: đặt/sửa/xoá nhắc nhở, lấy các nhắc nhở đến hạn của user hiện tại.
- [ ] Bộ lập lịch nền (`threading.Timer`/vòng lặp `Event.wait`) kiểm tra mỗi 30 giây, đẩy kết quả về UI bằng `after`; hiển thị thông báo (`Toplevel` nhỏ hoặc `messagebox`) kèm nút "Mở ghi chú"/"Nhắc lại sau 10 phút"/"Xong".
- [ ] UI: chọn ngày giờ trong editor (Spinbox/Combobox, không cần thư viện ngoài), biểu tượng chuông trong NoteList, mục "Sắp đến hạn" ở Sidebar.
- [ ] Test: logic tìm nhắc nhở đến hạn với đồng hồ tiêm vào; múi giờ nhất quán với UTC trong DB.

#### Tiêu chí hoàn thành
- [ ] Đặt nhắc nhở sau 1 phút → thông báo hiện đúng hạn, không làm đơ UI, dừng sạch khi thoát ứng dụng.
- [ ] Migration mới không sửa file cũ; có test.

#### Phụ thuộc
NOTE-04, NOTE-05, DB-04.
