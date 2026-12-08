---
title: TV01 - Database Architecture
issue: 1
labels: owner:tv-01, type:assignment
milestone: Bài tập lớn
---

**Người phụ trách:** TV-01 · **Phạm vi:** Schema, kết nối MySQL, migration, CI, tích hợp & kiểm thử end-to-end.

> Đây là **issue duy nhất của TV-01**. Mỗi *nhiệm vụ* bên dưới có mã riêng (vd. `DB-01`) — mã này xuất hiện trong tên nhánh,
> trong `TODO(...)`/`NotImplementedError("...")` của mã nguồn và trong tiêu đề PR. Cách nhận và làm việc: xem issue **#8 [HƯỚNG DẪN] Cách nhận và làm việc với issue**.
> Tiến độ của TV-01 = số ô đã tick / tổng số ô trong issue này (GitHub tự hiển thị).

## Danh sách nhiệm vụ

| Mã | Nhiệm vụ | Mốc | Ước lượng |
|---|---|---|---|
| `DB-01` | Hoàn thiện schema MySQL và tài liệu ERD | M1 - Nền tảng | 2 ngày |
| `DB-03` | Module kết nối MySQL: connection pool, transaction, bọc lỗi | M1 - Nền tảng | 2 ngày |
| `DB-04` | Migration runner và BaseRepository dùng chung | M1 - Nền tảng | 1,5 ngày |
| `DB-05` | CI: lint + test + job integration với MySQL service | M1 - Nền tảng | 1 ngày |
| `DB-02` | Tạo dữ liệu mẫu (seed) và truy vấn kiểm định | M2 - Tính năng lõi | 1,5 ngày |
| `OPS-01` | Tích hợp toàn hệ thống, kiểm thử end-to-end và sửa lỗi | M3 - Hoàn thiện & tích hợp | 4 ngày |

Nhiệm vụ thuộc **Stretch** chỉ làm khi các mốc M1–M3 đã ổn định.

---

### `DB-01` — Hoàn thiện schema MySQL và tài liệu ERD
_Mốc: M1 - Nền tảng · Ước lượng: 2 ngày_

#### Bối cảnh
Khung xương đã có bản nháp `sql/migrations/001_init.sql` (7 bảng: `users`, `notebooks`, `notes`, `tags`, `note_tags`,
`note_versions`, `user_settings`). Đây là **hợp đồng dữ liệu** của cả nhóm nên cần được rà soát kỹ, chốt sớm trong
tuần 1, sau đó chỉ thay đổi bằng migration mới.

#### Công việc
- [ ] Rà soát từng bảng/cột/kiểu dữ liệu/độ dài với yêu cầu của 4 thành viên còn lại (họp 30 phút, ghi biên bản vào PR).
- [ ] Chạy thử `00_create_database.sql` + `001_init.sql` trên MySQL 8.0 sạch, sửa mọi lỗi cú pháp/tương thích.
- [ ] Bổ sung ràng buộc `CHECK` hợp lý (vd. `color` đúng dạng `#RRGGBB`, `CHAR_LENGTH(TRIM(name)) > 0`, `version_no > 0`).
- [ ] Kiểm tra chỉ mục bằng `EXPLAIN` cho 4 truy vấn: danh sách ghi chú theo user, theo sổ tay, theo thẻ, tìm FULLTEXT; ghi kết quả vào `docs/database.md`.
- [ ] Xác nhận hành vi khoá ngoại: xoá user → xoá sạch dữ liệu; xoá sổ tay → ghi chú về Inbox; xoá thẻ → gỡ khỏi ghi chú.
- [ ] Cập nhật sơ đồ ERD (Mermaid) trong `docs/database.md` cho khớp schema cuối cùng; thêm từ điển dữ liệu (bảng: tên cột, kiểu, ý nghĩa).
- [ ] Thông báo cả nhóm khi "đóng băng schema v1" (gắn tag `schema-v1` trên commit).

#### Tiêu chí hoàn thành
- [ ] Chạy 2 file SQL trên MySQL 8.0 sạch: không lỗi, không cảnh báo.
- [ ] Tìm "ghi chu" khớp "Ghi chú" (kiểm chứng bằng một truy vấn mẫu trong PR).
- [ ] `docs/database.md` có ERD + từ điển dữ liệu + kết quả `EXPLAIN`.
- [ ] Được ít nhất 2 thành viên khác approve PR.

#### Phụ thuộc
Không. Phối hợp với TV-03 (notes), TV-04 (notebooks/tags, FULLTEXT), TV-02 (users).

#### Báo cáo
Viết mục "Thiết kế cơ sở dữ liệu" (ERD, chuẩn hoá 3NF, lý do chọn collation/chỉ mục).

---

### `DB-03` — Module kết nối MySQL: connection pool, transaction, bọc lỗi
_Mốc: M1 - Nền tảng · Ước lượng: 2 ngày_

#### Bối cảnh
`src/notes_app/db/connection.py` hiện chỉ có **interface** (`NotImplementedError("DB-03")`). Cả nhóm đã viết repository
dựa trên chữ ký này nên **không đổi chữ ký** nếu chưa báo nhóm. Ưu tiên làm xong trong 3 ngày đầu.

#### Công việc
- [ ] Hiện thực `Database` bằng `mysql.connector.pooling.MySQLConnectionPool` (khởi tạo **lười** ở lần dùng đầu — `build_container()` không được chạm MySQL).
- [ ] `connection()`: context manager mượn/trả connection; `transaction()`: trả `cursor(dictionary=True)`, commit khi thành công, rollback khi có exception (rồi ném lại).
- [ ] `fetch_one`, `fetch_all`, `execute` (trả `lastrowid`/`rowcount`), `ping`, `close`.
- [ ] Thiết lập mỗi connection: `charset=utf8mb4`, `collation=utf8mb4_0900_ai_ci`, `time_zone` cố định (khuyến nghị lưu UTC, chuyển múi giờ ở UI), `autocommit=False`.
- [ ] Bọc lỗi: `mysql.connector.Error` → `DatabaseError` (thông báo thân thiện, log chi tiết); errno 1062 → `DuplicateError`; lỗi mất kết nối → thử lại tối đa 2 lần (dùng/viết decorator `@retry` phối hợp APP-04).
- [ ] Không bao giờ log mật khẩu DB hoặc giá trị tham số nhạy cảm.
- [ ] Unit test với `unittest.mock` (không cần MySQL) + integration test (đánh dấu `@pytest.mark.integration`): commit, rollback, duplicate, pool cạn.

#### Tiêu chí hoàn thành
- [ ] `python -c "from notes_app.bootstrap import build_container ..."` không kết nối MySQL; `db.ping()` trả `True/False` đúng.
- [ ] Test rollback chứng minh: lỗi giữa chừng không để lại dữ liệu nửa vời.
- [ ] Không rò rỉ connection: sau 100 vòng `with db.connection()` pool vẫn dùng được.
- [ ] Chữ ký trong `db/connection.py` giữ nguyên (hoặc đã thông báo + cập nhật mọi nơi dùng).

#### Phụ thuộc
DB-01 (để chạy integration test).

#### Gợi ý kỹ thuật
Dùng `contextlib.contextmanager`; `try/except/else/finally` rõ ràng để luôn trả connection về pool.

---

### `DB-04` — Migration runner và BaseRepository dùng chung
_Mốc: M1 - Nền tảng · Ước lượng: 1,5 ngày_

#### Bối cảnh
Cả nhóm sẽ thêm cột/bảng trong quá trình làm; cần cách áp dụng thay đổi schema có kiểm soát và thống nhất giữa các máy.
`BaseRepository` gom tiện ích chung để các repository của TV-02/03/04 không lặp code.

#### Công việc
- [ ] Hiện thực `db/migrations.py`: tự tạo bảng `schema_migrations(version, description, applied_at)`, đọc `sql/migrations/NNN_*.sql`, chạy các file chưa áp dụng theo thứ tự, mỗi file trong một transaction nếu có thể (lưu ý DDL của MySQL tự commit → ghi nhận phiên bản **sau** khi chạy thành công và báo lỗi rõ ràng nếu dở dang).
- [ ] Tách file SQL thành từng câu lệnh an toàn (không cắt nhầm `;` trong chuỗi/comment) — có test.
- [ ] CLI: `python -m notes_app.db.migrations [status|up]` (in phiên bản hiện tại / danh sách còn chờ / áp dụng).
- [ ] `BaseRepository` bổ sung: `_in_clause(ids) -> (placeholders, params)` (chống IN rỗng), `_page(limit, page)`, `_like_escape(text)` (escape `%`, `_`, `\`).
- [ ] Cập nhật README: lệnh khởi tạo DB bằng một dòng.

#### Tiêu chí hoàn thành
- [ ] Trên DB trống: `up` tạo đủ bảng; chạy lại `up` không làm gì; `status` đúng.
- [ ] Thêm file `002_test.sql` thử → chạy được; không sửa file đã áp dụng (phát hiện checksum đổi thì cảnh báo).
- [ ] Unit test cho tách câu lệnh và `_in_clause`/`_like_escape` ≥ 90% dòng.

#### Phụ thuộc
DB-03.

---

### `DB-05` — CI: lint + test + job integration với MySQL service
_Mốc: M1 - Nền tảng · Ước lượng: 1 ngày_

#### Bối cảnh
`.github/workflows/ci.yml` đã chạy `ruff` + `pytest` (unit). Cần thêm kiểm thử tích hợp với MySQL thật và bảo vệ nhánh `main`.

#### Công việc
- [ ] Thêm job `integration` dùng `services: mysql: image: mysql:8.0` (health check), tạo `notes_app_test_db`, chạy migration rồi `pytest -m integration`.
- [ ] Đặt `NOTES_TEST_DB_*` qua `env:` của job (mật khẩu test dùng GitHub Secret hoặc giá trị giả cho container tạm).
- [ ] Upload báo cáo coverage (artifact), đặt ngưỡng `--cov-fail-under=70` cho `src/notes_app` (loại `ui/`).
- [ ] Cấu hình **branch protection** cho `main` (cần quyền admin repo): bắt buộc PR, 1 review, CI xanh, cấm push thẳng.
- [ ] Thêm badge CI vào `README.md`.
- [ ] Viết `tests/integration/conftest.py`: fixture tạo schema sạch cho mỗi phiên test, `db` fixture, dọn dữ liệu sau từng test.

#### Tiêu chí hoàn thành
- [ ] PR thử có lỗi lint → CI đỏ; sửa → CI xanh.
- [ ] Integration job chạy được cả khi chưa có test nào (không fail vì "no tests").
- [ ] Không còn `TODO(DB-05)` trong `ci.yml`.

#### Phụ thuộc
DB-03, DB-04.

---

### `DB-02` — Tạo dữ liệu mẫu (seed) và truy vấn kiểm định
_Mốc: M2 - Tính năng lõi · Ước lượng: 1,5 ngày_

#### Bối cảnh
Cả nhóm cần dữ liệu thật để làm UI, phân trang, tìm kiếm và demo. Dữ liệu phải phản ánh các trường hợp biên
(tiếng Việt có dấu, ghi chú dài, tiêu đề rỗng, ghi chú trong thùng rác...).

#### Công việc
- [ ] Viết `scripts/seed.py` (hoặc `sql/seed/seed_sample.sql`) tạo: 3 user (mật khẩu băm bằng `utils.security.hash_password`), 5–8 sổ tay/user, 15–20 thẻ/user, **≥ 300 ghi chú** trải trên 6 tháng, ~10% ghim, ~10% lưu trữ, ~5% trong thùng rác (một vài cái quá 30 ngày).
- [ ] Nội dung đa dạng: tiếng Việt có dấu, emoji, ghi chú rất dài (~50.000 ký tự), tiêu đề rỗng, ký tự đặc biệt (`'`, `"`, `%`, `\`, `<script>`), nhiều dòng.
- [ ] Gán thẻ ngẫu nhiên (0–4 thẻ/ghi chú), tạo vài `note_versions` cho một số ghi chú.
- [ ] Script **idempotent** và có cờ `--reset` (xoá dữ liệu mẫu rồi tạo lại); từ chối chạy `--reset` nếu tên DB không chứa `test` hoặc `dev` trừ khi có `--force`.
- [ ] Viết `sql/verify_queries.sql`: đếm theo bảng, ghi chú mồ côi, kiểm tra `note_tags` chéo user (phải bằng 0).
- [ ] Ghi tài khoản demo vào `docs/database.md` (username + mật khẩu demo — chỉ dùng cho dữ liệu mẫu).

#### Tiêu chí hoàn thành
- [ ] Chạy lại script nhiều lần không lỗi, không nhân đôi dữ liệu.
- [ ] `verify_queries.sql` cho kết quả đúng như kỳ vọng được ghi trong file.
- [ ] Thống kê số bản ghi ghi trong README của thư mục `sql/seed/`.

#### Phụ thuộc
DB-01 (schema), AUTH-02 (hàm băm mật khẩu — có thể dùng tạm hash cố định rồi thay sau).

---

### `OPS-01` — Tích hợp toàn hệ thống, kiểm thử end-to-end và sửa lỗi
_Mốc: M3 - Hoàn thiện & tích hợp · Ước lượng: 4 ngày_

#### Bối cảnh
Sau khi các nhánh tính năng được merge, cần đảm bảo chúng hoạt động **cùng nhau** trên dữ liệu thật và không có lỗi chéo.

#### Công việc
- [ ] Dựng DB sạch từ README (kiểm chứng hướng dẫn cài đặt trên **máy chưa từng chạy dự án**; sửa README nếu thiếu).
- [ ] Kịch bản E2E thủ công (≥ 25 bước, ghi ở `docs/test-plan.md`, mỗi bước có kết quả mong đợi): đăng ký → đăng nhập → tạo sổ tay/thẻ → viết ghi chú → tự lưu → tìm kiếm/lọc → ghim/lưu trữ/xoá/khôi phục → lịch sử → xuất/nhập → đổi theme → đổi mật khẩu → đăng xuất → đăng nhập tài khoản khác (không thấy dữ liệu của người trước).
- [ ] Kiểm thử **cách ly dữ liệu** giữa 2 tài khoản trên mọi màn hình; thử bơm dữ liệu độc (`'; DROP`, `<script>`, chuỗi 1MB, emoji, `\0`).
- [ ] Kiểm thử chịu tải nhẹ: 5.000 ghi chú seed → thời gian mở app, cuộn, tìm kiếm; ghi số đo, mở issue cho điểm chậm.
- [ ] Kiểm thử lỗi hạ tầng: tắt MySQL giữa chừng, sai mật khẩu DB, thiếu `.env`, DB chưa migrate — thông báo phải rõ ràng, không treo/sập.
- [ ] Chạy trên **Windows và một HĐH khác** (hoặc 2 phiên bản Python 3.10/3.12) nếu có thể.
- [ ] Tạo issue `bug` cho từng lỗi tìm thấy (template Báo lỗi), phân cho đúng chủ module; theo dõi tới khi đóng; không còn bug mức cao khi sang M4.
- [ ] Viết ≥ 5 test integration tự động đi qua nhiều tầng (service + repository + MySQL thật) trong `tests/integration/test_e2e_flows.py`.
- [ ] Gỡ mọi `TODO(<MÃ>)`/`NotImplementedError` còn sót; `grep` kiểm tra.

#### Tiêu chí hoàn thành
- [ ] `docs/test-plan.md` chạy đủ, tất cả bước PASS (hoặc bug còn lại đều ghi rõ, mức thấp).
- [ ] CI xanh trên `main`, coverage ≥ 70%.
- [ ] Gắn tag `v1.0.0-rc1` khi sẵn sàng sang giai đoạn báo cáo.

#### Phụ thuộc
Hầu hết issue M1–M3.
