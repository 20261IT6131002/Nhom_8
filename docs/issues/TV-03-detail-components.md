---
title: TV-03: UI/UX Dev 2 — Chuyên trách Trang Chi tiết, Ô nhập liệu & Bảng cấu hình (17 SP)
issue: 3
labels: owner:tv-03, type:assignment
milestone: Bài tập lớn
---

**Người phụ trách:** TV-03 · **Vai trò:** UI/UX Dev 2 — Trang Chi tiết, Ô nhập liệu & Bảng cấu hình (17 SP) · **Phạm vi:** các thành phần tương tác nhập liệu, cửa sổ chi tiết và các bảng thiết lập quy tắc.

> Đây là **issue duy nhất của TV-03**. Mỗi *nhiệm vụ* có mã riêng (vd. `CMP-02`) — mã xuất hiện trong tên nhánh, trong
> `TODO(...)` của mã nguồn và trong tiêu đề PR. Cách nhận và làm việc: xem issue **#8 [HƯỚNG DẪN] Cách nhận và làm việc với issue**.
> Tiến độ = số ô đã tick / tổng số ô (GitHub tự hiển thị).

**Nhiệm vụ cốt lõi (theo tài liệu Chia việc):** đóng gói các ô hiển thị thuộc tính thành **component thuần tuý** để TV-02 nhúng vào
bảng/thẻ. Component nhận `definition` + `value` và báo thay đổi qua `on_change`; **không gọi service** — việc nối dịch vụ nằm ở
lớp cửa sổ/popover. Khung: `src/task_workspace/ui/components/`. Dùng `ui/mock_props.py` để làm việc độc lập với Backend.

## Danh sách nhiệm vụ

| Mã | Nhiệm vụ | Mốc | SP |
|---|---|---|---|
| `CMP-01` | Bộ component hiển thị & chỉnh sửa từng kiểu thuộc tính (US-01.1, US-04.1) | M1 - Nền tảng | 4 |
| `CMP-02` | Cửa sổ chi tiết 3 chế độ (Side Peek, Center Peek, Full Page) kèm trình soạn thảo Block tối giản (US-01.2) | M2 - Tính năng lõi | 4 |
| `CMP-03` | Popover quản lý Schema cột: thêm/sửa/xoá/đổi kiểu thuộc tính (US-01.1) | M2 - Tính năng lõi | 3 |
| `CMP-04` | Popover Advanced Filter (cây AND/OR), Multi-level Sort và Group (US-03.1, US-03.2) | M3 - Hoàn thiện & tích hợp | 3 |
| `CMP-05` | Modal Database Template, lịch lặp Repeat và trình tạo Automation When → Do (US-05.1, US-05.2) | M3 - Hoàn thiện & tích hợp | 3 |

---

### `CMP-01` — Bộ component thuộc tính
_Mốc: M1 - Nền tảng · 4 SP_

#### Bối cảnh
`ui/components/property_cells.py` đã có lớp cha `PropertyCell`, các lớp con rỗng và `create_cell(...)`. TV-02 gọi `create_cell` để vẽ ô.

#### Công việc
- [ ] **Status** (3 nhóm To-do / In Progress / Complete, nhiều nhãn mỗi nhóm, màu theo `OPTION_COLORS`), **Select**, **Multi-select**.
- [ ] **Date Picker**: ngày bắt đầu, bật/tắt ngày kết thúc (End date), giờ cụ thể (US-01.1 AC3).
- [ ] **Person** (chọn từ danh sách thành viên, có "Me"), **Number**, **Checkbox**, **ID** (chỉ đọc, `TASK-7`), **Title**.
- [ ] **Rollup**: hiển thị số hoặc **thanh tiến độ Bar/Ring** (UC-04.1 A1).
- [ ] Mỗi component có chế độ hiển thị gọn (trong ô bảng/thẻ) và chế độ chỉnh sửa; `readonly=True` tắt chỉnh sửa.
- [ ] Giá trị vào/ra theo quy ước JSON trong `docs/data-contract.md` (Status `{option_id,label,group}`, Date `{start,end,...}`, Number `{number}`, Checkbox `{checked}`...).
- [ ] Test GUI cho từng component với dữ liệu mẫu; trang demo nhỏ (`python -m task_workspace.ui.components.property_cells` hoặc script trong `scripts/`).

#### Tiêu chí hoàn thành
- [ ] `create_cell` trả đúng lớp cho mọi kiểu trong `PropertyType` có hỗ trợ; kiểu lạ không làm vỡ giao diện.
- [ ] Đổi giá trị gọi `on_change` đúng một lần với JSON đúng định dạng.

#### Phụ thuộc
Không (Mock Props). TV-02 dùng ngay sau khi xong.

---

### `CMP-02` — Cửa sổ chi tiết 3 chế độ + trình soạn thảo Block
_Mốc: M2 - Tính năng lõi · 4 SP_

#### Bối cảnh
US-01.2, UC-01.2: nhấp `OPEN` trên một Task để mở chi tiết; sửa thuộc tính ở phần đầu, soạn nội dung ở thân trang.

#### Công việc
- [ ] `PeekWindow` 3 chế độ **Side Peek** (trượt từ phải, vẫn thấy bảng bên trái), **Center Peek**, **Full Page**; nút đổi chế độ ở góc trên trái (UC-01.2 A1).
- [ ] Bố cục 3 phần: Tiêu đề (sửa tại chỗ), Bảng thuộc tính (dùng CMP-01), Vùng soạn thảo khối.
- [ ] `BlockEditor` tối giản: **Text, Heading 1–3, To-do list (gõ `[]` tạo), Bulleted list, Toggle**; Enter tạo khối mới, Backspace trên khối rỗng xoá khối; tab thụt lề vào Toggle.
- [ ] **Auto-save** từng thao tác (debounce, chạy ngoài luồng UI) qua `ctx.services.pages` / `blocks`; sửa Properties **cập nhật ngay** bảng bên ngoài bằng `Events.PAGE_UPDATED` — không có nút "Lưu".
- [ ] Hiện trạng lưu ("Đang lưu…/Đã lưu") và lỗi lưu thân thiện.
- [ ] Làm được với `FakePageService` trong test (không cần MySQL).

#### Tiêu chí hoàn thành
- [ ] Đổi Assignee/Due Date trong Peek → bảng ngoài đổi theo, không cần thao tác thêm.
- [ ] Gõ `[]` tạo To-do; tick/untick lưu ngay.
- [ ] Ảnh chụp màn hình cả 3 chế độ đính kèm PR.

#### Phụ thuộc
CMP-01. Dữ liệu thật: API-01.

---

### `CMP-03` — Popover quản lý Schema cột
_Mốc: M2 - Tính năng lõi · 3 SP_

#### Bối cảnh
UC-01.1: thêm thuộc tính mới (nút `+` ở cột cuối hoặc menu Properties → New property), cấu hình, đổi kiểu, xoá.

#### Công việc
- [ ] Danh sách kiểu thuộc tính được hỗ trợ; đặt tên; cấu hình tuỳ chọn theo kiểu (nhãn Status theo 3 nhóm, nhãn Select, ID prefix, Date có End date/giờ, Relation/Rollup).
- [ ] Sửa tên/cấu hình; **đổi kiểu** và cảnh báo trước khi ánh xạ giá trị (UC-01.1 A1); sắp xếp/ẩn–hiện cột.
- [ ] **Xoá thuộc tính**: hộp thoại xác nhận cảnh báo **mất dữ liệu vĩnh viễn** (E1); cột Title gốc không có nút xoá/đổi kiểu.
- [ ] Gọi `ctx.services.schema`, bắt `SchemaError`/`ValidationError` và hiển thị lỗi tại đúng ô; sau khi lưu phát `Events.SCHEMA_CHANGED`.

#### Tiêu chí hoàn thành
- [ ] Thêm cột Status với nhãn "Đang làm", "Chờ duyệt" vào nhóm In Progress như ví dụ UC-01.1 và thấy cột mới trên bảng.
- [ ] Thử xoá cột Title → bị chặn rõ ràng.

#### Phụ thuộc
CMP-01. Dữ liệu thật: API-02.

---

### `CMP-04` — Popover Advanced Filter, Multi-level Sort và Group
_Mốc: M3 - Hoàn thiện & tích hợp · 3 SP_

#### Bối cảnh
US-03.1, US-03.2, UC-03.1: người dùng dựng bộ lọc/sắp xếp/nhóm cho View. Kết quả là `FilterGroup`, `SortRule`, `GroupConfig` trong `models/views.py`.

#### Công việc
- [ ] **Filter**: thêm điều kiện (thuộc tính → toán tử theo kiểu → giá trị), `+ Add filter rule`, `Add filter group` lồng nhau, chuyển nối **And/Or**; xoá điều kiện/nhóm.
- [ ] Toán tử theo kiểu: Date có bộ lọc tương đối (Today, Tomorrow, Past week, Next 7 days, Is on or before…), Person có giá trị động **Me**, Status lọc theo nhãn hoặc nhóm. Danh sách `op` lấy từ `FilterEngine.supported_ops` (API-04) — trong lúc chờ dùng bảng tạm.
- [ ] **Sort** xếp chồng nhiều quy tắc, đổi tăng/giảm, **kéo thả đổi thứ tự ưu tiên**.
- [ ] **Group**: chọn thuộc tính, bật "Hide empty groups".
- [ ] Áp dụng qua `on_apply`; luồng "Apply" cập nhật View theo thời gian thực (`Events.VIEW_CONFIG_CHANGED`).

#### Tiêu chí hoàn thành
- [ ] Dựng được cây của UC-03.1: `Status is not Complete AND (Priority is High OR Due Date is on or before Today)` và `to_json()` đúng định dạng `filter_config`.
- [ ] Mở lại popover từ `filter_config` đã lưu thì dựng lại đúng cây.

#### Phụ thuộc
CMP-01. Biên dịch & chạy lọc: API-04, API-05.

---

### `CMP-05` — Modal Template, lịch Repeat, trình tạo Automation
_Mốc: M3 - Hoàn thiện & tích hợp · 3 SP_

#### Bối cảnh
US-05.1, US-05.2, UC-05.1, UC-05.2. Phần logic chạy lịch/quy tắc là của TV-05; TV-03 làm giao diện cấu hình.

#### Công việc
- [ ] **Template modal**: đặt tên mẫu, gán sẵn giá trị thuộc tính (dùng CMP-01), soạn cấu trúc Block mẫu (dùng `BlockEditor`), **Set as default** (UC-05.1 A1).
- [ ] **Repeat**: Every day / Every week (chọn các thứ) / Every month / Every year + giờ khởi tạo (vd. Monday 08:30) → dữ liệu khớp bảng `recurring_schedules`.
- [ ] **Automation builder (When → Do)**: Trigger *Page added* | *Property edited* (thuộc tính + giá trị); Action *Edit property* (giá trị tĩnh hoặc Now/Today/Person who triggered), *Add page to…*, *Edit pages in…* → dữ liệu khớp `database_automations`.
- [ ] Kiểm tra dữ liệu hợp lệ trước khi `Create`; hiển thị cảnh báo khi quy tắc có thể gây vòng lặp (gợi ý, backend vẫn ngắt mạch).

#### Tiêu chí hoàn thành
- [ ] Tạo được ví dụ UC-05.1 (mẫu "Họp đồng bộ Sprint", Every week Monday 08:30) và UC-05.2 (Status is set to Complete → Completed At = Now) với dữ liệu đúng định dạng `docs/data-contract.md`.
- [ ] Ảnh chụp màn hình ba màn hình cấu hình đính kèm PR.

#### Phụ thuộc
CMP-01, CMP-02 (Block editor). Dữ liệu thật: ENG-04, ENG-05.
