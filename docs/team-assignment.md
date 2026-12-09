# Phân công & kế hoạch

> Nguồn: tài liệu **Chia việc** của nhóm (5 thành viên × 17 SP). Giữ quy ước **TV-01 … TV-05**; đổi người ↔ vai trò chỉ cần
> đổi nhãn `owner:tv-0X` trên issue. Mốc thời gian tính theo **tuần**; trưởng nhóm gắn ngày cụ thể vào milestone trên GitHub
> theo hạn nộp thực tế.

## 0. Cách tổ chức issue

Chỉ có **6 issue**: 5 issue cho 5 thành viên (#1–#5 do Yuzsiu tạo: TV01 Database Architecture, TV02 Multi-View UI Development,
TV03 Detail Page & Property Components, TV04 Core API & Query Engine, TV05 Relation, Graph & Automation Engine; nội dung mỗi issue
là các **nhiệm vụ** có mã như `DB-03`, `VIEW-02`) và issue **#8 [HƯỚNG DẪN] Cách nhận và làm việc với issue**.
Các mốc M1–M3 là *kế hoạch theo tuần* ghi ở bảng dưới, không phải milestone GitHub (GitHub chỉ có một milestone "Bài tập lớn"
để gắn hạn nộp). Lỗi phát sinh được báo bằng issue **Báo lỗi** riêng.

## 1. Vai trò

| Mã | Vai trò | Sở hữu thư mục | Nhiệm vụ (SP) |
|---|---|---|---|
| **TV-01** | Database Architect | `database/`, `src/task_workspace/db/` | DB-01…05 (17) |
| **TV-02** | UI/UX Dev 1 — Multi-View | `ui/app.py`, `ui/views/`, `ui/callbacks.py`, `ui/mock_props.py` | VIEW-01…06 (17) |
| **TV-03** | UI/UX Dev 2 — Chi tiết & Cấu hình | `ui/components/` | CMP-01…05 (17) |
| **TV-04** | Controller/Logic Dev 1 — API lõi & Query Engine | `repositories/{database,page,block,property,view}_*`, `services/{database,schema,view}_service`, `filter_engine`, `query_engine` | API-01…05 (17) |
| **TV-05** | Controller/Logic Dev 2 — Đồ thị & Tự động hoá | `repositories/{relation,dependency,template,schedule,automation}_*`, `services/{relation,rollup,graph,recurring,automation}_*` | ENG-01…05 (17) |

Dùng chung (đổi phải báo nhóm): `models/`, `services/hooks.py`, `ui/events.py`, `bootstrap.py`, `docs/data-contract.md`.

## 2. Lộ trình

| Mốc | Thời gian | Mục tiêu | Nhiệm vụ |
|---|---|---|---|
| **M1 – Nền tảng** | Tuần 1 | Schema chốt & chạy được trên MySQL, `db.Database`, CRUD, khung Tab View, bộ component thuộc tính | DB-01…05 · API-01 · VIEW-01 · CMP-01 |
| **M2 – Tính năng lõi** | Tuần 2–3 | Schema động, View, Filter, các layout chính, Peek, Relation/Rollup | API-02, 03, 04 · VIEW-02, 03, 04 · CMP-02, 03 · ENG-01, 02 |
| **M3 – Hoàn thiện & tích hợp** | Tuần 4 | Sort/Group/Aggregate, Linked View, Sub-items/Dependencies, Template/Repeat, Automation | API-05 · VIEW-05, 06 · CMP-04, 05 · ENG-03, 04, 05 |
| **M4 – Báo cáo & bảo vệ** | Tuần 5 | Tích hợp E2E, báo cáo, slide, demo, tổng duyệt | mỗi người viết phần báo cáo của mình |

## 3. Phụ thuộc chính

```mermaid
flowchart LR
  DB01[DB-01..04 schema + seed] --> DB05[DB-05 connection]
  DB01 --> API01[API-01 CRUD] --> API02[API-02 schema] --> API03[API-03 views]
  API01 --> API04[API-04 filter] --> API05[API-05 sort/group]
  API01 -- hook --> ENG02[ENG-02 rollup]
  API02 --> ENG01[ENG-01 relation] --> ENG02
  API01 -- hook --> ENG03[ENG-03 graph/auto-shift]
  API01 -- hook --> ENG05[ENG-05 automation]
  DB04[DB-04] --> ENG04[ENG-04 recurring worker]
  CMP01[CMP-01 cells] --> VIEW02[VIEW-02 table/list] & VIEW03[VIEW-03 board] & CMP02[CMP-02 peek]
  VIEW01[VIEW-01 tab/toolbar] --> VIEW02 & VIEW03 & VIEW04[VIEW-04 timeline/calendar]
  VIEW02 & VIEW03 --> VIEW05[VIEW-05 linked view]
  VIEW04 --> VIEW06[VIEW-06 sub-items/dependencies]
  ENG03 -.chặn vòng.-> VIEW06
  CMP03[CMP-03 schema popover] -.-> API02
  CMP04[CMP-04 filter popover] -.-> API04
  CMP05[CMP-05 template/automation UI] -.-> ENG04 & ENG05
```

**Cách làm song song ngay từ ngày 1:** khung xương đã cố định *chữ ký* (interface) của `Database`, repository, service, engine,
`ViewProps` (Mock Props), `ViewCallbacks` và `Hooks`/`Events`. TV-02/TV-03 làm UI bằng Mock Props; TV-04/TV-05 làm logic bằng
repository giả; TV-01 giao schema + dữ liệu mẫu sớm để tích hợp thật.

## 4. Nhịp làm việc

- **Họp 15 phút, 2 lần/tuần**: mỗi người nói đã làm gì, sắp làm gì, đang bị chặn bởi ai.
- **Review chéo** (CONTRIBUTING.md §3): TV-01↔TV-04 (schema ↔ SQL), TV-02↔TV-03 (UI ↔ component), TV-05 review cả TV-04 (hook).
- **Đổi hợp đồng chung** phải thông báo trước trong nhóm.
- **Cuối mỗi milestone**: trưởng nhóm chạy `pytest` + chạy thử ứng dụng từ nhánh chính, đóng milestone, ghi nhận xét.
