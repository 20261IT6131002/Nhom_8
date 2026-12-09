---
title: TV-02: UI/UX Dev 1 — Chuyên trách Màn hình Đa góc nhìn (17 SP)
issue: 2
labels: owner:tv-02, type:assignment
milestone: Bài tập lớn
---

**Người phụ trách:** TV-02 · **Vai trò:** UI/UX Dev 1 — màn hình Đa góc nhìn (17 SP) · **Phạm vi:** toàn bộ khung hiển thị dữ liệu chính (Main Canvas).

> Đây là **issue duy nhất của TV-02**. Mỗi *nhiệm vụ* có mã riêng (vd. `VIEW-03`) — mã xuất hiện trong tên nhánh, trong
> `TODO(...)` của mã nguồn và trong tiêu đề PR. Cách nhận và làm việc: xem issue **#8 [HƯỚNG DẪN] Cách nhận và làm việc với issue**.
> Tiến độ = số ô đã tick / tổng số ô (GitHub tự hiển thị).

**Nhiệm vụ cốt lõi (theo tài liệu Chia việc):** làm việc **100% dựa trên cấu trúc JSON đầu vào cố định (Mock Props)** và "bắn ra" các
callback (vd. `on_card_drop`, `on_date_range_resize`) mà **không cần biết Backend xử lý ra sao**.

- Mock Props: `src/task_workspace/ui/mock_props.py` (`ViewProps`, `MOCK_VIEW_PROPS`).
- Callback: `src/task_workspace/ui/callbacks.py` (`ViewCallbacks`) — đổi chữ ký phải báo TV-03/TV-04.
- Component ô thuộc tính do **TV-03** cung cấp (`ui/components/property_cells.py`, `create_cell(...)`); trong lúc chờ, hiển thị bằng nhãn chữ.
- Khung: `ui/views/database_screen.py` + `table_view.py`, `list_view.py`, `board_view.py`, `timeline_view.py`, `calendar_view.py`, `linked_view_embed.py`.
- Vẽ đường nối, thanh Gantt: dùng `tkinter.Canvas` (tài liệu gọi "SVG" cho bản web; ở Tkinter dùng đường `create_line`).

## Danh sách nhiệm vụ

| Mã | Nhiệm vụ | Mốc | SP |
|---|---|---|---|
| `VIEW-01` | Khung chuyển đổi Tab View và thanh công cụ cơ bản của Database (US-02.1) | M1 - Nền tảng | 3 |
| `VIEW-02` | Table View (cuộn ngang, đổi độ rộng cột, dòng tính toán chân cột) và List View (US-02.1) | M2 - Tính năng lõi | 3 |
| `VIEW-03` | Board View (Kanban theo Status/Select/Person, kéo thả thẻ giữa các cột) (US-02.1) | M2 - Tính năng lõi | 3 |
| `VIEW-04` | Timeline View (Gantt, kéo giãn 2 đầu thanh) và Calendar View (US-02.1) | M2 - Tính năng lõi | 4 |
| `VIEW-05` | Khung nhúng Linked View trên trang Dashboard (US-02.2) | M3 - Hoàn thiện & tích hợp | 2 |
| `VIEW-06` | Nút xổ cây Sub-items trên bảng và đường nối giữa các thanh Timeline cho Dependencies (US-04.2) | M3 - Hoàn thiện & tích hợp | 2 |

---

### `VIEW-01` — Khung Tab View và thanh công cụ Database
_Mốc: M1 - Nền tảng · 3 SP_

#### Bối cảnh
Màn hình một Database: thanh tab các View + toolbar + vùng hiển thị layout (`ui/views/database_screen.py`, hiện chỉ có khung). Cửa sổ gốc `ui/app.py` cũng do TV-02 phụ trách.

#### Công việc
- [ ] Thanh tab: tạo View mới (nút `+`, chọn layout, đặt tên), đổi tên, **kéo thả sắp xếp thứ tự tab** (US-02.1 AC1) → `on_view_create`, `on_view_rename`, `on_view_reorder`.
- [ ] Chọn tab → dựng đúng layout trong `canvas` và gọi `render(props)`; giữ nguyên tab đang chọn khi `render` lại.
- [ ] Toolbar: Filter, Sort, Group, Properties, `+ New` → `on_open_filter/sort/group/properties`, `on_page_create` (popover do TV-03).
- [ ] Danh sách Database ở cột trái của `app.py` (mock), chọn Database → phát `Events.DATABASE_SELECTED`.
- [ ] Layout Timeline/Calendar chưa có cột Date: hiện lời nhắc chọn thuộc tính Date (`on_date_property_pick`) — việc tự tạo cột là của TV-04 (API-03).
- [ ] Chạy được với `MOCK_VIEW_PROPS`, không cần MySQL.

#### Tiêu chí hoàn thành
- [ ] Mở ứng dụng thấy đủ 5 loại tab chuyển qua lại được; kéo thả tab đổi thứ tự và bắn `on_view_reorder` đúng danh sách.
- [ ] Mọi callback được gọi với đúng chữ ký (test bằng callback giả, `@pytest.mark.gui`).
- [ ] Chụp ảnh màn hình đính kèm PR.

#### Phụ thuộc
Không (làm với Mock Props). Tích hợp dữ liệu thật khi API-03 xong.

---

### `VIEW-02` — Table View và List View
_Mốc: M2 - Tính năng lõi · 3 SP_

#### Bối cảnh
Hai layout nhập liệu chính (US-02.1). Mỗi ô nhúng component của TV-03.

#### Công việc
- [ ] Table: tiêu đề cột theo `properties`, hàng theo `pages` (hoặc theo `groups` nếu có Group, có thu gọn/mở nhóm); **cuộn ngang/dọc**.
- [ ] **Đổi độ rộng cột** bằng kéo mép → `on_column_resize(property_id, width)`; tôn trọng `view_config.properties_visibility`.
- [ ] **Dòng Calculate chân cột**: chọn hàm (Count all, Count values, Percent empty/not empty, Sum, Average, Min, Max, Date range) → `on_calculate_change`; hiện giá trị từ `totals`/`groups[].aggregates`.
- [ ] Sửa ô trực tiếp → `on_cell_edit`; nút `OPEN` khi rê chuột vào tên → `on_row_open`; `+ New` → `on_page_create`.
- [ ] List View: mỗi bản ghi một dòng gọn, chỉ hiện các thuộc tính được bật.
- [ ] Kéo dòng giữa các nhóm → `on_page_drop_group` (UC-03.2 A1).

#### Tiêu chí hoàn thành
- [ ] Render mượt với ≥ 500 bản ghi mẫu (không treo UI; vẽ lười hoặc phân trang).
- [ ] Test GUI với Mock Props; callback đúng chữ ký.

#### Phụ thuộc
VIEW-01. Ô thuộc tính: CMP-01 (dùng nhãn chữ trong lúc chờ).

---

### `VIEW-03` — Board View (Kanban)
_Mốc: M2 - Tính năng lõi · 3 SP_

#### Bối cảnh
US-02.1, UC-02.1: chia cột theo Status/Select/Person, kéo thả thẻ để đổi giá trị thuộc tính.

#### Công việc
- [ ] Cột theo `view_config.board_group_by_property_id` (hoặc `groups`); Status chia đúng 3 nhóm To-do / In Progress / Complete; có cột "Không có giá trị".
- [ ] Thẻ hiện tiêu đề + các thuộc tính trong `view_config.card_properties`.
- [ ] **Kéo thả thẻ** giữa các cột và đổi thứ tự trong cột → `on_card_drop(page_id, new_group_key, before_page_id)`; thẻ trở về chỗ cũ nếu thả ngoài vùng hợp lệ.
- [ ] Chọn thuộc tính nhóm cột (Status, Select, Person); `+ New` trong từng cột → `on_page_create({thuộc_tính: giá_trị_cột})`.
- [ ] Mở chi tiết khi bấm thẻ → `on_row_open`.

#### Tiêu chí hoàn thành
- [ ] Kéo thẻ từ To-do sang In Progress bắn đúng một `on_card_drop` với khoá nhóm In Progress.
- [ ] Ẩn nhóm trống khi `hide_empty_groups`.

#### Phụ thuộc
VIEW-01. Thẻ dùng component của CMP-01.

---

### `VIEW-04` — Timeline View (Gantt) và Calendar View
_Mốc: M2 - Tính năng lõi · 4 SP_

#### Bối cảnh
Hai layout theo trục thời gian (US-02.1 AC3), cần một thuộc tính Date.

#### Công việc
- [ ] Timeline: trục ngày (thang tuần/tháng theo `view_config.timeline_scale`), mỗi bản ghi một thanh theo `start`–`end`, vạch "hôm nay", cuộn ngang.
- [ ] **Kéo giãn 2 đầu thanh** đổi ngày bắt đầu/kết thúc → `on_date_range_resize(page_id, start_iso, end_iso)`; kéo cả thanh để dời; làm tròn theo ngày.
- [ ] Calendar: lưới tháng/tuần (`calendar_mode`), bản ghi đặt theo ngày của thuộc tính Date; bản ghi nhiều ngày nối qua các ô.
- [ ] Hỗ trợ Group trên Timeline (nhóm thu gọn/mở rộng).
- [ ] Bản ghi thiếu ngày → liệt kê riêng, không làm vỡ bố cục.

#### Tiêu chí hoàn thành
- [ ] Test với Mock Props: kéo mép phải thanh 2 ngày → `on_date_range_resize` nhận đúng ngày mới.
- [ ] Ảnh chụp màn hình hai layout đính kèm PR.

#### Phụ thuộc
VIEW-01.

---

### `VIEW-05` — Khung nhúng Linked View trên Dashboard
_Mốc: M3 - Hoàn thiện & tích hợp · 2 SP_

#### Bối cảnh
US-02.2: Dashboard cá nhân hoá, mỗi khối nhúng một View của Database gốc và có bộ lọc riêng (vd. "Việc của tôi hôm nay", "Việc quá hạn").

#### Công việc
- [ ] `LinkedViewEmbed`: tên khối + biểu tượng **↗** (trỏ về Database gốc), nội dung là một layout (List/Board/...) dùng lại lớp View của VIEW-02/03.
- [ ] Trang Dashboard xếp nhiều khối nhúng theo chiều dọc, mỗi khối cuộn độc lập.
- [ ] Trạng thái **mất nguồn dữ liệu** (Database gốc vào thùng rác) + nút khôi phục → `on_linked_source_restore` (UC-02.2 E1).
- [ ] Thao tác thêm/sửa/xoá trong khối dùng đúng các callback như View gốc (tác động thẳng Database gốc).

#### Tiêu chí hoàn thành
- [ ] Hai khối nhúng cùng một Database với bộ lọc khác nhau hiển thị độc lập (Mock Props).
- [ ] `render(props, source_available=False)` hiện thông báo + nút khôi phục.

#### Phụ thuộc
VIEW-02, VIEW-03. Dữ liệu thật: API-03.

---

### `VIEW-06` — Sub-items trên bảng và đường nối Dependencies
_Mốc: M3 - Hoàn thiện & tích hợp · 2 SP_

#### Bối cảnh
US-04.2, UC-04.2: Task cha–con nhiều cấp và ràng buộc Blocking / Blocked by.

#### Công việc
- [ ] Table: **nút mũi tên xổ/thu** cây Sub-items theo `parent_page_id` (thụt lề theo cấp) → `on_subitem_toggle`; menu `+ New sub-item` → `on_subitem_create`.
- [ ] Timeline: **vẽ đường nối mũi tên** giữa thanh blocking và blocked theo `props["dependencies"]` (`Canvas.create_line` có đầu mũi tên, đi vòng hợp lý khi thanh chồng nhau).
- [ ] **Kéo điểm nối tròn** từ cạnh phải thanh A sang cạnh trái thanh B → `on_dependency_create(blocking, blocked)`; hiển thị lỗi khi Backend từ chối vòng lặp (nhận qua `Events.STATUS_MESSAGE`).
- [ ] Chỉ hiện các điều khiển này khi `database.sub_items_enabled` / `dependencies_enabled` bật.

#### Tiêu chí hoàn thành
- [ ] Mock Props 3 cấp Sub-items xổ/thu đúng; đường nối bám theo khi thanh bị kéo giãn.
- [ ] Ảnh chụp màn hình Timeline có đường nối đính kèm PR.

#### Phụ thuộc
VIEW-02, VIEW-04. Logic chặn vòng lặp: ENG-03.
