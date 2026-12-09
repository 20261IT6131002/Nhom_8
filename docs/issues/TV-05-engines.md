---
title: TV-05: Controller / Logic Dev 2 — Chuyên trách Quan hệ Đồ thị & Tự động hóa (17 SP)
issue: 5
labels: owner:tv-05, type:assignment
milestone: Bài tập lớn
---

**Người phụ trách:** TV-05 · **Vai trò:** Controller / Logic Dev 2 — Quan hệ Đồ thị & Tự động hoá (17 SP) · **Phạm vi:** dịch vụ nghiệp vụ nâng cao chạy độc lập qua cơ chế sự kiện (Event Bus / Hooks) và tiến trình định kỳ (Background Worker).

> Đây là **issue duy nhất của TV-05**. Mỗi *nhiệm vụ* có mã riêng (vd. `ENG-03`) — mã xuất hiện trong tên nhánh, trong
> `TODO(...)`/`NotImplementedError("...")` của mã nguồn và trong tiêu đề PR. Cách nhận và làm việc: xem issue
> **#8 [HƯỚNG DẪN] Cách nhận và làm việc với issue**. Tiến độ = số ô đã tick / tổng số ô (GitHub tự hiển thị).

**Nhiệm vụ cốt lõi (theo tài liệu Chia việc):** xây dựng các dịch vụ xử lý nghiệp vụ nâng cao chạy độc lập thông qua cơ chế sự kiện
(Event Bus / Hooks) và tiến trình định kỳ (Background Worker).

- Khung: `repositories/{relation,dependency,template,schedule,automation}_repository.py`, `services/{relation_service,rollup_engine,graph_engine,recurring_worker,automation_engine}.py`.
- **Hook** `services/hooks.py`: TV-04 phát sự kiện sau mỗi lần ghi; mỗi engine có `attach()` để đăng ký lắng nghe — gọi trong `bootstrap.build_container()` khi engine hoàn thành.
- **Hàm thuần dễ test trước**: `would_create_cycle(edges, new_edge)`, `compute_next_run(schedule, after)`, `AutomationEngine.matches`. Làm các hàm này trước, không cần DB.
- Dữ liệu thật cần TV-01 (schema) và TV-04 (`PageService.set_property_value`); trong lúc chờ dùng repository giả (`tests/fakes.py` — tự thêm khi cần).
- Tiến trình nền (`RecurringTaskWorker`) chạy trên luồng riêng, **không chạm vào Tk**; đồng bộ với UI qua `queue`/`after` ở lớp UI.

## Danh sách nhiệm vụ

| Mã | Nhiệm vụ | Mốc | SP |
|---|---|---|---|
| `ENG-01` | Relation Service: liên kết/hủy liên kết giữa 2 Database và tự đồng bộ cột đối ứng 2 chiều (UC-04.1) | M2 - Tính năng lõi | 3 |
| `ENG-02` | Rollup Calculation Engine: tự tính lại tỷ lệ hoàn thành / tổng hợp lên bảng cha khi bảng con đổi (UC-04.1) | M2 - Tính năng lõi | 3 |
| `ENG-03` | Graph & Dependency Engine: DFS/BFS chặn vòng lặp cho Sub-items & Dependencies, Auto-shift dates (UC-04.2) | M3 - Hoàn thiện & tích hợp | 4 |
| `ENG-04` | Recurring Task Worker (Cron Job) quét `recurring_schedules` và nhân bản từ Template (UC-05.1) | M3 - Hoàn thiện & tích hợp | 3 |
| `ENG-05` | Automation Rule Engine: lắng nghe Page added / Property edited, hành động dây chuyền, chống đệ quy vô hạn (UC-05.2) | M3 - Hoàn thiện & tích hợp | 4 |

---

### `ENG-01` — Relation Service
_Mốc: M2 - Tính năng lõi · 3 SP_

#### Bối cảnh
US-04.1: Relation 1–nhiều hoặc nhiều–nhiều giữa 2 Database, tuỳ chọn cột đối ứng (Two-way).

#### Công việc
- [ ] `RelationRepository`: `link` (idempotent, `UNIQUE`), `unlink`, `list_targets`, `list_sources`.
- [ ] `RelationService.link/unlink`: ghi liên kết; nếu Two-way thì **tự đồng bộ cột đối ứng** ở chiều ngược lại; hủy liên kết cũng đồng bộ.
- [ ] Kiểm tra: hai bản ghi đúng Database mà cột Relation trỏ tới; không tự liên kết chính nó; giới hạn 1–nhiều khi cấu hình yêu cầu.
- [ ] Phát `Hooks.RELATION_CHANGED` sau khi ghi (cho Rollup).
- [ ] Unit test với repository giả; integration test trên dữ liệu mẫu (Task ↔ Project).

#### Tiêu chí hoàn thành
- [ ] Liên kết Task→Project thì Project thấy Task ở cột đối ứng; hủy liên kết thì hai chiều cùng mất.
- [ ] Gọi `link` hai lần không tạo bản ghi trùng.

#### Phụ thuộc
DB-03, API-02 (tạo cột Relation), API-01.

---

### `ENG-02` — Rollup Calculation Engine
_Mốc: M2 - Tính năng lõi · 3 SP_

#### Bối cảnh
US-04.1, UC-04.1: Rollup lấy dữ liệu từ một Relation, trỏ tới một thuộc tính của bảng liên kết, áp hàm tổng hợp.

#### Công việc
- [ ] `RollupEngine.compute`: Count, Percent checked, **Percent per group** (vd. 3/5 Task Complete = 60%), Sum, Earliest/Latest date.
- [ ] `attach()`: lắng nghe `PROPERTY_EDITED`, `RELATION_CHANGED`, `PAGE_DELETED` và **tính lại** Rollup của các bản ghi cha bị ảnh hưởng (`recompute_dependents`), lưu kết quả để UI hiển thị (quyết định lưu cache hay tính khi đọc; ghi vào `docs/data-contract.md`).
- [ ] Không có bản ghi liên kết → 0%/rỗng, **không chia cho 0**; bỏ qua giá trị rỗng khi Sum/Average.
- [ ] Tránh tính lại dây chuyền vô hạn khi Rollup của A phụ thuộc Rollup của B (ngắt mạch bằng tập "đã tính").
- [ ] Phát sự kiện/giá trị để UI vẽ thanh tiến độ Bar/Ring (CMP-01).

#### Tiêu chí hoàn thành
- [ ] Đổi Status một Task sang Complete → % của Project cập nhật ngay (test với `HookBus` giả).
- [ ] Test các biên: 0 con, tất cả rỗng, 1 con.

#### Phụ thuộc
ENG-01, API-01 (hook `PROPERTY_EDITED`).

---

### `ENG-03` — Graph & Dependency Engine
_Mốc: M3 - Hoàn thiện & tích hợp · 4 SP_

#### Bối cảnh
US-04.2, UC-04.2: cây Sub-items nhiều cấp và Dependencies Blocking / Blocked by; chặn vòng lặp; tự dời ngày.

#### Công việc
- [ ] `would_create_cycle(edges, new_edge)`: **DFS/BFS** trên đồ thị có hướng; tự trỏ chính nó cũng là vòng. Hàm thuần, ≥ 95% dòng được test (đồ thị rỗng, chuỗi dài, kim cương, đồ thị không liên thông).
- [ ] `add_subitem`: kiểm tra vòng trong cây cha–con → `CircularReferenceError` (UC-04.2 E1); `add_dependency`/`remove_dependency` qua `DependencyRepository`.
- [ ] **Auto-shift dates** (`auto_shift_dates`): khi công việc chặn kéo dài/trễ hạn đè lên ngày bắt đầu của công việc bị chặn, dời ngày công việc phía sau theo `databases.dependency_shift_mode` (`shift_only_overlap` | `shift_always` | `do_not_shift`) và `lag_days`; **lan truyền** theo đồ thị; giữ nguyên độ dài khoảng ngày.
- [ ] `attach()` lắng nghe `Hooks.DATES_CHANGED`; ghi ngày qua `PageService` để các hook khác (Rollup/Automation) vẫn chạy nhưng **không lặp vô hạn**.
- [ ] Giới hạn độ sâu/số nút duyệt để đồ thị lớn không treo.

#### Tiêu chí hoàn thành
- [ ] Ví dụ UC-04.2: A.1 chặn A.2; kéo dài A.1 đè A.2 → ngày bắt đầu A.2 lùi tương ứng; nối ngược A.2→A.1 bị từ chối.
- [ ] Test chế độ `do_not_shift` không đổi ngày; `shift_always` luôn dời.

#### Phụ thuộc
DB-03, API-01 (hook `DATES_CHANGED`). Giao diện: VIEW-06.

---

### `ENG-04` — Recurring Task Worker
_Mốc: M3 - Hoàn thiện & tích hợp · 3 SP_

#### Bối cảnh
US-05.1, UC-05.1: Template + lịch lặp; vào đúng giờ hệ thống tự tạo Task mới.

#### Công việc
- [ ] `compute_next_run`: daily/weekly (nhiều thứ trong tuần)/monthly/yearly, `interval_value`, `run_time`, `timezone`; xử lý tháng ngắn (31), năm nhuận (29/02), đổi giờ múi giờ. Hàm thuần, test tham số hoá nhiều ca.
- [ ] `ScheduleRepository.list_due` + `mark_ran` (cập nhật `last_run_at` và `next_run_at` **nguyên tử**).
- [ ] `RecurringTaskWorker.run_once`: với mỗi lịch đến hạn **nhân bản thuộc tính + Block** từ Template sang Task mới (qua `PageService.create_page(template_id=...)`), rồi đẩy `next_run_at`. **Idempotent**: gọi hai lần liên tiếp không tạo trùng; xử lý bù khi máy tắt qua nhiều chu kỳ.
- [ ] `TemplateRepository` đầy đủ, gồm `get_default` (UC-05.1 A1: "Set as default" áp dụng khi bấm + New).
- [ ] `start()/stop()`: luồng nền `daemon`, dừng sạch khi đóng ứng dụng; lỗi một lịch không làm dừng các lịch khác (log đầy đủ).

#### Tiêu chí hoàn thành
- [ ] Ví dụ UC-05.1: lịch "Monday 08:30" tạo đúng một Task vào sáng thứ Hai, có sao chép Block mẫu.
- [ ] Test thời gian giả (tiêm `now`) không phải chờ đồng hồ thật.

#### Phụ thuộc
DB-04, API-01 (`create_page` + template), CMP-05 (giao diện cấu hình).

---

### `ENG-05` — Automation Rule Engine
_Mốc: M3 - Hoàn thiện & tích hợp · 4 SP_

#### Bối cảnh
US-05.2, UC-05.2: quy tắc Trigger → Action trên Database; chống vòng lặp vô hạn.

#### Công việc
- [ ] `AutomationRepository`: `list_active`, CRUD, `log_execution` (ghi `automation_execution_logs`).
- [ ] `matches`: **Page added** và **Property edited** (thuộc tính đổi sang giá trị/nhóm xác định, vd. Status → nhóm Complete); chỉ kích hoạt khi giá trị **thực sự đổi** (so `old` với `new`).
- [ ] `execute`: hành động **Edit property** (giá trị tĩnh hoặc động `$NOW`, `$TODAY`, người kích hoạt), **Add page to…** (tạo bản ghi ở Database khác), **Edit pages in…**; mỗi lần ghi log.
- [ ] **Bộ đếm độ sâu đệ quy**: truyền `depth` + `correlation_id` qua hook; khi `depth >= max_recursion_depth` ghi `skipped_loop_limit` và **ngắt mạch** (UC-05.2 E1). Test hai Automation A↔B sửa ngược nhau → dừng đúng độ sâu, không treo.
- [ ] `attach()` lắng nghe `PAGE_ADDED`, `PROPERTY_EDITED`; lỗi một quy tắc được log và không chặn các quy tắc khác (`status = failed`).

#### Tiêu chí hoàn thành
- [ ] Ví dụ UC-05.2: chuyển Task sang Done (từ Table, Board hay Peek) → `Completed At` được điền thời điểm hiện tại.
- [ ] ≥ 90% dòng của `automation_engine.py` có test, gồm ca vòng lặp.

#### Phụ thuộc
DB-04, API-01 (hook `PROPERTY_EDITED`/`PAGE_ADDED` có `depth`), CMP-05 (giao diện tạo quy tắc).
