# Kiến trúc

## 1. Phân tầng

```mermaid
flowchart TB
  subgraph UI["ui/ — Tkinter"]
    V[Views / Widgets] --- VM[ViewManager]
    V <--> EB((EventBus))
  end
  subgraph SVC["services/ — nghiệp vụ"]
    A[AuthService]; N[NoteService]; NB[NotebookService]; T[TagService]; E[ExportService]; S[SettingsService]
  end
  subgraph REPO["repositories/ — SQL"]
    UR[UserRepo]; NR[NoteRepo]; NBR[NotebookRepo]; TR[TagRepo]
  end
  DB[(MySQL 8)]
  V -->|gọi| SVC
  SVC --> REPO --> DBL[db.Database<br/>pool + transaction] --> DB
  SVC -.dùng.-> M[models/ dataclass]
  REPO -.trả về.-> M
```

| Tầng | Được phép | Không được phép |
|---|---|---|
| `ui/` | gọi service, publish/subscribe `EventBus`, `tkinter` | SQL, gọi repository, `mysql.connector` |
| `services/` | validate, quy tắc nghiệp vụ, gọi repository, ném `NotesAppError` | `tkinter`, SQL |
| `repositories/` | SQL tham số hoá qua `db.Database`, trả về `models` | quy tắc nghiệp vụ, `tkinter` |
| `db/` | `mysql.connector`, pool, transaction, migration | biết về nghiệp vụ |

`bootstrap.build_container()` là nơi duy nhất lắp ráp đối tượng (Dependency Injection) → unit test chỉ cần
truyền fake repository vào service.

## 2. Các mẫu thiết kế / kỹ thuật Python nâng cao được áp dụng

| Kỹ thuật | Ở đâu | Nhiệm vụ |
|---|---|---|
| Repository pattern | `repositories/` | DB-04, *-01 |
| Dependency Injection / Composition root | `bootstrap.py` | — |
| Observer (EventBus) | `ui/events.py` | APP-01 |
| Context manager (`with db.transaction()`) | `db/connection.py` | DB-03 |
| Decorator (`@retry`, `@log_call`, `@debounce`) | `utils/decorators.py` | APP-04 |
| Generator / lazy iteration | `ExportService.iter_all_notes` | APP-03 |
| Đa luồng (`threading`, `queue`) + `after()` | tự lưu nền | NOTE-05 |
| Dataclass, `Enum`, `Generic[T]`, type hint | `models/` | — |
| Logging cấu hình theo module, `RotatingFileHandler` | `logging_setup.py` | APP-04 |
| Mật khẩu: PBKDF2-HMAC, so sánh hằng định | `utils/security.py` | AUTH-02 |
| Kiểm thử: pytest, fixture, parametrize, mock, marker | `tests/` | APP-05 |

## 3. Đa luồng (quan trọng với Tkinter)

Tkinter **không an toàn đa luồng**: chỉ luồng chính được chạm vào widget. Luồng nền (tự lưu, xuất file) phải
gửi kết quả về luồng UI bằng `widget.after(0, callback)` hoặc một `queue.Queue` được thăm dò định kỳ bằng `after`.
`EventBus.publish` cũng chỉ được gọi từ luồng UI.

## 4. Luồng dữ liệu mẫu — sửa ghi chú

1. `NoteEditor` phát hiện thay đổi → debounce → `ctx.services.notes.update_note(id, content=...)`.
2. `NoteService` kiểm tra quyền sở hữu (`session.require_user()`), validate → `NoteRepository.update(...)`
   + `add_version(...)` trong một transaction.
3. Service trả `Note` mới → editor `bus.publish(Events.NOTE_SAVED, note=note)`.
4. `NoteList` subscribe `NOTE_SAVED` → cập nhật dòng tương ứng; `StatusBar` hiện "Đã lưu".

## 5. Hợp đồng chung (đổi phải báo cả nhóm)

- `models/*` (dataclass + `NoteQuery`, `Page`)
- Chữ ký phương thức public trong `services/*` và `repositories/*`
- `Events` trong `ui/events.py` (tên + payload)
- Schema `sql/migrations/*` (chỉ thêm migration mới)
