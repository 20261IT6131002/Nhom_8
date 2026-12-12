# Hợp đồng dữ liệu JSON

Các cột JSON của schema (`database/01_schema_mysql.sql`) và dữ liệu mẫu (`database/02_seed_data_mysql.sql`) dùng quy ước dưới đây.
Dataclass tương ứng ở `src/task_workspace/models/`. **Đổi định dạng phải báo cả nhóm**; TV-01 (DB-02, DB-04) giữ tài liệu này
đồng bộ với dữ liệu mẫu, TV-04 (API-02, API-04) bổ sung chi tiết khi chốt.

## 1. `property_values.value_json` theo kiểu thuộc tính

| Kiểu | JSON | Ghi chú |
|---|---|---|
| `title`, `text`, `url` | `{"text": "..."}` | `val_text` sinh từ `$.text` |
| `number` | `{"number": 16}` | `val_number` sinh từ `$.number` |
| `checkbox` | `{"checked": true}` | `val_bool` |
| `status` | `{"option_id": "st_doing", "label": "Đang làm", "group": "in_progress"}` | `group` ∈ `todo` \| `in_progress` \| `complete` |
| `select` | `{"option_id": "...", "label": "..."}` | |
| `multi_select` | `{"option_ids": ["..."]}` | multi-valued index trên `$.option_ids` |
| `person` | `{"user_id": "<uuid>"}` hoặc `{"user_ids": [...]}` | `val_user_id` / multi-valued index |
| `date` | `{"start": "2026-12-02", "end": "2026-12-05", "include_time": false}` | `val_date_start/end` đồng bộ từ JSON |
| `relation` | không lưu ở đây — dùng bảng `page_relations` | |
| `rollup` | `{"number": 60}` (hoặc `{"date": ...}`) — nơi lưu/tính do ENG-02 chốt | |
| `id` | do trigger/`SchemaService.next_task_code` sinh vào `pages.task_code` | |

## 2. `property_definitions.config`

- `status`: `{"groups": {"todo": [{"id","label","color"}], "in_progress": [...], "complete": [...]}}` — luôn đủ 3 nhóm.
- `select`/`multi_select`: `{"options": [{"id","label","color"}]}`.
- `date`: `{"include_time": bool, "allow_end_date": bool}`. `id`: `{"prefix": "TASK"}`.
- `relation`: `{"target_database_id", "two_way": bool, "reverse_property_id", "cardinality": "many_to_many"|"one_to_many"}`.
- `rollup`: `{"relation_property_id", "target_property_id", "function": "count"|"percent_checked"|"percent_per_group"|"sum"|"earliest"|"latest", "group": "complete", "display": "number"|"bar"|"ring"}`.

### 2.1 Giá trị mặc định của thuộc tính (TV-04 API-02)

Giá trị mặc định được **ghi sẵn vào `property_values`** khi tạo Task và khi thêm thuộc tính vào Database đã có Task; việc thêm thuộc tính cùng các giá trị này nằm trong một transaction. Quy ước:

| Kiểu | Giá trị mặc định |
|---|---|
| `title` | `{"text": ""}` (Title của Task sẽ ghi đè bằng tiêu đề trang) |
| `status` | option đầu tiên trong nhóm `todo`, trừ khi config có `default_option_id` |
| `select` | option có `default_option_id`, nếu không thì option đầu tiên; không có option thì để trống |
| `text`, `url`, `number`, `checkbox` | Text/URL để trống nghĩa là không có hàng; Number là `{"number": 0}`; Checkbox là `{"checked": false}` |
| `multi_select`, `person`, `date` | Giá trị để trống nghĩa là không có hàng `property_values` |
| `id`, `created_time`, `last_edited_time`, `relation`, `rollup` | Không ghi `property_values`; giá trị do trigger hoặc service chuyên biệt cung cấp |

Khi đổi kiểu `Select` sang `Status`, option được ghép theo label không phân biệt hoa thường. Các label không có option đích được lưu cùng `option_id` và label cũ với `group: null`, để người dùng còn đọc và khôi phục được nội dung; chúng chưa thuộc một nhóm Status cho tới khi được ánh xạ thủ công.

## 3. `database_views`

- `view_config`: `{"properties_visibility": [{"property_id","visible","width"}], "date_property_id", "board_group_by_property_id", "card_properties": [...], "timeline_scale": "week"|"month", "calendar_mode": "month"|"week", "open_mode": "side_peek"|"center_peek"|"full_page", "show_sub_items", "show_dependencies", "show_source_arrow"}`.
- `filter_config` (Filter AST, `FilterGroup.to_json()`):
  `{"operator": "AND"|"OR", "conditions": [ {"property_id","op","value"} | <nhóm lồng nhau> ]}`.
  `op` theo kiểu: Text/URL/Title (`equals`, `not_equals`, `contains`, `does_not_contain`, `starts_with`, `ends_with`, `is_empty`, `is_not_empty`); Number (`equals`, `not_equals`, `gt`, `gte`, `lt`, `lte` và alias `greater_than`, `less_than`, `is_greater_than`, `is_less_than`, `is_at_least`, `is_at_most`); Date (`equals`, `not_equals`, `before`, `after`, `on_or_before`, `on_or_after`, `today`, `tomorrow`, `yesterday`, `past_week`, `next_7_days`, `within`, `is_empty`, `is_not_empty`); Status (`equals`, `not_equals`, `group_is`, `group_is_not`); Select (`equals`, `not_equals`, `is`, `is_not`); Multi-select (`contains`, `does_not_contain`, `contains_any`, `contains_all`); Person/Relation (`contains`, `does_not_contain`, `contains_any`); Checkbox (`equals`, `is`). Mọi kiểu động hỗ trợ `is_empty`/`is_not_empty`.
  Biến `value`: `$ME` (Person/Relation; cần user hiện tại), `$TODAY`, `$NOW`, `$NEXT_7_DAYS`, `$PAST_WEEK`, `$TOMORROW`.
- Filter compiler chỉ sinh cột SQL từ allowlist theo kiểu; mọi ID, giá trị và chuỗi tìm kiếm là tham số `%s`. Date relative lấy mốc `now` tiêm được khi test và dùng múi giờ `Asia/Ho_Chi_Minh` khi chạy thật.
- `sort_config`: `[{"property_id", "direction": "asc"|"desc"}]` — thứ tự mảng = thứ tự ưu tiên.
- `group_config`: `{"property_id", "hide_empty_groups": bool}`.
- `aggregate_config`: `{"<property_id>": "count_all"|"count_values"|"percent_empty"|"percent_not_empty"|"sum"|"average"|"min"|"max"|"date_range"}`.

## 4. Template / Lịch lặp / Automation

- `database_templates.default_properties`: `{"<property_id>": <value_json>}`; `template_blocks`: `[{"block_type","content","children": [...]}]`.
- `recurring_schedules`: `frequency` + `interval_value`, `days_of_week` (`["MON","WED"]`), `day_of_month`, `month_of_year`, `run_time`, `timezone`, `next_run_at`.
- `database_automations.trigger_config`:
  - `property_edited`: `{"property_id", "operator": "is_set_to"|"group_is_set_to", "value"}`;
  - `page_added`: `{"filter": {"property_id", "operator", "value"}}` (tuỳ chọn).
- `database_automations.actions_config`: danh sách
  `{"action": "edit_property", "property_id", "value": <tĩnh | "$NOW" | "$TODAY" | "$TRIGGERED_BY">}`,
  `{"action": "add_page_to", "target_database_id", "properties": {...}}`, `{"action": "edit_pages_in", ...}`.

## 5. Kết quả truy vấn cho UI (`ViewProps`)

Xem `src/task_workspace/ui/mock_props.py`: `database`, `properties`, `view`, `views`, `groups`, `pages` (kèm `values` theo `property_id`),
`dependencies`, `totals`, `current_user_id`. `QueryEngine.run_view` (API-05) trả dữ liệu đúng dạng này.
