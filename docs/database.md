# Cơ sở dữ liệu MySQL

Schema khởi tạo: [`sql/migrations/001_init.sql`](../sql/migrations/001_init.sql) (bản nháp v0; TV-01 hoàn thiện ở nhiệm vụ **DB-01**).

```mermaid
erDiagram
  users ||--o{ notebooks : "sở hữu"
  users ||--o{ notes : "sở hữu"
  users ||--o{ tags : "sở hữu"
  users ||--o{ user_settings : "có"
  notebooks |o--o{ notes : "chứa (NULL = Inbox)"
  notes ||--o{ note_tags : ""
  tags ||--o{ note_tags : ""
  notes ||--o{ note_versions : "lịch sử"

  users { bigint id PK; varchar username UK; varchar email UK; varchar password_hash; smallint failed_login_attempts; datetime locked_until }
  notebooks { bigint id PK; bigint user_id FK; varchar name; char color }
  notes { bigint id PK; bigint user_id FK; bigint notebook_id FK; varchar title; mediumtext content; tinyint is_pinned; tinyint is_archived; datetime deleted_at }
  tags { bigint id PK; bigint user_id FK; varchar name; char color }
  note_tags { bigint note_id PK; bigint tag_id PK }
  note_versions { bigint id PK; bigint note_id FK; int version_no; varchar title; mediumtext content }
  user_settings { bigint user_id PK; varchar setting_key PK; json setting_value }
```

## Quyết định thiết kế

- **utf8mb4 + `utf8mb4_0900_ai_ci`**: lưu đủ tiếng Việt/emoji; so sánh và tìm kiếm không phân biệt hoa-thường và dấu.
- **Soft delete**: `notes.deleted_at IS NOT NULL` = ở Thùng rác; tự xoá vĩnh viễn sau 30 ngày (NOTE-02).
- **Inbox**: `notes.notebook_id IS NULL`; xoá sổ tay → `ON DELETE SET NULL` (ghi chú không mất).
- **Cách ly dữ liệu**: mọi bảng dữ liệu có `user_id` (trực tiếp hoặc qua khoá ngoại); mọi truy vấn phải lọc `user_id`.
  Ràng buộc "thẻ phải cùng chủ với ghi chú" được kiểm ở tầng service/repository (MySQL không có FK chéo điều kiện).
- **Tìm kiếm**: `FULLTEXT(title, content)` (InnoDB). Từ khoá ngắn hơn `innodb_ft_min_token_size` (mặc định 3) không
  được chỉ mục → ORG-04 phải có nhánh `LIKE` dự phòng.
- **ORG-04**: từ khoá có token dài tối thiểu 3 ký tự được escape toán tử Boolean rồi truy vấn bằng
  `MATCH(title, content) AGAINST (%s IN BOOLEAN MODE)` với hậu tố `*` để tìm tiền tố. Nếu FULLTEXT không trả kết quả
  (thường do stop word) hoặc chỉ có token quá ngắn, repository thử lại bằng `LIKE` tham số hoá; `%`, `_`, `!` và
  `\\` được escape để tìm ký tự nguyên văn. Thứ tự luôn ghim trước, sau đó độ liên quan khi có từ khoá rồi mới đến
  trường sort đã chọn và `id` làm khoá ổn định.
- **Mật khẩu**: chỉ lưu chuỗi băm PBKDF2 (có salt + số vòng lặp) trong `password_hash`.
- **Migration**: file đánh số `NNN_*.sql`, chỉ thêm mới; bảng `schema_migrations` do migration runner (DB-04) tạo.

## Quy ước truy vấn

```python
# Luôn tham số hoá và lọc user_id
db.fetch_all("SELECT * FROM notes WHERE user_id = %s AND deleted_at IS NULL", (user_id,))
```
