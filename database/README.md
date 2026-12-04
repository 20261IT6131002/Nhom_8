# Tài liệu Kiến trúc Cơ sở dữ liệu MySQL 8.0+ — TV-01 (Database Architect)



## 1\. Tổng quan các tệp bàn giao

|Tệp|Mục đích|Ghi chú chạy|
|-|-|-|
|`01\_schema\_mysql.sql`|Khởi tạo CSDL `task\_workspace\_db`, 15 bảng, khóa ngoại, ràng buộc CHECK, Generated Columns, Multi-Valued Indexes, FULLTEXT và Trigger tự sinh mã `TASK-N`|Chạy đầu tiên trên |
|`02\_seed\_data\_mysql.sql`|Bộ dữ liệu mẫu **574 bản ghi** nhất quán trên cả 15 bảng (3 Databases, 52 Pages, 306 Property Values, 88 Blocks, 10 Views/Linked Views, 44 Relations, 12 Dependencies, Templates/Schedules/Automations)|Chạy thứ hai sau schema|
|`03\_verify\_queries\_mysql.sql`|8 nhóm truy vấn kiểm định \& mẫu SQL tối ưu cho TV-04 / TV-05 (lọc AND/OR, `MEMBER OF`, Rollup %, Recursive CTE Sub-items, Dependencies, Cron)|Chạy để kiểm tra dữ liệu và tham khảo query|

## 2\. Sơ đồ Thực thể — Liên kết (ERD)

```mermaid
erDiagram
    users ||--o{ workspaces : owns
    workspaces ||--o{ workspace\_members : has
    users ||--o{ workspace\_members : joins
    workspaces ||--o{ databases : contains
    workspaces ||--o{ pages : contains

    databases ||--o{ property\_definitions : defines
    databases ||--o{ pages : stores
    databases ||--o{ database\_views : renders
    databases ||--o{ task\_dependencies : tracks
    databases ||--o{ database\_templates : provides
    databases ||--o{ recurring\_schedules : schedules
    databases ||--o{ database\_automations : automates

    pages ||--o{ pages : "parent\_page\_id (Sub-items)"
    pages ||--o{ property\_values : has
    property\_definitions ||--o{ property\_values : types
    pages ||--o{ page\_blocks : contains
    page\_blocks ||--o{ page\_blocks : "parent\_block\_id"
    pages ||--o{ database\_views : "host\_page\_id (Linked Views)"

    property\_definitions ||--o{ page\_relations : defines
    pages ||--o{ page\_relations : source\_page
    pages ||--o{ page\_relations : target\_page

    pages ||--o{ task\_dependencies : blocking\_page
    pages ||--o{ task\_dependencies : blocked\_page

    database\_templates ||--o{ recurring\_schedules : triggers
    database\_automations ||--o{ automation\_execution\_logs : logs
```

## 3\. Phân nhóm bảng theo Epic

### Nhóm nền tảng (Users \& Workspaces)

* `users`: Tài khoản người dùng, vai trò và múi giờ mặc định (`Asia/Ho\_Chi\_Minh`).
* `workspaces` \& `workspace\_members`: Không gian làm việc và phân quyền thành viên.

### Nhóm 1 — Lõi Database Động \& "Task-as-a-Page" (EP-01)

* `databases`: Lưu cấu hình từng Database (`Projects`, `Tasks`, `Bug Tracker`), tiền tố mã tự tăng (`id\_prefix`, `id\_sequence`), cờ bật `sub\_items\_enabled`, `dependencies\_enabled`, chế độ tịnh tiến ngày `dependency\_shift\_mode`, và hỗ trợ xóa mềm (`is\_deleted`) để phục vụ trạng thái mất nguồn dữ liệu kèm nút khôi phục trên Linked View (UC-02.2 E1).
* `property\_definitions`: Lưu schema cột động (`title`, `status`, `select`, `multi\_select`, `date`, `person`, `number`, `checkbox`, `id`, `relation`, `rollup`...). Có cột sinh tự động `title\_guard` kết hợp `UNIQUE (database\_id, title\_guard)` để **ép cứng ở tầng CSDL mỗi Database chỉ có duy nhất 1 cột `title` gốc** (US-01.1 AC1).
* `pages`: Mỗi Task/Project là một Page hoàn chỉnh; đồng thời lưu trang Dashboard (`database\_id IS NULL`, `page\_kind = 'dashboard'`). Trigger `trg\_pages\_auto\_task\_code` tự động tăng `id\_sequence` và gán `task\_code` (`TASK-1`, `TASK-2`...) khi chèn bản ghi mới.
* `property\_values`: Lưu giá trị thuộc tính theo mô hình **Hybrid EAV + JSON + Generated Columns** để vừa linh hoạt schema động, vừa đánh B-Tree Index tốc độ cao.
* `page\_blocks`: Lưu nội dung thân trang (`paragraph`, `heading\_1..3`, `to\_do`, `bulleted\_list`, `toggle`, `image`, `file`, `linked\_database`) hỗ trợ lồng khối qua `parent\_block\_id`.

### Nhóm 2 — Hệ thống Đa góc nhìn \& Bộ máy Truy vấn (EP-02 \& EP-03)

* `database\_views`: Lưu 5 góc nhìn (`table`, `board`, `timeline`, `calendar`, `list`) và **Linked Views** (`is\_linked\_view = 1`, `host\_page\_id` trỏ tới trang Dashboard, `database\_id` trỏ trực tiếp về Database nguồn mà không nhân bản dữ liệu). Chứa các cột JSON chuyên biệt: `view\_config`, `filter\_config`, `sort\_config`, `group\_config`, `aggregate\_config`.

### Nhóm 3 — Quan hệ Đồ thị \& Phân rã Task (EP-04)

* `pages.parent\_page\_id`: Khóa ngoại tự tham chiếu + `CHECK (parent\_page\_id <> id)` phục vụ cây Sub-items nhiều cấp (truy vấn bằng `WITH RECURSIVE`).
* `page\_relations`: Liên kết chéo 1-nhiều / nhiều-nhiều giữa 2 Database; đánh index kép `(source\_page\_id, relation\_property\_id)` và `(target\_page\_id, relation\_property\_id)` để TV-05 đồng bộ Two-way relation và tính Rollup tức thời.
* `task\_dependencies`: Quan hệ `blocking\_page\_id` → `blocked\_page\_id` kèm `dependency\_type` (`finish\_to\_start`...) và `lag\_days`, phục vụ vẽ mũi tên SVG trên Gantt Timeline và thuật toán Auto-shift dates.

### Nhóm 4 — Tự động hóa Quy trình \& Tác vụ Lặp lại (EP-05)

* `database\_templates`: Lưu mẫu công việc (`default\_properties`, `template\_blocks`) và cờ `is\_default` (UC-05.1 A1).
* `recurring\_schedules`: Lưu lịch lặp `daily`, `weekly` (`days\_of\_week`), `monthly`, `yearly`, `run\_time`, `timezone` và cột `next\_run\_at` được đánh composite index `(is\_active, next\_run\_at)` để Cron Worker TV-05 quét nhanh.
* `database\_automations`: Lưu quy tắc `trigger\_type` (`page\_added`, `property\_edited`), `trigger\_config`, `actions\_config`, và `max\_recursion\_depth` (mặc định `3`) để chống lặp vô tận (UC-05.2 E1).
* `automation\_execution\_logs`: Ghi nhật ký chuỗi thực thi theo `correlation\_id` và `recursion\_depth` (`success`, `skipped\_loop\_limit`, `failed`).

## 5\. Hợp đồng cấu trúc JSON cho TV-02, TV-03, TV-04, TV-05

### 5.1. `property\_values.value\_json` theo kiểu dữ liệu

* **Status**: `{"option\_id": "st\_doing", "label": "Đang làm", "group": "in\_progress"}`
* **Select**: `{"option\_id": "pri\_high", "label": "High"}`
* **Multi-select**: `{"option\_ids": \["tag\_backend", "tag\_database"]}`
* **Person**: `{"user\_id": "<uuid>", "user\_ids": \["<uuid>"]}`
* **Date**: `{"start": "2026-12-04T09:00:00", "end": "2026-12-08T17:00:00", "include\_time": true}` (đồng thời đồng bộ `val\_date\_start`, `val\_date\_end`)
* **Number**: `{"number": 12.5}`
* **Checkbox**: `{"checked": true}`

### 5.2. `database\_views.filter\_config` (Filter AST cho TV-03 \& TV-04)

Hỗ trợ lồng nhau không giới hạn `AND` / `OR` và các biến động `$ME`, `$TODAY`, `$TOMORROW`, `$NEXT\_7\_DAYS`, `$PAST\_WEEK`:

```json
{
  "operator": "AND",
  "conditions": \[
    { "property\_id": "20000000-0000-4000-8000-000000000203", "op": "group\_is\_not", "value": "complete" },
    {
      "operator": "OR",
      "conditions": \[
        { "property\_id": "20000000-0000-4000-8000-000000000204", "op": "equals", "value": "pri\_high" },
        { "property\_id": "20000000-0000-4000-8000-000000000207", "op": "on\_or\_before", "value": "$TODAY" }
      ]
    }
  ]
}
```

### 5.3. `database\_automations` (`trigger\_config` \& `actions\_config` cho TV-03 \& TV-05)

Hỗ trợ giá trị động `$NOW`, `$TODAY`, `$TRIGGER\_USER`:

```json
{
  "trigger\_config": {
    "property\_id": "20000000-0000-4000-8000-000000000203",
    "operator": "group\_is\_set\_to",
    "value": "complete"
  },
  "actions\_config": \[
    {
      "action": "edit\_property",
      "property\_id": "20000000-0000-4000-8000-000000000208",
      "value": "$NOW"
    }
  ]
}
```

## 6\. Thống kê Bộ dữ liệu Mẫu (`02\_seed\_data\_mysql.sql`)

|Bảng|Số bản ghi|Nội dung chính|
|-|-:|-|
|`users`|8|Team Lead, PM, Backend, Frontend, UI/UX, DevOps, QA, Viewer|
|`workspaces`|1|TaskFlow Product Engineering|
|`workspace\_members`|8|Thành viên thuộc Workspace|
|`databases`|3|`Projects` (PROJ), `Tasks` (TASK), `Bug Tracker` (BUG)|
|`property\_definitions`|24|Đầy đủ Title, ID, Status 3 nhóm, Select, Multi-select, Date, Person, Number, Checkbox, Relation, Rollup|
|`pages`|52|6 Projects, 36 Tasks (gồm 10 Sub-items tới 2 cấp), 8 Bugs, 2 Dashboards|
|`property\_values`|306|Dữ liệu thuộc tính trải quanh mốc 2026-12-04 để test mọi bộ lọc ngày tương đối|
|`page\_blocks`|88|Checklist To-do, Heading, Toggle có khối con, Callout, 2 khối `linked\_database`|
|`database\_views`|10|Đủ 5 góc nhìn (Table, Board, Timeline, Calendar, List) + 2 Linked Views (`$ME`, Quá hạn)|
|`page\_relations`|44|36 liên kết Task → Project (tính Rollup %) + 8 liên kết Bug → Task|
|`task\_dependencies`|12|Chuỗi phụ thuộc Blocking/Blocked by (DAG đã kiểm định không vòng lặp)|
|`database\_templates`|4|Gồm mẫu "Họp đồng bộ Sprint", mẫu mặc định Task, Bug Report, Retro|
|`recurring\_schedules`|4|Lịch Weekly Thứ Hai 08:30 AM, Daily, Monthly, Yearly|
|`database\_automations`|4|Ghi nhận Completed At = `$NOW`, gán QA khi Chờ duyệt, tạo Task khi có Bug Critical|
|`automation\_execution\_logs`|6|5 log thành công + 1 log `skipped\_loop\_limit` minh họa ngắt mạch chống lặp|
|**Tổng cộng**|**574**|**Đạt yêu cầu \~500 bản ghi mẫu dùng chung toàn nhóm**|



