---
title: TV05 - Relation, Graph & Automation Engine
issue: 5
labels: owner:tv-05, type:assignment
milestone: Bài tập lớn
---

**Người phụ trách:** TV-05 · **Phạm vi:** Cửa sổ chính, theme/cài đặt, xuất nhập, logging, công cụ test, báo cáo.

> Đây là **issue duy nhất của TV-05**. Mỗi *nhiệm vụ* bên dưới có mã riêng (vd. `APP-01`) — mã này xuất hiện trong tên nhánh,
> trong `TODO(...)`/`NotImplementedError("...")` của mã nguồn và trong tiêu đề PR. Cách nhận và làm việc: xem issue **#8 [HƯỚNG DẪN] Cách nhận và làm việc với issue**.
> Tiến độ của TV-05 = số ô đã tick / tổng số ô trong issue này (GitHub tự hiển thị).

## Danh sách nhiệm vụ

| Mã | Nhiệm vụ | Mốc | Ước lượng |
|---|---|---|---|
| `APP-01` | Vỏ ứng dụng: ViewManager, menu, phím tắt, thanh trạng thái | M1 - Nền tảng | 2,5 ngày |
| `APP-04` | Logging, xử lý lỗi toàn cục và bộ decorator dùng chung | M1 - Nền tảng | 2 ngày |
| `APP-05` | Chiến lược kiểm thử: fixture dùng chung, fake repository, ngưỡng coverage | M1 - Nền tảng | 2 ngày |
| `APP-02` | Giao diện sáng/tối và Cài đặt người dùng | M2 - Tính năng lõi | 2,5 ngày |
| `APP-03` | Xuất / Nhập ghi chú (JSON, Markdown, CSV) | M3 - Hoàn thiện & tích hợp | 3 ngày |
| `OPS-02` | Báo cáo bài tập lớn và tài liệu hướng dẫn sử dụng | M4 - Báo cáo & bảo vệ | 4 ngày |

Nhiệm vụ thuộc **Stretch** chỉ làm khi các mốc M1–M3 đã ổn định.

---

### `APP-01` — Vỏ ứng dụng: ViewManager, menu, phím tắt, thanh trạng thái
_Mốc: M1 - Nền tảng · Ước lượng: 2,5 ngày_

#### Bối cảnh
Khung đã có `NotesApp`, `ViewManager`, `MainView` 3 cột và `EventBus`. Việc của issue này là biến chúng thành vỏ ổn định để
TV-02/03/04 cắm widget vào song song mà không giẫm chân nhau.

#### Công việc
- [ ] Rà soát `ViewManager`/`BaseView`/`MainView`; sửa lỗi, bổ sung (vd. `ViewManager.back()`, chặn `show` khi chưa đăng nhập vào `main`); viết unit test (có marker `gui`).
- [ ] **Menu bar**: Tệp (Ghi chú mới, Xuất/Nhập, Thoát), Chỉnh sửa (Tìm kiếm…), Xem (Giao diện sáng/tối, Hiện/ẩn Sidebar), Tài khoản (Hồ sơ, Đăng xuất), Trợ giúp (Phím tắt, Giới thiệu).
- [ ] **Phím tắt** toàn cục (`bind_all`): Ctrl+N, Ctrl+S, Ctrl+F, Ctrl+Q, F5 (làm mới), Ctrl+Shift+D (chuyển theme). Mỗi lệnh phát **sự kiện trên EventBus** (thêm hằng vào `Events` và báo nhóm) thay vì gọi thẳng widget.
- [ ] **StatusBar** hoàn chỉnh: thông báo tạm thời tự tắt sau 5 giây, tên người dùng, chỉ báo kết nối DB (kiểm tra định kỳ bằng `db.ping()` ở luồng nền, kết quả về qua `after`).
- [ ] Ghi nhớ kích thước/vị trí cửa sổ và độ rộng các cột (dùng `SettingsService` khi APP-02 xong, trước đó lưu tạm vào file JSON cạnh `.env`).
- [ ] Xử lý đóng cửa sổ (`WM_DELETE_WINDOW`): gọi hook "có thay đổi chưa lưu?" của editor (qua sự kiện), dừng luồng nền, `db.close()`.
- [ ] Viết **`docs/ui-guide.md`**: cách thêm widget/view mới, cách dùng EventBus, bảng sự kiện + payload (là tài liệu cho cả nhóm).
- [ ] Thêm `FilterState` dùng chung (đã có trong khung: `ui/filter_state.py`) vào luồng khởi tạo nếu cần chỉnh.

#### Tiêu chí hoàn thành
- [ ] `python main.py` mở cửa sổ, menu hoạt động (mục chưa có tính năng hiện thông báo "Sắp có" thay vì lỗi).
- [ ] Mọi phím tắt hoạt động và hiển thị ở menu; `test_app_builds_and_shows_every_view` vẫn qua.
- [ ] `docs/ui-guide.md` được ít nhất 2 thành viên đọc và xác nhận đủ để làm widget của họ.

#### Phụ thuộc
Không (ưu tiên số 1 của TV-05).

---

### `APP-04` — Logging, xử lý lỗi toàn cục và bộ decorator dùng chung
_Mốc: M1 - Nền tảng · Ước lượng: 2 ngày_

#### Công việc
- [ ] Rà soát `logging_setup.py`: định dạng, mức log theo module, che thông tin nhạy cảm bằng `logging.Filter` (mật khẩu, hash, token), `RotatingFileHandler` an toàn trên Windows; test không nhân đôi handler.
- [ ] `utils/decorators.py` (có type hint đầy đủ bằng `ParamSpec`/`TypeVar`, giữ metadata bằng `functools.wraps`):
  - `@log_call(level)` — log tên hàm, thời gian chạy; **không** log tham số nhạy cảm.
  - `@retry(times, delay, exceptions, backoff)` — chỉ thử lại lỗi tạm thời (`DatabaseError` do mất kết nối); tiêm hàm `sleep` để test không chờ thật.
  - `@require_login(session_attr)` cho method của service.
  - `@debounce(ms)` cho callback UI dùng `widget.after`/`after_cancel` (hoặc lớp `Debouncer`).
- [ ] `NotesApp._on_unhandled_error` (đã có khung, bật `report_callback_exception`): ghi log đầy đủ traceback, hiển thị `messagebox` thân thiện; `NotesAppError` hiện đúng thông điệp, lỗi lạ hiện thông điệp chung + mã tham chiếu trong log. Thêm `sys.excepthook` và `threading.excepthook` cho luồng nền.
- [ ] Hộp thoại "Báo lỗi" có nút "Sao chép chi tiết" (không chứa dữ liệu nhạy cảm).
- [ ] Tài liệu ngắn `docs/error-handling.md`: phân cấp `NotesAppError`, ai bắt ở đâu, ví dụ.
- [ ] Unit test cho từng decorator (`pytest`, `caplog`, `monkeypatch`).

#### Tiêu chí hoàn thành
- [ ] Cố ý gây lỗi trong một callback nút → ứng dụng không sập, có hộp thoại + dòng log đầy đủ.
- [ ] Coverage `decorators.py` ≥ 90%; không có `print` trong mã nguồn.
- [ ] Các thành viên khác dùng được `@retry`/`@debounce` (NOTE-05, ORG-04, DB-03) — thông báo trong kênh nhóm khi merge.

#### Phụ thuộc
Không (ưu tiên cao: nhiều issue khác dùng decorator).

---

### `APP-05` — Chiến lược kiểm thử: fixture dùng chung, fake repository, ngưỡng coverage
_Mốc: M1 - Nền tảng · Ước lượng: 2 ngày_

#### Bối cảnh
Mọi service phải unit test được **không cần MySQL**. Cần bộ công cụ test dùng chung để 5 người không viết lại fake riêng.

#### Công việc
- [ ] `tests/fakes.py`: `FakeUserRepository`, `FakeNoteRepository`, `FakeNotebookRepository`, `FakeTagRepository` (dùng dict trong bộ nhớ, **cùng chữ ký** với repo thật, tôn trọng cách ly `user_id` và ném cùng loại exception) + test cho chính các fake (để fake không "nói dối").
- [ ] `tests/factories.py`: hàm tạo nhanh `make_user()`, `make_note()`, `make_notebook()`, `make_tag()`.
- [ ] `tests/conftest.py`: fixture `session` (đã đăng nhập), `services` (container lắp bằng fake), `frozen_clock` (đồng hồ có thể tiêm).
- [ ] Fixture integration (phối hợp TV-01/DB-05): DB test sạch cho mỗi phiên; quy ước dọn dữ liệu.
- [ ] Hướng dẫn `docs/testing.md`: cách viết test cho service/repository/UI, quy tắc đặt tên (`test_<hàm>_<tình huống>_<kết quả>`), khi nào dùng mock, cách chạy `pytest -m "not integration"`, `--cov`.
- [ ] Thiết lập ngưỡng coverage (`--cov-fail-under=70`, loại `ui/`) trong CI cùng TV-01.
- [ ] Kiểm thử GUI tối thiểu: helper tạo `NotesApp` ẩn (`withdraw()`), `update_idletasks()`, tự bỏ qua khi không có màn hình (đã có mẫu trong `test_smoke.py`).

#### Tiêu chí hoàn thành
- [ ] TV-02/03/04 dùng được fake trong test của họ chỉ bằng `from tests.fakes import ...` (hoặc qua fixture).
- [ ] `pytest -m "not integration"` chạy < 30 giây.
- [ ] `docs/testing.md` được review bởi ít nhất 2 thành viên.

#### Phụ thuộc
Chữ ký repository trong khung (đã có); cập nhật fake khi chữ ký đổi.

---

### `APP-02` — Giao diện sáng/tối và Cài đặt người dùng
_Mốc: M2 - Tính năng lõi · Ước lượng: 2,5 ngày_

#### Công việc
- [ ] `SettingsService` (`get/set/all`): lưu vào bảng `user_settings` (cột JSON), rơi về `DEFAULT_SETTINGS`; kiểm tra khoá hợp lệ/kiểu giá trị (`theme` ∈ {light, dark}, `font_size` 8–24, `autosave_seconds` 1–60); `INSERT ... ON DUPLICATE KEY UPDATE`.
- [ ] `ui/theme.py`: hoàn thiện `apply_theme` cho **mọi** widget ttk và cả widget `tk.*` không theo `ttk.Style` (`Text`, `Listbox`, `Canvas`, `Menu`); cung cấp `theme.palette(name)` để widget của người khác lấy màu.
- [ ] Đổi theme **tức thì** không cần khởi động lại: phát `Events.THEME_CHANGED`; widget `tk.*` đăng ký để tự đổi màu.
- [ ] Hộp thoại **Cài đặt** (`Toplevel`): giao diện (sáng/tối/theo hệ điều hành — tuỳ chọn), cỡ chữ, thời gian tự lưu, "Xác nhận trước khi xoá"; nút "Khôi phục mặc định".
- [ ] Áp dụng cài đặt ngay sau khi đăng nhập (theme của từng người dùng).
- [ ] Đạt tương phản chữ/nền ≥ 4.5:1 ở cả hai theme (ghi bảng kiểm tra).
- [ ] Unit test `SettingsService` (mock `Database`); test palette đủ khoá cho hai theme.

#### Tiêu chí hoàn thành
- [ ] Đổi theme: toàn bộ cửa sổ (kể cả hộp thoại, menu, vùng soạn thảo) đổi đúng, không còn mảng trắng/đen lạc màu.
- [ ] Hai tài khoản có cài đặt độc lập, giữ nguyên sau khi khởi động lại.
- [ ] Ảnh chụp 2 theme của màn hình chính trong PR.

#### Phụ thuộc
DB-03, AUTH-03 (có `current_user`), APP-01.

---

### `APP-03` — Xuất / Nhập ghi chú (JSON, Markdown, CSV)
_Mốc: M3 - Hoàn thiện & tích hợp · Ước lượng: 3 ngày_

#### Công việc
- [ ] `ExportService.iter_all_notes()` là **generator** duyệt theo trang (gọi `list_notes` lặp, gồm cả lưu trữ; thùng rác tuỳ chọn) — không nạp toàn bộ vào RAM.
- [ ] `export_json(path)`: gồm sổ tay, thẻ, ghi chú (có `schema_version`, thời gian dạng ISO-8601 UTC); ghi qua file tạm rồi đổi tên (`os.replace`) để không hỏng file cũ nếu lỗi giữa chừng.
- [ ] `export_markdown(directory)`: mỗi ghi chú một `.md` có front matter YAML (tiêu đề, thẻ, ngày); tên file an toàn (loại ký tự cấm trên Windows, chống trùng, giới hạn độ dài, tên dành riêng như `CON`).
- [ ] `export_csv(path)`: UTF-8 **có BOM** để Excel đọc đúng tiếng Việt; escape đúng dấu phẩy/xuống dòng/ngoặc kép (dùng module `csv`).
- [ ] `import_json(path)`: kiểm tra `schema_version` và cấu trúc **trước khi ghi**; tạo sổ tay/thẻ còn thiếu (tái dùng bằng tên); bỏ qua bản trùng (cùng tiêu đề + nội dung + ngày tạo); toàn bộ trong **một transaction** — lỗi thì không nhập gì; trả về số liệu (nhập/bỏ qua).
- [ ] UI (menu Tệp → Xuất/Nhập): hộp thoại chọn định dạng/đường dẫn (`filedialog`), **thanh tiến trình** và nút Huỷ; chạy ở luồng nền, kết quả về `after`; thông báo tổng kết.
- [ ] Unit test: round-trip (xuất rồi nhập vào user khác cho kết quả y hệt), file hỏng, file cực lớn, tên file nguy hiểm (`../../x`, `a:b`, `CON`), tiếng Việt/emoji.

#### Tiêu chí hoàn thành
- [ ] Xuất 1.000 ghi chú không tăng RAM đáng kể (đo bằng `tracemalloc`, ghi vào PR).
- [ ] Nhập file JSON do chính ứng dụng xuất ra vào tài khoản trống → dữ liệu giống hệt.
- [ ] File nhập sai định dạng không làm thay đổi CSDL; thông báo lỗi nói rõ lý do.

#### Phụ thuộc
NOTE-02, ORG-01, ORG-02, APP-01.

#### Báo cáo
Mục "Xử lý dữ liệu lớn": generator, tính nguyên tử khi ghi file, transaction khi nhập.

---

### `OPS-02` — Báo cáo bài tập lớn và tài liệu hướng dẫn sử dụng
_Mốc: M4 - Báo cáo & bảo vệ · Ước lượng: 4 ngày_

#### Công việc
- [ ] Dựng khung báo cáo `docs/report/` (Markdown → xuất PDF/Word theo mẫu của giảng viên): 1) Giới thiệu & mục tiêu, 2) Phân tích yêu cầu (use case, yêu cầu phi chức năng), 3) Thiết kế (kiến trúc phân tầng, ERD, luồng dữ liệu, thiết kế giao diện), 4) Hiện thực (kỹ thuật Python nâng cao đã dùng — bảng ở `docs/architecture.md` §2, kèm đoạn code + giải thích), 5) Kiểm thử (kết quả `docs/test-plan.md`, coverage), 6) Hướng dẫn cài đặt & sử dụng, 7) Đánh giá, hạn chế, hướng phát triển, 8) Phân công & đóng góp từng thành viên, Phụ lục (tài liệu tham khảo).
- [ ] **Phần của từng người** (đã nêu ở mục "Báo cáo" trong issue của họ): TV-01 CSDL + tích hợp/kiểm thử; TV-02 bảo mật xác thực + giao diện đăng nhập; TV-03 ghi chú, đa luồng/tự lưu; TV-04 tìm kiếm, tổ chức dữ liệu; TV-05 vỏ ứng dụng, logging/decorator, xuất nhập, tổng hợp.
- [ ] Chụp **ảnh màn hình** đầy đủ các chức năng (cả theme sáng/tối) vào `docs/report/images/`.
- [ ] Sơ đồ: ERD, kiến trúc, sơ đồ tuần tự cho 3 luồng chính (đăng nhập, lưu ghi chú, tìm kiếm) bằng Mermaid.
- [ ] `docs/user-guide.md`: hướng dẫn người dùng cuối (có ảnh), danh sách phím tắt, câu hỏi thường gặp.
- [ ] Cập nhật `README.md` bản cuối: giới thiệu, ảnh demo, cài đặt, chạy, test, cấu trúc, thành viên.
- [ ] Soát chính tả/định dạng toàn bộ; mọi thành viên đọc chéo ít nhất một phần của người khác.
- [ ] Trích dẫn nguồn đúng chuẩn cho mọi tài liệu/mã tham khảo bên ngoài.

#### Tiêu chí hoàn thành
- [ ] Báo cáo đủ các mục, đúng mẫu yêu cầu; không còn mục "TODO"/placeholder.
- [ ] Một người ngoài nhóm làm theo `user-guide.md` + README chạy được ứng dụng.

#### Phụ thuộc
OPS-01 (kết quả kiểm thử); các phần viết bắt đầu từ M3.
