# Notes App (Python Tkinter + MySQL)

Ứng dụng ghi chú cá nhân và quản lý lịch trình trên desktop viết bằng Python (Tkinter) và MySQL 8.

## Tính năng chính

- Tạo, sửa, xóa ghi chú với tiêu đề, nội dung nhiều dòng, checklist, đính kèm hình ảnh và ngày tạo.
- Phân loại ghi chú theo sổ, chủ đề, mức độ ưu tiên và trạng thái.
- Tìm kiếm nhanh theo từ khóa hoặc ngày tháng, hỗ trợ lọc nhiều điều kiện và sắp xếp.
- Đặt lời nhắc nhở theo ngày giờ với thông báo bật lên khi đến hạn.
- Xem dữ liệu theo nhiều góc nhìn: Bảng, Kanban, Lịch tháng, Timeline và Danh sách.
- Hỗ trợ giao diện Sáng / Tối và chế độ ngoại tuyến với dữ liệu mẫu khi chưa kết nối MySQL.

## Yêu cầu môi trường

- Python 3.10 trở lên (kèm Tkinter)
- MySQL Server 8.0.17 trở lên *(tùy chọn nếu chỉ chạy thử chế độ ngoại tuyến)*

## Cài đặt và chạy

### 1. Cài thư viện

```powershell
git clone https://github.com/20261IT6131002/Nhom_8.git
cd Nhom_8

python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Trên Linux / macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Cấu hình MySQL (tùy chọn)

Sao chép `.env.example` thành `.env` và điền thông tin kết nối MySQL:

```powershell
Copy-Item .env.example .env
```

```env
TW_DB_HOST=127.0.0.1
TW_DB_PORT=3306
TW_DB_USER=root
TW_DB_PASSWORD=your_password
TW_DB_NAME=task_workspace_db
```

Khởi tạo cơ sở dữ liệu **một lần duy nhất** trên CSDL mới (hoặc chạy lần lượt bằng MySQL Workbench):

```powershell
Get-Content -Raw database\01_schema_mysql.sql    | mysql -u root -p
Get-Content -Raw database\02_seed_data_mysql.sql | mysql -u root -p
```

> Lưu ý: `01_schema_mysql.sql` sẽ xóa và tạo lại các bảng, không chạy lại khi đã có dữ liệu thật.

### 3. Chạy ứng dụng

```powershell
.\.venv\Scripts\python.exe main.py
```

Nếu chưa cấu hình `.env` hoặc MySQL chưa bật, ứng dụng sẽ tự chạy bằng dữ liệu mẫu cục bộ.

## Phím tắt

- `Ctrl + N`: Tạo ghi chú mới
- `Ctrl + F`: Tìm kiếm nhanh theo từ khóa hoặc ngày (`YYYY-MM-DD`)
- `F5`: Làm mới dữ liệu
- `Esc`: Đóng khung chi tiết hoặc hộp thoại

## Kiểm thử

Cài thêm thư viện phát triển nếu cần chạy kiểm thử:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest -m "not integration"
```

Chạy kiểm thử tích hợp trên MySQL 8 (dùng CSDL test riêng):

```powershell
$env:TW_TEST_DB_HOST="127.0.0.1"
$env:TW_TEST_DB_USER="root"
$env:TW_TEST_DB_PASSWORD="your_password"
$env:TW_TEST_DB_NAME="task_workspace_test_db"
.\.venv\Scripts\python.exe -m pytest -m integration
```

## Cấu trúc thư mục

```text
.
├── main.py
├── requirements.txt
├── .env.example
├── database/           # Script SQL tạo bảng, dữ liệu mẫu và truy vấn kiểm tra
├── src/task_workspace/ # Mã nguồn ứng dụng (db, models, repositories, services, ui)
└── tests/              # Kiểm thử đơn vị và kiểm thử tích hợp MySQL
```
