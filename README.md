# Ứng dụng Ghi chú Cá nhân (Tkinter + MySQL)

Bài tập lớn môn **Lập trình Python nâng cao** — Nhóm 8.

Ứng dụng desktop cho phép người dùng đăng ký/đăng nhập và quản lý ghi chú cá nhân: soạn thảo, phân loại theo
**sổ tay** và **thẻ**, ghim, lưu trữ, thùng rác, tìm kiếm toàn văn, lịch sử phiên bản, xuất/nhập dữ liệu,
giao diện sáng/tối. Dữ liệu lưu trong **MySQL 8**, giao diện **Tkinter/ttk**.

## Kiến trúc nhanh

```
UI (Tkinter)  →  Service (nghiệp vụ)  →  Repository (SQL)  →  MySQL
        ↖────────── EventBus (Observer) ──────────↗
```

Chi tiết: [docs/architecture.md](docs/architecture.md) · CSDL: [docs/database.md](docs/database.md) ·
Phân công: [docs/team-assignment.md](docs/team-assignment.md) · Quy trình làm việc: [CONTRIBUTING.md](CONTRIBUTING.md)

## Cài đặt

Yêu cầu: **Python 3.10+** (có Tkinter — bản cài từ python.org đã kèm sẵn) và **MySQL 8.0.17+**.

```bash
# 1. Môi trường ảo + thư viện
python -m venv .venv
.venv\Scripts\activate            # Windows   (Linux/macOS: source .venv/bin/activate)
pip install -r requirements-dev.txt

# 2. Cấu hình
copy .env.example .env            # rồi sửa NOTES_DB_USER / NOTES_DB_PASSWORD

# 3. Tạo CSDL (một lần, bằng tài khoản root)
mysql -u root -p < sql/00_create_database.sql
mysql -u root -p notes_app_db < sql/migrations/001_init.sql
#   (sau nhiệm vụ DB-04 sẽ có lệnh tự chạy migration)

# 4. Chạy
python main.py                    # hoặc: python -m notes_app  (sau pip install -e .)
```

## Kiểm thử & chất lượng

```bash
pytest                      # unit test (không cần MySQL)
pytest -m integration       # cần MySQL test, xem tests/integration/README.md
ruff check .                # lint
pytest --cov                # độ phủ
```

## Cấu trúc thư mục

```
.
├── src/notes_app/
│   ├── config.py, exceptions.py, logging_setup.py, bootstrap.py   # nền tảng + composition root
│   ├── db/            # connection pool, transaction, migration runner      (TV-01)
│   ├── models/        # dataclass: User, Note, Notebook, Tag, NoteQuery...  (hợp đồng dữ liệu)
│   ├── repositories/  # SQL thuần theo từng bảng                           (TV-01..04)
│   ├── services/      # quy tắc nghiệp vụ                                  (TV-02..05)
│   ├── ui/            # app, view_manager, events, views/, widgets/        (TV-02..05)
│   └── utils/         # security, validators, decorators
├── sql/               # 00_create_database.sql, migrations/, seed/
├── tests/             # unit/ và integration/
├── docs/              # kiến trúc, CSDL, phân công, nội dung 6 issue
├── scripts/           # create_issues.py (đăng issues lên GitHub)
├── database/          # ⚠ thiết kế CSDL "TaskFlow" có từ trước — KHÔNG thuộc dự án này, xem docs/team-assignment.md
└── .github/           # CI, template issue/PR
```

## Trạng thái

Khung xương đã dựng sẵn: ứng dụng mở được cửa sổ với các màn hình/khung chờ; mọi hàm nghiệp vụ còn là
`NotImplementedError("<MÃ-NHIỆM-VỤ>")`. Tìm việc cần làm bằng `grep -rn "NotImplementedError\|TODO(" src`.
