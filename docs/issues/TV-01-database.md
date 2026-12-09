---
title: TV-01: Database Architect — Độc lập hoàn toàn ở tầng lưu trữ (17 SP)
issue: 1
labels: owner:tv-01, type:assignment
milestone: Bài tập lớn
---

**Người phụ trách:** TV-01 · **Vai trò:** Database Architect (17 SP) · **Phạm vi:** toàn bộ tầng lưu trữ, độc lập với các thành viên khác.

> Đây là **issue duy nhất của TV-01**. Mỗi *nhiệm vụ* có mã riêng (vd. `DB-02`) — mã xuất hiện trong tên nhánh, trong
> `TODO(...)`/`NotImplementedError("...")` của mã nguồn và trong tiêu đề PR. Cách nhận và làm việc: xem issue
> **#8 [HƯỚNG DẪN] Cách nhận và làm việc với issue**. Tiến độ = số ô đã tick / tổng số ô (GitHub tự hiển thị).

**Nhiệm vụ cốt lõi (theo tài liệu Chia việc):** thiết kế toàn bộ cơ sở dữ liệu quan hệ ngay từ đầu dự án, tạo script khởi tạo
bảng, ràng buộc khoá ngoại, đánh chỉ mục (với MySQL 8: *multi-valued index* / generated column thay cho GIN của PostgreSQL)
và bộ dữ liệu mẫu (Mock Seed Data) khoảng **500 bản ghi** để các thành viên khác dùng chung.

> **Hiện trạng:** thư mục [`database/`](../../database) đã có bản bàn giao đầu tiên (schema 15 bảng, 574 bản ghi mẫu, truy vấn
> kiểm định, tài liệu ERD). Các nhiệm vụ DB-01…04 dưới đây là **rà soát đối chiếu từng tiêu chí chấp nhận (AC)** với bản đó và
> bổ sung chỗ thiếu — chưa tick ô nào cho tới khi đã kiểm chứng trên MySQL thật. DB nền tảng dùng **MySQL 8.0.17+**
> (tài liệu khuyến nghị PostgreSQL; nhóm đã chọn MySQL — nếu muốn đổi, báo cả nhóm trước).

## Danh sách nhiệm vụ

| Mã | Nhiệm vụ | Mốc | SP |
|---|---|---|---|
| `DB-01` | Nhóm bảng lõi (EP-01): databases, pages, property_definitions, property_values, page_blocks | M1 - Nền tảng | 5 |
| `DB-02` | Nhóm bảng góc nhìn (EP-02 & EP-03): database_views | M1 - Nền tảng | 3 |
| `DB-03` | Nhóm bảng quan hệ (EP-04): page_relations, task_dependencies, parent_page_id | M1 - Nền tảng | 4 |
| `DB-04` | Nhóm bảng tự động hoá (EP-05): database_templates, recurring_schedules, database_automations | M1 - Nền tảng | 3 |
| `DB-05` | (Kỹ thuật kèm theo) Lớp truy cập Python `db/connection.py` cho TV-04/TV-05 | M1 - Nền tảng | 2 |

> `DB-05` không nằm trong tài liệu Chia việc; nhóm thêm vào vì khung mã cần một chủ sở hữu cho `Database` (pool + transaction).
> Tổng 17 SP.

---

### `DB-01` — Nhóm bảng lõi (EP-01)
_Mốc: M1 - Nền tảng · 5 SP_

#### Bối cảnh
Nền của kiến trúc "Task-as-a-Page" (US-01.1, US-01.2): mỗi Task là một Page; thuộc tính là schema động; nội dung thân trang là các Block.

#### Công việc
- [ ] `databases`: tiền tố mã tự tăng (`id_prefix`, `id_sequence`), cờ Sub-items/Dependencies, xoá mềm (`is_deleted`) cho UC-02.2 E1.
- [ ] `property_definitions`: đủ kiểu Title, Status, Select, Multi-select, Date, Person, Number, Checkbox, ID, Relation, Rollup; **ép ở tầng CSDL mỗi Database chỉ có đúng 1 cột Title** (US-01.1 AC1).
- [ ] `pages`: Task/Project/Dashboard; trigger tự sinh `TASK-N` (US-01.1 AC4); `CHECK`/trigger chặn `parent_page_id = id`.
- [ ] `property_values`: lưu giá trị động bằng JSON + generated column + index (số, ngày, option, người, multi-valued index cho mảng).
- [ ] `page_blocks`: Text, Heading 1–3, To-do, Bulleted, Toggle (lồng khối), Image/File (US-01.2 AC2).
- [ ] Khoá ngoại và `ON DELETE` hợp lý (xoá Database → xoá Page/giá trị/khối).
- [ ] Chạy `01_schema_mysql.sql` trên MySQL sạch không lỗi; chạy lại (idempotent) cũng không lỗi.

#### Tiêu chí hoàn thành
- [ ] Thử chèn hai cột Title vào cùng Database → bị CSDL từ chối.
- [ ] Chèn Page mới không có `task_code` → tự có `TASK-<n>` tăng dần, không trùng khi chèn đồng thời.
- [ ] `EXPLAIN` truy vấn lọc theo option/ngày/số trên `property_values` dùng đúng index (đính kèm kết quả vào PR).

#### Phụ thuộc
Không. Là nền cho mọi nhiệm vụ khác.

---

### `DB-02` — Nhóm bảng góc nhìn (EP-02 & EP-03)
_Mốc: M1 - Nền tảng · 3 SP_

#### Bối cảnh
`database_views` lưu 5 layout (Table, Board, Timeline, Calendar, List) và Linked View (US-02.1, US-02.2). Cấu hình layout/filter/sort/group lưu dạng JSON.

#### Công việc
- [ ] Cột JSON: `view_config` (Properties visibility, độ rộng cột, trục Date, chế độ mở Peek), `filter_config` (cây AND/OR lồng nhau), `sort_config`, `group_config`, `aggregate_config`.
- [ ] Linked View: `is_linked_view`, `host_page_id` (Dashboard chứa), `database_id` **trỏ thẳng Database gốc**, không nhân bản dữ liệu.
- [ ] Ghi lại **định dạng JSON** của từng cột trong `docs/data-contract.md` (TV-02/03/04 dựa vào đây; khớp `models/views.py`).
- [ ] Seed: mỗi Database có đủ 5 layout; Dashboard có Linked View lọc `$ME`.

#### Tiêu chí hoàn thành
- [ ] Xoá một Linked View không ảnh hưởng View gốc và dữ liệu Database nguồn.
- [ ] `FilterGroup.from_json(filter_config)` (trong `models/views.py`) giải mã được mọi `filter_config` trong dữ liệu mẫu.

#### Phụ thuộc
DB-01.

---

### `DB-03` — Nhóm bảng quan hệ (EP-04)
_Mốc: M1 - Nền tảng · 4 SP_

#### Bối cảnh
Relation/Rollup (US-04.1) và Sub-items/Dependencies (US-04.2). TV-05 sẽ chạy DFS/BFS và Rollup trên các bảng này.

#### Công việc
- [ ] `page_relations`: 1–nhiều và nhiều–nhiều, `UNIQUE(relation_property_id, source, target)`, index hai chiều; trigger chặn tự liên kết.
- [ ] `task_dependencies`: `blocking_page_id → blocked_page_id`, `dependency_type`, `lag_days`; `UNIQUE` theo cặp; chặn tự chặn chính mình.
- [ ] Cột tự tham chiếu `pages.parent_page_id` cho cây Sub-items nhiều cấp; mẫu truy vấn `WITH RECURSIVE` trong `03_verify_queries_mysql.sql`.
- [ ] Seed: có chuỗi Sub-items ≥ 3 cấp và một chuỗi Dependencies ≥ 3 task.

#### Tiêu chí hoàn thành
- [ ] Truy vấn đệ quy trả đúng toàn bộ cây con của một Task.
- [ ] Rollup mẫu "Percent per group" trên dữ liệu mẫu cho đúng kết quả (vd. 3/5 = 60%).

#### Phụ thuộc
DB-01.

---

### `DB-04` — Nhóm bảng tự động hoá (EP-05)
_Mốc: M1 - Nền tảng · 3 SP_

#### Bối cảnh
Template, lịch lặp và Automation (US-05.1, US-05.2). Cron Worker của TV-05 quét `recurring_schedules` theo `next_run_at`.

#### Công việc
- [ ] `database_templates`: `default_properties`, `template_blocks` (JSON), `is_default`.
- [ ] `recurring_schedules`: daily/weekly/monthly/yearly, `days_of_week`, `run_time`, `timezone`, `next_run_at`; **index `(is_active, next_run_at)`** cho Worker; `CHECK` miền giá trị.
- [ ] `database_automations`: `trigger_type`, `trigger_config`, `actions_config`, `max_recursion_depth` (mặc định 3, `CHECK` 1–10).
- [ ] `automation_execution_logs`: ghi `correlation_id` + `recursion_depth` + trạng thái (`success`, `skipped_loop_limit`, `failed`).
- [ ] Ghi định dạng JSON của `trigger_config`/`actions_config`/`default_properties` vào `docs/data-contract.md`.

#### Tiêu chí hoàn thành
- [ ] Truy vấn "lịch đến hạn" dùng đúng index (`EXPLAIN` đính kèm PR).
- [ ] Dữ liệu mẫu có ≥ 1 lịch weekly "Monday 08:30" và ≥ 1 cặp Automation có thể gây vòng lặp để TV-05 thử ngắt mạch.

#### Phụ thuộc
DB-01.

---

### `DB-05` — Lớp truy cập Python `db/connection.py`
_Mốc: M1 - Nền tảng · 2 SP_

#### Bối cảnh
TV-04/TV-05 viết repository dựa trên interface `Database` đã có trong khung (đang `NotImplementedError("DB-05")`). Làm sớm để họ chạy được với MySQL thật.

#### Công việc
- [ ] Connection pool lười (`MySQLConnectionPool`), charset `utf8mb4`, `time_zone` cố định `+07:00`.
- [ ] `transaction()` (commit/rollback), `fetch_one`, `fetch_all`, `execute`, `ping`, `close`.
- [ ] Bọc `mysql.connector.Error` → `DatabaseError`; lỗi 1062 → `DuplicateError`.
- [ ] Hướng dẫn chạy script trong `README.md` (`mysql < database/01..02`) và fixture integration test (`tests/conftest.py`).

#### Tiêu chí hoàn thành
- [ ] Unit test với connector giả; integration test (`@pytest.mark.integration`) cho transaction rollback và `DuplicateError`.
- [ ] Không đổi chữ ký public của `Database`.

#### Phụ thuộc
DB-01 (để chạy integration test).
