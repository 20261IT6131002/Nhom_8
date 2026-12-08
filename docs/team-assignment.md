# Phân công & kế hoạch

> Giả định 5 thành viên, giữ quy ước **TV-01 … TV-05** đã dùng ở các nhánh hiện có. Đổi người ↔ vai trò chỉ cần đổi
> nhãn `owner:tv-0X` trên issue (hoặc dùng `--assign` khi đăng issue). Mốc thời gian tính theo **tuần**; trưởng nhóm
> gắn ngày cụ thể vào milestone trên GitHub theo hạn nộp thực tế.

## 0. Cách tổ chức issue

Chỉ có **6 issue**: 5 issue cho 5 thành viên (#1–#5 do Yuzsiu tạo: TV01 Database, TV02 Multi-View UI, TV03 Detail Page, TV04 Core API, TV05 Relation/Automation; nội dung mỗi issue là phần TV-01 … TV-05 gồm các **nhiệm vụ** có mã như `DB-03`, `NOTE-02`) và issue **#8 [HƯỚNG DẪN] Cách nhận và làm việc với issue**. Các mốc M1–M4 là *kế hoạch theo tuần* ghi trong bảng dưới, không phải
milestone GitHub (GitHub chỉ có một milestone "Bài tập lớn" để gắn hạn nộp). Lỗi phát sinh được báo bằng issue **Báo lỗi** riêng.

## 1. Vai trò

| Mã | Vai trò | Sở hữu thư mục | Nhiệm vụ (trong issue của người đó) |
|---|---|---|---|
| **TV-01** | Database & Infrastructure | `sql/`, `src/notes_app/db/`, `.github/workflows/`, `scripts/seed*` | DB-01…05, OPS-01 |
| **TV-02** | Auth & Account | `utils/security.py`, `utils/validators.py`, `user_repository`, `auth_service`, `ui/views/login,register,profile` | AUTH-01…04, STR-02 |
| **TV-03** | Notes Core | `note_repository`, `note_service`, `services/autosave.py`, `ui/widgets/note_list,note_editor` | NOTE-01…05, STR-01 |
| **TV-04** | Organization & Search | `notebook_/tag_repository`, `notebook_/tag_service`, `ui/widgets/sidebar,search_bar`, tìm kiếm FULLTEXT | ORG-01…04, OPS-03 |
| **TV-05** | App Shell & Utilities | `ui/app,view_manager,theme,events`, `settings_/export_service`, `logging_setup`, `utils/decorators`, `tests/fakes` | APP-01…05, OPS-02 |

Mỗi người có đủ "lát cắt dọc" (DB → service → UI) cho phần của mình, nên có thể trình bày và bảo vệ độc lập.

## 2. Lộ trình

| Mốc | Thời gian | Mục tiêu | Nhiệm vụ |
|---|---|---|---|
| **M1 – Nền tảng** | Tuần 1 | Schema chốt, kết nối DB chạy, repository, vỏ ứng dụng, logging, công cụ test | DB-01, 03, 04, 05 · AUTH-01 · NOTE-01 · ORG-01 · APP-01, 04, 05 |
| **M2 – Tính năng lõi** | Tuần 2–3 | Đăng nhập, soạn/xem ghi chú, sổ tay/thẻ, tìm kiếm, theme | DB-02 · AUTH-02, 03 · NOTE-02, 03, 04 · ORG-02, 03, 04 · APP-02 |
| **M3 – Hoàn thiện & tích hợp** | Tuần 4 | Tự lưu/lịch sử, xuất nhập, hồ sơ, tích hợp & kiểm thử E2E | AUTH-04 · NOTE-05 · APP-03 · OPS-01 |
| **M4 – Báo cáo & bảo vệ** | Tuần 5 | Báo cáo, slide, demo, tổng duyệt | OPS-02, OPS-03 |
| **Stretch** | Nếu dư thời gian | Nhắc nhở, đóng gói `.exe` | STR-01, 02 |

## 3. Phụ thuộc chính

```mermaid
flowchart LR
  DB01[DB-01 schema] --> DB03[DB-03 connection] --> DB04[DB-04 migrations/base]
  DB01 --> AUTH01[AUTH-01] --> AUTH02[AUTH-02] --> AUTH03[AUTH-03 login UI]
  DB01 --> NOTE01[NOTE-01] --> NOTE02[NOTE-02] --> NOTE03[NOTE-03 list UI]
  NOTE02 --> NOTE04[NOTE-04 editor UI] --> NOTE05[NOTE-05 autosave]
  DB01 --> ORG01[ORG-01] --> ORG03[ORG-03 sidebar]
  DB01 --> ORG02[ORG-02] --> ORG03
  NOTE01 --> ORG04[ORG-04 search]
  APP01[APP-01 shell] --> AUTH03 & NOTE03 & NOTE04 & ORG03 & ORG04
  APP04[APP-04 decorators] -.-> NOTE05 & ORG04 & DB03
  AUTH03 & NOTE05 & ORG04 & APP03[APP-03 export] --> OPS01[OPS-01 E2E] --> OPS02[OPS-02 báo cáo] --> OPS03[OPS-03 demo]
```

**Cách làm song song ngay từ ngày 1:** khung xương đã cố định *chữ ký* (interface) của `Database`, repository, service và
bảng sự kiện `Events`. Mỗi người làm phần của mình dựa trên interface + **fake** (APP-05) mà không cần chờ người khác;
tích hợp thật khi DB-03 xong (dự kiến cuối ngày 3).

## 4. Nhịp làm việc

- **Họp 15 phút, 2 lần/tuần**: mỗi người nói đã làm gì, sắp làm gì, đang bị chặn bởi ai.
- **Review chéo** (CONTRIBUTING.md §3): TV-01↔TV-03 (DB/Notes), TV-02↔TV-05 (Auth/Shell), TV-04 review cả TV-03 và TV-05.
- **Đổi hợp đồng chung** (models, chữ ký, `Events`, schema) phải thông báo trước trong nhóm.
- **Cuối mỗi milestone**: trưởng nhóm chạy `pytest` + chạy thử ứng dụng từ `main`, đóng milestone, ghi nhận xét.

## 5. Lưu ý về thư mục `database/` có từ trước

Thư mục `database/` (và nhánh `feat/tv04-core`, thư mục `tv04_backend/`) thuộc một thiết kế khác — **"TaskFlow"**,
workspace quản lý công việc kiểu Notion với 15 bảng — **không liên quan** đến Ứng dụng Ghi chú Cá nhân. Khung xương mới
**không sửa, không xoá** chúng; schema của ứng dụng này nằm ở `sql/`. Nhóm cần quyết định một trong hai:

1. Dự án chính thức là **Ghi chú Cá nhân** → xoá hoặc chuyển `database/` sang `docs/archive/` ở một PR riêng.
2. Dự án chính thức vẫn là **TaskFlow** → không dùng khung này (nhánh `chore/*` đã merge cần revert); khi đó cần một bộ issue khác.
