# Cơ sở dữ liệu

Thiết kế CSDL (15 bảng, ERD, quyết định thiết kế, chỉ mục) do TV-01 bàn giao và được mô tả đầy đủ tại
[`database/README.md`](../database/README.md).

| Tệp | Nội dung |
|---|---|
| [`database/01_schema_mysql.sql`](../database/01_schema_mysql.sql) | Tạo CSDL `task_workspace_db`, bảng, khoá ngoại, `CHECK`, generated column, multi-valued index, FULLTEXT, trigger |
| [`database/02_seed_data_mysql.sql`](../database/02_seed_data_mysql.sql) | ~500 bản ghi mẫu nhất quán trên cả 15 bảng |
| [`database/03_verify_queries_mysql.sql`](../database/03_verify_queries_mysql.sql) | Truy vấn kiểm định và mẫu truy vấn tối ưu cho TV-04/TV-05 |

Quy ước khi viết code:

- Khoá chính là UUID `CHAR(36)` sinh ở Python bằng `utils.ids.new_id()`; riêng `automation_execution_logs.id` là `BIGINT AUTO_INCREMENT`.
- Xoá mềm: `databases.is_deleted`, `pages.is_deleted` — mọi truy vấn danh sách phải lọc `is_deleted = 0`.
- `pages.task_code` do trigger `trg_pages_before_insert` sinh (`TASK-N`); đừng tự sinh ở Python.
- Mọi SQL tham số hoá bằng `%s`. Định dạng cột JSON: xem [data-contract.md](data-contract.md).
- Đổi schema: báo TV-01, cập nhật `database/` và `docs/data-contract.md` trong cùng PR.
