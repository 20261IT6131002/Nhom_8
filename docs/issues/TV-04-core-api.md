---
title: TV-04: Controller / Logic Dev 1 — Chuyên trách API Lõi & Bộ máy Truy vấn (17 SP)
issue: 4
labels: owner:tv-04, type:assignment
milestone: Bài tập lớn
---

**Người phụ trách:** TV-04 · **Vai trò:** Controller / Logic Dev 1 — API lõi & Bộ máy Truy vấn (17 SP) · **Phạm vi:** tầng xử lý CRUD, quản lý cấu trúc cột động, biên dịch lọc/sắp xếp thành truy vấn tối ưu.

> Đây là **issue duy nhất của TV-04**. Mỗi *nhiệm vụ* có mã riêng (vd. `API-04`) — mã xuất hiện trong tên nhánh, trong
> `TODO(...)`/`NotImplementedError("...")` của mã nguồn và trong tiêu đề PR. Cách nhận và làm việc: xem issue
> **#8 [HƯỚNG DẪN] Cách nhận và làm việc với issue**. Tiến độ = số ô đã tick / tổng số ô (GitHub tự hiển thị).

**Nhiệm vụ cốt lõi (theo tài liệu Chia việc):** xây dựng tầng xử lý API phục vụ thao tác CRUD dữ liệu, quản lý cấu trúc cột động và
biên dịch các yêu cầu lọc/sắp xếp phức tạp thành câu truy vấn tối ưu.

- Khung: `repositories/{database,page,block,property,view}_repository.py`, `services/{database_service,schema_service,view_service,filter_engine,query_engine}.py`.
- **Hook**: sau mỗi thao tác ghi thành công, phát sự kiện ở `services/hooks.py` (`Hooks.PAGE_ADDED`, `PROPERTY_EDITED`, …) — TV-05 lắng nghe để chạy Rollup/Automation/Auto-shift. Không import engine của TV-05.
- Định dạng dữ liệu JSON: `docs/data-contract.md`. Mẫu truy vấn tham khảo: `database/03_verify_queries_mysql.sql`.
- Mọi SQL tham số hoá (`%s`); khoá chính là UUID (`utils/ids.new_id()`).

## Danh sách nhiệm vụ

| Mã | Nhiệm vụ | Mốc | SP |
|---|---|---|---|
| `API-01` | API CRUD Database, Page (Task) và Page Blocks (UC-01.2) | M1 - Nền tảng | 4 |
| `API-02` | API quản lý Schema thuộc tính động: thêm/xoá cột, ánh xạ giá trị khi đổi kiểu, tự tăng mã Task ID (UC-01.1) | M2 - Tính năng lõi | 4 |
| `API-03` | API quản lý cấu hình Database Views và cơ chế trỏ dữ liệu gốc cho Linked View (UC-02.1, UC-02.2) | M2 - Tính năng lõi | 3 |
| `API-04` | Filter AST Engine: cây điều kiện lồng AND/OR, lọc ngày tương đối, biến `Me` (UC-03.1) | M2 - Tính năng lõi | 3 |
| `API-05` | Sort, Group & Aggregate Engine và tự gán giá trị mặc định khi tạo Task trong View đang lọc (UC-03.2) | M3 - Hoàn thiện & tích hợp | 3 |

---

### `API-01` — CRUD Database, Page và Page Blocks
_Mốc: M1 - Nền tảng · 4 SP_

#### Bối cảnh
Nền cho cả UI lẫn TV-05. Đang `NotImplementedError("API-01")` ở `database_repository`, `page_repository`, `block_repository` và `DatabaseService`/`PageService`/`BlockService`.

#### Công việc
- [ ] `DatabaseRepository` + `DatabaseService`: liệt kê, tạo (kèm cột Title gốc + vài cột mặc định trong **một transaction**), đổi tên, xoá mềm/khôi phục.
- [ ] `PageRepository` + `PageService`: lấy, tạo (kèm giá trị ban đầu, hỗ trợ `parent_page_id`, `template_id`), đổi tiêu đề, xoá mềm, di chuyển (`sort_order` kiểu fractional indexing), liệt kê Sub-items.
- [ ] `set_property_value`: ghi giá trị (upsert), chuẩn hoá JSON theo kiểu cột, **phát hook** `PROPERTY_EDITED` (kèm giá trị cũ) và `DATES_CHANGED` khi là Date.
- [ ] `BlockRepository` + `BlockService`: thêm/sửa/xoá/xếp lại Block (lồng khối qua `parent_block_id`).
- [ ] Ngoại lệ đúng loại (`NotFoundError`, `ValidationError`, `DuplicateError`); không để lọt `mysql.connector.Error`.
- [ ] Unit test với `Database` giả + integration test (`@pytest.mark.integration`) trên dữ liệu mẫu.

#### Tiêu chí hoàn thành
- [ ] Tạo Task mới nhận `task_code` tăng dần; xoá mềm rồi không còn xuất hiện trong danh sách.
- [ ] Một transaction hỏng không để lại bản ghi nửa vời (test rollback).
- [ ] Hook được phát đúng payload (test bằng `HookBus` giả).

#### Phụ thuộc
DB-01, DB-05 (chỉ để chạy integration test; unit test dùng giả).

---

### `API-02` — Quản lý Schema thuộc tính động
_Mốc: M2 - Tính năng lõi · 4 SP_

#### Bối cảnh
UC-01.1, US-01.1: thêm/sửa/xoá/đổi kiểu cột; tự động tăng mã Task ID.

#### Công việc
- [ ] `PropertyRepository` + `SchemaService`: liệt kê, thêm (tạo `slug` duy nhất), sửa tên/cấu hình, xoá cột (xoá luôn giá trị).
- [ ] **Cột Title gốc**: duy nhất, không xoá/đổi kiểu được → `SchemaError` (US-01.1 AC1).
- [ ] Thêm cột: các bản ghi cũ hiển thị **giá trị mặc định** của kiểu đó (UC-01.1 bước 4) — quyết định nhập mặc định khi đọc hay khi ghi và ghi vào `docs/data-contract.md`.
- [ ] **Đổi kiểu cột**: tự ánh xạ giá trị (vd. Select → Status khớp theo nhãn văn bản, giữ nguyên dữ liệu không khớp); trong một transaction (UC-01.1 A1).
- [ ] Config Status luôn đủ 3 nhóm To-do / In Progress / Complete; kiểm tra cấu hình theo kiểu (Select, Date, Relation, Rollup).
- [ ] **Mã Task ID tự tăng nguyên tử** theo `id_prefix` (hai tiến trình đồng thời không trùng mã).

#### Tiêu chí hoàn thành
- [ ] Test đổi Select→Status giữ nguyên các bản ghi có nhãn trùng; nhãn lạ được xử lý có quy tắc rõ ràng.
- [ ] Test cạnh tranh: tạo 50 Task song song → 50 mã khác nhau.

#### Phụ thuộc
API-01.

---

### `API-03` — Database Views và Linked View
_Mốc: M2 - Tính năng lõi · 3 SP_

#### Bối cảnh
UC-02.1, UC-02.2, US-02.2: lưu cấu hình View; Linked View trỏ về Database gốc.

#### Công việc
- [ ] `ViewRepository` + `ViewService`: liệt kê theo Database/Dashboard, tạo, sửa cấu hình (layout, visibility, filter/sort/group/aggregate), xoá, **xếp lại thứ tự tab** (`reorder`).
- [ ] Tạo View Timeline/Calendar khi Database **chưa có cột Date** → tự tạo thuộc tính Date làm trục (UC-02.1 E1), trong một transaction.
- [ ] `create_linked_view`: `database_id` trỏ **thẳng Database gốc**, `host_page_id` là Dashboard; **không nhân bản dữ liệu**; sửa filter/sort/layout của Linked View không đụng tới View gốc (US-02.2 AC2).
- [ ] `resolve_linked_source`: báo mất nguồn khi Database gốc đã xoá mềm (UC-02.2 E1) để UI hiện nút khôi phục.
- [ ] Kiểm tra cấu hình JSON hợp lệ (`FilterGroup.from_json`, thuộc tính tồn tại) trước khi lưu.

#### Tiêu chí hoàn thành
- [ ] Đổi filter của Linked View → View gốc không đổi (test).
- [ ] Linked View trên Dashboard lọc `$ME` trả đúng dữ liệu của người dùng hiện tại (kết hợp API-04).

#### Phụ thuộc
API-01, API-02.

---

### `API-04` — Filter AST Engine
_Mốc: M2 - Tính năng lõi · 3 SP_

#### Bối cảnh
UC-03.1, US-03.1: biên dịch cây điều kiện lồng nhau AND/OR thành SQL trên `property_values`. `FilterEngine` ở `services/filter_engine.py`.

#### Công việc
- [ ] Duyệt cây `FilterGroup`/`FilterCondition` → `CompiledFilter(sql, params)`; nhóm con có ngoặc đúng; nhóm rỗng không lọc.
- [ ] Toán tử theo kiểu thuộc tính (Text/Number/Date/Status/Select/Multi-select/Person/Checkbox/Relation); `op` sai kiểu hoặc `property_id` lạ → `FilterError`; `supported_ops(definition)` cho UI.
- [ ] **Ngày tương đối**: Today, Tomorrow, Yesterday, Past week, Next 7 days, Is on or before… theo `now` tiêm được (test không phụ thuộc đồng hồ).
- [ ] **Biến `$ME`** → `current_user_id` (thiếu → `FilterError`); `$NOW`, `$TODAY`, `$NEXT_7_DAYS`.
- [ ] Dùng cột sinh/index của `property_values` (`val_option_id`, `val_status_group`, `val_date_start`, `MEMBER OF` với multi-valued index…); đính kèm `EXPLAIN` mẫu vào PR.
- [ ] **Chống SQL injection**: chỉ `%s`; test với giá trị chứa `' OR 1=1 --`.

#### Tiêu chí hoàn thành
- [ ] Biên dịch đúng cây `Status is not Complete AND (Priority = High OR Due ≤ Today)` (so khớp SQL + params).
- [ ] ≥ 90% dòng của `filter_engine.py` có test; bộ test tham số hoá theo từng toán tử.

#### Phụ thuộc
DB-01, DB-02 (định dạng `filter_config`), API-01.

---

### `API-05` — Sort, Group & Aggregate Engine
_Mốc: M3 - Hoàn thiện & tích hợp · 3 SP_

#### Bối cảnh
US-03.2, UC-03.2, US-03.1 AC3: `QueryEngine.run(ViewQuery)` trả `QueryResult` cho UI (nhóm → bản ghi → chân cột).

#### Công việc
- [ ] **Sắp xếp đa tầng** theo `SortRule` (thứ tự ưu tiên, giá trị rỗng xếp cuối, Status sắp theo nhóm To-do → In Progress → Complete).
- [ ] **Gom nhóm** theo thuộc tính (Status/Select/Person/...); `hide_empty_groups`; nhóm "Không có giá trị"; đếm số bản ghi mỗi nhóm.
- [ ] **Hàm chân cột**: Count all, Count values, Percent empty / not empty, Sum, Average, Min, Max, Date range — tính cho **từng nhóm và toàn bảng** (UC-03.2 bước 4).
- [ ] `run_view(view_id)` ghép `DatabaseView.to_query(current_user_id)` + `FilterEngine` → `QueryResult`; đúng dạng `ViewProps` mà UI mong đợi.
- [ ] **`defaults_for_new_page`**: từ cây Filter suy ra giá trị điền sẵn để Task mới không biến mất ngay (vd. `Priority = High`); với điều kiện không suy ra được thì bỏ qua và ghi chú (UC-03.1 A1).
- [ ] Hiệu năng: thử với ≥ 500 bản ghi mẫu, ghi thời gian vào PR.

#### Tiêu chí hoàn thành
- [ ] Ví dụ UC-03.2: nhóm theo Assignee, Sum "Estimated Hours" cho đúng từng nhóm và toàn bảng.
- [ ] Test: nhóm rỗng ẩn đúng; Sum/Average bỏ qua giá trị rỗng; chia cho 0 không lỗi.

#### Phụ thuộc
API-01, API-04.
