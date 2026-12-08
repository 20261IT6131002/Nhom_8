-- Chạy một lần bằng tài khoản có quyền CREATE (vd. root):
--   mysql -u root -p < sql/00_create_database.sql
-- Collation utf8mb4_0900_ai_ci: không phân biệt hoa/thường VÀ dấu → tìm "ghi chu" khớp "Ghi chú".

CREATE DATABASE IF NOT EXISTS notes_app_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;

-- Gợi ý tạo user riêng cho ứng dụng (đổi mật khẩu!):
-- CREATE USER IF NOT EXISTS 'notes_user'@'localhost' IDENTIFIED BY 'change-me';
-- GRANT ALL PRIVILEGES ON notes_app_db.* TO 'notes_user'@'localhost';
