---
title: TV02 - Multi-View UI Development
issue: 2
labels: owner:tv-02, type:assignment
milestone: Bài tập lớn
---

**Người phụ trách:** TV-02 · **Phạm vi:** Người dùng, băm mật khẩu, màn hình đăng nhập/đăng ký, hồ sơ.

> Đây là **issue duy nhất của TV-02**. Mỗi *nhiệm vụ* bên dưới có mã riêng (vd. `AUTH-01`) — mã này xuất hiện trong tên nhánh,
> trong `TODO(...)`/`NotImplementedError("...")` của mã nguồn và trong tiêu đề PR. Cách nhận và làm việc: xem issue **#8 [HƯỚNG DẪN] Cách nhận và làm việc với issue**.
> Tiến độ của TV-02 = số ô đã tick / tổng số ô trong issue này (GitHub tự hiển thị).

## Danh sách nhiệm vụ

| Mã | Nhiệm vụ | Mốc | Ước lượng |
|---|---|---|---|
| `AUTH-01` | UserRepository: truy vấn người dùng và theo dõi đăng nhập sai | M1 - Nền tảng | 1 ngày |
| `AUTH-02` | AuthService + băm mật khẩu + bộ kiểm tra dữ liệu | M2 - Tính năng lõi | 2,5 ngày |
| `AUTH-03` | Màn hình Đăng nhập / Đăng ký và luồng phiên | M2 - Tính năng lõi | 2 ngày |
| `AUTH-04` | Hồ sơ cá nhân và đổi mật khẩu | M3 - Hoàn thiện & tích hợp | 1,5 ngày |
| `STR-02` | (Mở rộng) Đóng gói thành file .exe bằng PyInstaller | Stretch - Mở rộng | 2 ngày |

Nhiệm vụ thuộc **Stretch** chỉ làm khi các mốc M1–M3 đã ổn định.

---

### `AUTH-01` — UserRepository: truy vấn người dùng và theo dõi đăng nhập sai
_Mốc: M1 - Nền tảng · Ước lượng: 1 ngày_

#### Bối cảnh
Hiện thực `repositories/user_repository.py` (đang `NotImplementedError("AUTH-01")`). Repository chỉ chứa SQL,
không băm mật khẩu, không quyết định khoá tài khoản (đó là việc của `AuthService`).

#### Công việc
- [ ] `insert(...)`: INSERT tham số hoá, trả `User` đầy đủ; trùng username/email → `DuplicateError` (thông báo nói rõ trường nào trùng).
- [ ] `get_by_id`, `get_by_username_or_email` (một truy vấn, không phân biệt hoa/thường nhờ collation).
- [ ] `update_profile`, `update_password_hash`.
- [ ] `record_failed_login(user_id, locked_until)` (tăng bộ đếm **nguyên tử** bằng `SET n = n + 1`, trả giá trị mới) và `record_successful_login` (reset + `last_login_at`).
- [ ] Dùng `User.from_row`; không `SELECT *` ở chỗ không cần `password_hash`.
- [ ] Unit test với `Database` giả (mock) + integration test (`@pytest.mark.integration`).

#### Tiêu chí hoàn thành
- [ ] Tất cả phương thức có test; không có SQL nối chuỗi.
- [ ] Hai lần `insert` cùng email khác hoa/thường → `DuplicateError`.
- [ ] Không thay đổi chữ ký public (nếu cần thêm hàm, thêm chứ không đổi).

#### Phụ thuộc
DB-01 (schema, đã có bản nháp), DB-03 (chỉ để chạy integration test).

---

### `AUTH-02` — AuthService + băm mật khẩu + bộ kiểm tra dữ liệu
_Mốc: M2 - Tính năng lõi · Ước lượng: 2,5 ngày_

#### Bối cảnh
Đăng ký/đăng nhập an toàn là nền của ứng dụng đa người dùng. Chỉ dùng thư viện chuẩn (`hashlib`, `secrets`, `hmac`).

#### Công việc
- [ ] `utils/security.py`: `hash_password` (PBKDF2-HMAC-SHA256, salt 16 byte ngẫu nhiên, ≥ 310.000 vòng; định dạng `pbkdf2_sha256$iter$salt_b64$hash_b64`), `verify_password` (`hmac.compare_digest`, trả `False` nếu chuỗi hỏng), `needs_rehash`.
- [ ] `utils/validators.py`: `validate_username` (3–50, `[A-Za-z0-9_.]`), `validate_email`, `validate_password` (≥ 8 ký tự, có chữ và số), `validate_hex_color` — trả giá trị đã chuẩn hoá hoặc ném `ValidationError(message, field=...)` với thông báo tiếng Việt.
- [ ] `AuthService.register`: validate → băm → `UserRepository.insert`.
- [ ] `AuthService.login`: tìm theo username/email; sai → `AuthenticationError("Tên đăng nhập hoặc mật khẩu không đúng")` — **cùng một thông điệp** dù tài khoản có tồn tại hay không; sai ≥ 5 lần liên tiếp → khoá 15 phút (`AccountLockedError` có `locked_until`); đúng → reset bộ đếm, `needs_rehash` thì băm lại, `SessionManager.start(user)`.
- [ ] `logout()` → `SessionManager.end()`.
- [ ] Không bao giờ log mật khẩu hay hash.
- [ ] Unit test đầy đủ bằng fake `UserRepository` (không cần MySQL): đăng ký hợp lệ/trùng/sai định dạng; đăng nhập đúng/sai/khoá/hết khoá; hash khác nhau cho cùng mật khẩu; `verify` với dữ liệu hỏng.

#### Tiêu chí hoàn thành
- [ ] Coverage `utils/security.py`, `utils/validators.py`, `auth_service.py` ≥ 90%.
- [ ] Test chứng minh thời điểm khoá/mở khoá dùng thời gian có thể tiêm vào (không `sleep` thật) — gợi ý: tham số `now: Callable[[], datetime]`.
- [ ] Không còn `NotImplementedError("AUTH-02")`.

#### Phụ thuộc
AUTH-01 (có thể dùng fake repo để làm trước).

#### Báo cáo
Mục "Bảo mật xác thực": vì sao PBKDF2 + salt, chống dò mật khẩu, chống liệt kê tài khoản.

---

### `AUTH-03` — Màn hình Đăng nhập / Đăng ký và luồng phiên
_Mốc: M2 - Tính năng lõi · Ước lượng: 2 ngày_

#### Bối cảnh
`ui/views/login_view.py` và `register_view.py` hiện là khung chờ (có nút `[DEV] Vào màn hình chính` tạm thời).
UI chỉ gọi `ctx.services.auth` và bắt `NotesAppError`.

#### Công việc
- [ ] `LoginView`: ô tên đăng nhập/email, mật khẩu (ẩn ký tự, nút hiện/ẩn), "Đăng nhập" (phím Enter), liên kết sang Đăng ký; focus tự động vào ô đầu.
- [ ] `RegisterView`: username, email, họ tên hiển thị, mật khẩu + nhập lại; kiểm tra **ngay khi rời ô** và hiển thị lỗi **cạnh từng ô** (dùng `ValidationError.field`).
- [ ] Nút bị vô hiệu hoá trong lúc xử lý; **không đơ giao diện** nếu DB chậm (chạy gọi service ở luồng nền + `after()` hoặc ít nhất hiện con trỏ chờ — nêu rõ cách chọn trong PR).
- [ ] Hiển thị `AccountLockedError` kèm thời điểm mở khoá; lỗi kết nối DB hiện thông báo thân thiện + nút "Thử lại" (dùng `db.ping()`).
- [ ] Đăng nhập thành công → `bus.publish(Events.USER_LOGGED_IN, user=user)` → `nav.show("main")`; gọi `notes.purge_expired_trash()` (NOTE-02) khi đã có.
- [ ] Đăng xuất (hàm dùng chung cho menu của APP-01): `auth.logout()`, `Events.USER_LOGGED_OUT`, `nav.reset()` rồi về `login`; xoá nội dung ô mật khẩu.
- [ ] **Xoá** nút `[DEV] Vào màn hình chính`.
- [ ] Hỗ trợ điều hướng bàn phím (Tab/Enter) và đọc rõ trên cả theme sáng/tối.

#### Tiêu chí hoàn thành
- [ ] Đăng ký → đăng nhập → vào được màn hình chính với dữ liệu của chính tài khoản đó; đăng xuất không để lại ghi chú của người trước.
- [ ] Mọi lỗi (sai mật khẩu, trùng email, mật khẩu yếu, mất kết nối, bị khoá) đều có thông báo rõ ràng, không văng traceback.
- [ ] Có ảnh chụp 3 trạng thái (bình thường, lỗi ô nhập, bị khoá) đính vào PR.
- [ ] Danh sách kiểm thử thủ công (≥ 10 bước) ghi trong PR.

#### Phụ thuộc
AUTH-02, APP-01 (ViewManager/menu).

---

### `AUTH-04` — Hồ sơ cá nhân và đổi mật khẩu
_Mốc: M3 - Hoàn thiện & tích hợp · Ước lượng: 1,5 ngày_

#### Công việc
- [ ] `AuthService.change_password(old, new)`: xác minh mật khẩu cũ, validate mật khẩu mới (khác mật khẩu cũ), băm lại, cập nhật; sai mật khẩu cũ → `AuthenticationError` (và tính vào bộ đếm sai như đăng nhập).
- [ ] `AuthService.update_profile(display_name, email)`: validate, kiểm tra trùng email với người khác, cập nhật `session.current_user` để UI thấy tên mới ngay.
- [ ] `ui/views/profile_dialog.py` (`tk.Toplevel` modal): sửa tên hiển thị/email; tab đổi mật khẩu (3 ô); nút Lưu/Huỷ; mở từ menu **Tài khoản** (phối hợp APP-01).
- [ ] Hiển thị thống kê tài khoản: ngày tạo, lần đăng nhập gần nhất, số ghi chú/sổ tay/thẻ (dùng service sẵn có).
- [ ] (Tuỳ chọn) Xoá tài khoản: yêu cầu nhập lại mật khẩu + gõ `XOA` để xác nhận; xoá user (FK cascade) rồi đăng xuất.
- [ ] Unit test cho 2 hàm service (fake repo).

#### Tiêu chí hoàn thành
- [ ] Đổi mật khẩu xong: đăng xuất → đăng nhập bằng mật khẩu cũ thất bại, mật khẩu mới thành công.
- [ ] Thanh tiêu đề/thanh trạng thái cập nhật tên hiển thị ngay sau khi lưu.
- [ ] Coverage hai hàm mới ≥ 90%.

#### Phụ thuộc
AUTH-02, AUTH-03, APP-01.

---

### `STR-02` — (Mở rộng) Đóng gói thành file .exe bằng PyInstaller
_Mốc: Stretch - Mở rộng · Ước lượng: 2 ngày_

#### Công việc
- [ ] File `packaging/notes_app.spec` PyInstaller (windowed, không console), đưa kèm `sql/migrations/*`; tìm file qua `sys._MEIPASS` khi chạy bản đóng gói (sửa `MIGRATIONS_DIR` cho đúng cả hai chế độ).
- [ ] Màn hình cấu hình lần đầu: nếu thiếu `.env`, hiện hộp thoại nhập host/port/user/mật khẩu/tên DB, kiểm tra kết nối, lưu cấu hình vào thư mục dữ liệu người dùng (`%APPDATA%`), **không** nhúng mật khẩu trong exe.
- [ ] Tự chạy migration khi khởi động nếu DB trống (hỏi xác nhận).
- [ ] Biểu tượng ứng dụng, tên cửa sổ, thông tin phiên bản (`__version__`).
- [ ] Script `scripts/build_exe.ps1` + hướng dẫn trong README; thử trên **máy Windows chưa cài Python**.
- [ ] (Tuỳ chọn) workflow GitHub Actions build artifact khi gắn tag `v*`.

#### Tiêu chí hoàn thành
- [ ] File `.exe` chạy được trên máy sạch (chỉ cần MySQL), qua đầy đủ kịch bản đăng ký → tạo ghi chú.
- [ ] Không có mật khẩu/secret nào trong gói.

#### Phụ thuộc
DB-04, OPS-01.
