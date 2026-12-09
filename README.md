# Task Workspace (Tkinter + MySQL)

Bài tập lớn môn **Lập trình Python nâng cao** — Nhóm 8.

Ứng dụng desktop quản lý công việc kiểu Notion với kiến trúc **"Task-as-a-Page"**: mỗi Database có schema thuộc tính động
(Status, Select, Date, Person, Number, Checkbox, ID, Relation, Rollup…); mỗi Task là một Page có phần thân gồm các Block;
dữ liệu hiển thị qua **5 góc nhìn** (Table, Board, Timeline, Calendar, List) và **Linked View** trên Dashboard, có bộ máy
lọc/sắp xếp/nhóm, quan hệ & Rollup, Sub-items/Dependencies, Template + lịch lặp và Automation.
Dữ liệu lưu trong **MySQL 8**, giao diện **Tkinter/ttk**.

## Kiến trúc nhanh

```
UI (Tkinter)  →  Service / Engine (nghiệp vụ)  →  Repository (SQL)  →  MySQL
        ↖──── EventBus (UI) ────↗      ↖──── HookBus (nghiệp vụ) ────↗
```

Chi tiết: [docs/architecture.md](docs/architecture.md) · Hợp đồng dữ liệu JSON: [docs/data-contract.md](docs/data-contract.md) ·
CSDL: [database/README.md](database/README.md) · Phân công: [docs/team-assignment.md](docs/team-assignment.md) ·
Quy trình làm việc: [CONTRIBUTING.md](CONTRIBUTING.md)

## Cài đặt

Yêu cầu: **Python 3.10+** (có Tkinter — bản cài từ python.org đã kèm sẵn) và **MySQL 8.0.17+**.

```bash
# 1. Môi trường ảo + thư viện
python -m venv .venv
.venv\Scripts\activate            # Windows   (Linux/macOS: source .venv/bin/activate)
pip install -r requirements-dev.txt

# 2. Cấu hình
copy .env.example .env            # rồi sửa TW_DB_USER / TW_DB_PASSWORD

# 3. Tạo CSDL + dữ liệu mẫu (bằng tài khoản root; script 01 tự tạo database task_workspace_db)
mysql -u root -p < database/01_schema_mysql.sql
mysql -u root -p < database/02_seed_data_mysql.sql

# 4. Chạy (hiện hiển thị bằng Mock Props, chưa cần MySQL)
python main.py                    # hoặc: python -m task_workspace  (sau pip install -e .)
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
├── src/task_workspace/
│   ├── config.py, exceptions.py, logging_setup.py, bootstrap.py
│   ├── db/            # connection pool, transaction                          (TV-01)
│   ├── models/        # dataclass + Filter AST, ViewQuery… (hợp đồng dữ liệu)
│   ├── repositories/  # SQL thuần theo từng bảng                              (TV-04, TV-05)
│   ├── services/      # CRUD, Filter/Query Engine, Rollup, Graph, Worker…     (TV-04, TV-05)
│   ├── ui/            # app, views/ (TV-02), components/ (TV-03), mock_props  (TV-02, TV-03)
│   └── utils/         # event_bus, ids
├── database/          # schema MySQL, dữ liệu mẫu ~500 bản ghi, truy vấn kiểm định  (TV-01)
├── tests/             # unit/ và integration/
├── docs/              # kiến trúc, hợp đồng dữ liệu, phân công, nội dung issues
├── scripts/           # create_issues.py (đồng bộ issues lên GitHub)
└── .github/           # CI, template issue/PR
```

## Trạng thái

Khung xương đã dựng sẵn: ứng dụng mở được cửa sổ hiển thị **Mock Props**; mọi hàm nghiệp vụ còn là
`NotImplementedError("<MÃ-NHIỆM-VỤ>")` và các màn hình còn là khung `TODO(<MÃ>)`.
Tìm việc cần làm bằng `grep -rn "NotImplementedError\|TODO(" src`.
Mã nhiệm vụ: `DB-` (TV-01), `VIEW-` (TV-02), `CMP-` (TV-03), `API-` (TV-04), `ENG-` (TV-05).
