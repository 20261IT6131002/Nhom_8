"""Chủ sở hữu: TV-02 — nhiệm vụ AUTH-01.

Repository chỉ chứa SQL: không băm mật khẩu, không quyết định khoá tài khoản (việc của `AuthService`).
Mọi truy vấn dùng tham số `%s`; so khớp username/email không phân biệt hoa/thường nhờ collation `utf8mb4_0900_ai_ci`.
"""

from __future__ import annotations

from datetime import datetime

from ..exceptions import DuplicateError, NotFoundError
from ..models import User
from .base import BaseRepository

# Liệt kê cột tường minh (không `SELECT *`). `password_hash` cần cho đăng nhập và đổi mật khẩu.
_COLUMNS = (
    "id, username, email, password_hash, display_name, failed_login_attempts, "
    "locked_until, last_login_at, created_at, updated_at"
)


class UserRepository(BaseRepository):
    def insert(self, username: str, email: str, password_hash: str, display_name: str | None) -> User:
        """Raise `DuplicateError` nếu trùng username/email (thông báo nói rõ trường nào trùng)."""
        try:
            new_id = self._db.execute(
                "INSERT INTO users (username, email, password_hash, display_name) VALUES (%s, %s, %s, %s)",
                (username, email, password_hash, display_name),
            )
        except DuplicateError as exc:
            # Ràng buộc UNIQUE của MySQL là nguồn sự thật (an toàn khi hai người đăng ký cùng lúc);
            # truy vấn dưới đây chỉ để biết trường nào trùng cho thông báo.
            raise self._duplicate_error(username, email, exclude_id=None) from exc
        user = self.get_by_id(int(new_id))
        if user is None:  # pragma: no cover - vừa INSERT xong mà không đọc lại được
            raise NotFoundError("Không đọc lại được tài khoản vừa tạo.")
        return user

    def get_by_id(self, user_id: int) -> User | None:
        row = self._db.fetch_one(f"SELECT {_COLUMNS} FROM users WHERE id = %s", (user_id,))
        return User.from_row(row) if row else None

    def get_by_username_or_email(self, identifier: str) -> User | None:
        row = self._db.fetch_one(
            f"SELECT {_COLUMNS} FROM users WHERE username = %s OR email = %s LIMIT 1",
            (identifier, identifier),
        )
        return User.from_row(row) if row else None

    def update_profile(self, user_id: int, display_name: str | None, email: str) -> User:
        """Raise `DuplicateError` nếu email đã thuộc người khác, `NotFoundError` nếu không có user."""
        try:
            self._db.execute(
                "UPDATE users SET display_name = %s, email = %s WHERE id = %s",
                (display_name, email, user_id),
            )
        except DuplicateError as exc:
            raise self._duplicate_error(None, email, exclude_id=user_id) from exc
        # rowcount = 0 khi giá trị không đổi, nên kiểm tra tồn tại bằng cách đọc lại.
        user = self.get_by_id(user_id)
        if user is None:
            raise NotFoundError("Không tìm thấy tài khoản.")
        return user

    def update_password_hash(self, user_id: int, password_hash: str) -> None:
        self._db.execute("UPDATE users SET password_hash = %s WHERE id = %s", (password_hash, user_id))

    def record_failed_login(self, user_id: int, locked_until: datetime | None) -> int:
        """Tăng `failed_login_attempts` NGUYÊN TỬ (`n = n + 1`), đặt `locked_until`; trả về số lần sai hiện tại."""
        with self._db.transaction() as cur:
            cur.execute(
                "UPDATE users SET failed_login_attempts = failed_login_attempts + 1, locked_until = %s WHERE id = %s",
                (locked_until, user_id),
            )
            cur.execute("SELECT failed_login_attempts FROM users WHERE id = %s", (user_id,))
            row = cur.fetchone()
        if row is None:
            raise NotFoundError("Không tìm thấy tài khoản.")
        return int(row["failed_login_attempts"])

    def record_successful_login(self, user_id: int) -> None:
        """Reset `failed_login_attempts`, `locked_until`; cập nhật `last_login_at`."""
        self._db.execute(
            "UPDATE users SET failed_login_attempts = 0, locked_until = NULL, last_login_at = NOW() WHERE id = %s",
            (user_id,),
        )

    def clear_login_failures(self, user_id: int) -> None:
        """Reset bộ đếm sai/khoá mà KHÔNG đụng `last_login_at` (hết thời gian khoá, đổi mật khẩu đúng...)."""
        self._db.execute(
            "UPDATE users SET failed_login_attempts = 0, locked_until = NULL WHERE id = %s",
            (user_id,),
        )

    def _duplicate_error(self, username: str | None, email: str, exclude_id: int | None) -> DuplicateError:
        """Xác định trường nào trùng để thông báo cụ thể."""
        clauses, params = [], []
        if username is not None:
            clauses.append("username = %s")
            params.append(username)
        clauses.append("email = %s")
        params.append(email)
        sql = f"SELECT username, email, id FROM users WHERE ({' OR '.join(clauses)})"
        if exclude_id is not None:
            sql += " AND id <> %s"
            params.append(exclude_id)
        for row in self._db.fetch_all(sql, params):
            if username is not None and str(row["username"]).lower() == username.lower():
                return DuplicateError("Tên đăng nhập đã được sử dụng.")
            if str(row["email"]).lower() == email.lower():
                return DuplicateError("Email đã được sử dụng.")
        return DuplicateError("Tên đăng nhập hoặc email đã được sử dụng.")
