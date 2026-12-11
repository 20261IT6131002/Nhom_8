# Kiến trúc

## 1. Phân tầng

```mermaid
flowchart TB
  subgraph UI["ui/ — Tkinter"]
    V["views/ (TV-02)"] --- C["components/ (TV-03)"]
    V <--> EB((EventBus))
  end
  subgraph SVC["services/ — nghiệp vụ"]
    S4["TV-04: Database/Page/Block, Schema, View, FilterEngine, QueryEngine"]
    S5["TV-05: Relation, Rollup, Graph, RecurringWorker, Automation"]
    S4 -- phát --> HB((HookBus))
    HB -- lắng nghe --> S5
  end
  subgraph REPO["repositories/ — SQL"]
    R["database, page, block, property, view, relation, dependency, template, schedule, automation"]
  end
  DB[(MySQL 8)]
  V -->|callback| SVC
  C --> SVC
  SVC --> REPO --> DBL["db.Database<br/>pool + transaction"] --> DB
  SVC -.dùng.-> M["models/ dataclass + Filter AST"]
  REPO -.trả về.-> M
```

| Tầng | Được phép | Không được phép |
|---|---|---|
| `ui/views` | vẽ theo `ViewProps`, gọi `ViewCallbacks` | SQL, service/repository trực tiếp, `mysql.connector` |
| `ui/components` | component thuần (`value` vào, `on_change` ra); cửa sổ/popover gọi service qua `ctx.services` | SQL, gọi repository |
| `services/` | validate, quy tắc nghiệp vụ, gọi repository, phát/lắng nghe hook, ném `TaskWorkspaceError` | `tkinter`, SQL |
| `repositories/` | SQL tham số hoá qua `db.Database`, trả về `models` | quy tắc nghiệp vụ, `tkinter` |
| `db/` | `mysql.connector`, pool, transaction | biết về nghiệp vụ |

`bootstrap.build_container()` là nơi duy nhất lắp ráp đối tượng (Dependency Injection) → unit test chỉ cần truyền
repository giả vào service.

## 2. Làm việc song song: Mock Props + Callback + Hook

- **TV-02/TV-03** làm việc với `ui/mock_props.py` (`ViewProps`) và `ui/callbacks.py` (`ViewCallbacks`): View chỉ vẽ dữ liệu
  nhận được và "bắn" callback, không biết Backend ra sao. Khi API sẵn sàng, `ui/app.py` thay Mock Props bằng
  `ctx.services.queries.run_view(...)` và nối callback vào service.
  - `ui/mock_session.py` (`MockSession`) nối `ViewCallbacks` vào Mock Props để `python main.py` chạy được không cần MySQL
    (chọn/tạo/đổi tên/kéo thả tab View, sửa ô, kéo thẻ Board, kéo giãn thanh Timeline, nối Dependency, Dashboard mẫu).
    Khi API-03 xong, thay bằng callback gọi `ViewService`/`QueryEngine`; các View không đổi.
  - Quy ước `ViewCallbacks` bổ sung trong quá trình làm VIEW-0x: `on_date_property_pick("")` = Database chưa có cột Date,
    nhờ Backend tạo (UC-02.1 E1); `on_calculate_change(pid, "")` = bỏ hàm chân cột; `on_board_group_by_change(pid)` = đổi
    thuộc tính chia cột Board. `props["views"][i]` mang thêm `view_config` của View đó.
  - Bố cục `ui/views/`: `database_screen.py` (tab + toolbar + canvas) → `layouts.py` (bảng layout → lớp View) →
    `table_view.py`/`list_view.py` (chung `record_tree.py`), `board_view.py`, `timeline_view.py`, `calendar_view.py`;
    `linked_view_embed.py` dùng lại đúng các lớp View đó cho khối nhúng Dashboard. Hàm thuần (không cần Tk) ở
    `value_format.py`, `dates.py`, và các hàm `compute_columns`, `dependency_path`… để test không cần màn hình.
- **TV-04 → TV-05** qua `services/hooks.py`: TV-04 phát `Hooks.PAGE_ADDED`, `PROPERTY_EDITED`, `DATES_CHANGED`… sau khi ghi DB;
  mỗi engine của TV-05 có `attach()` để đăng ký. TV-04 không import engine của TV-05.
- **TV-01** cung cấp schema + dữ liệu mẫu (`database/`) và lớp `db.Database` để mọi người chạy trên MySQL thật.

## 3. Các kỹ thuật Python nâng cao được áp dụng

| Kỹ thuật | Ở đâu | Nhiệm vụ |
|---|---|---|
| Repository pattern | `repositories/` | API-01…, ENG-01… |
| Dependency Injection / Composition root | `bootstrap.py` | — |
| Observer (EventBus / HookBus) | `utils/event_bus.py`, `ui/events.py`, `services/hooks.py` | VIEW-01, ENG-02, ENG-05 |
| Composite / AST (cây Filter lồng nhau) + Visitor biên dịch SQL | `models/views.py`, `services/filter_engine.py` | API-04 |
| Context manager (`with db.transaction()`) | `db/connection.py` | DB-05 |
| Đồ thị: DFS/BFS, sắp xếp tô-pô khi lan truyền ngày | `services/graph_engine.py` | ENG-03 |
| Đa luồng (`threading`) cho Worker nền + `queue` | `services/recurring_worker.py` | ENG-04 |
| Dataclass, `Enum`, `TypedDict`, type hint | `models/`, `ui/mock_props.py` | — |
| Logging theo module, `RotatingFileHandler` | `logging_setup.py` | — |
| Kiểm thử: pytest, fixture, parametrize, mock, marker | `tests/` | mọi nhiệm vụ |

## 4. Đa luồng (quan trọng với Tkinter)

Tkinter **không an toàn đa luồng**: chỉ luồng chính được chạm vào widget. Luồng nền (Recurring Worker, auto-save, truy vấn
lớn) phải gửi kết quả về luồng UI bằng `widget.after(0, callback)` hoặc một `queue.Queue` được thăm dò định kỳ bằng `after`.
`EventBus.publish` của UI cũng chỉ được gọi từ luồng UI; `HookBus` của nghiệp vụ được gọi trên luồng đang ghi dữ liệu.

## 5. Luồng dữ liệu mẫu — kéo thẻ trên Board

1. `BoardView` phát hiện thả thẻ → `callbacks.on_card_drop(page_id, new_group_key, before_page_id)`.
2. `app.py` nối callback tới `PageService.set_property_value(page_id, status_id, {...})`.
3. `PageService` ghi DB rồi phát `Hooks.PROPERTY_EDITED(old, new)`.
4. `RollupEngine` tính lại % của Project; `AutomationEngine` chạy quy tắc "Status → Complete ⇒ Completed At = Now"
   (có đếm độ sâu đệ quy); `GraphEngine` dời ngày nếu cần.
5. UI phát `Events.PAGES_CHANGED` → mọi View nạp lại bằng `QueryEngine.run_view(...)`.

## 6. Hợp đồng chung (đổi phải báo cả nhóm)

- `models/*` (dataclass, Filter AST, `ViewQuery`) và định dạng JSON trong [data-contract.md](data-contract.md)
- `ui/mock_props.ViewProps` và `ui/callbacks.ViewCallbacks`
- Chữ ký public của `services/*` và `repositories/*`
- Tên + payload của `Events` (`ui/events.py`) và `Hooks` (`services/hooks.py`)
- Schema `database/01_schema_mysql.sql` (chỉ thêm migration/ghi chú thay đổi, báo TV-01)
