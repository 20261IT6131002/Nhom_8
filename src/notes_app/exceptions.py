"""Hệ thống ngoại lệ dùng chung.

Quy ước: tầng repository/service chỉ ném các lớp dưới đây (không để lọt `mysql.connector.Error`
ra ngoài); tầng UI bắt `NotesAppError` và hiển thị `str(exc)` cho người dùng.
"""

from __future__ import annotations


class NotesAppError(Exception):
    """Gốc của mọi lỗi nghiệp vụ trong ứng dụng. `str(exc)` là thông báo thân thiện (tiếng Việt)."""


class ConfigError(NotesAppError):
    """Thiếu/sai cấu hình (.env)."""


class DatabaseError(NotesAppError):
    """Lỗi kết nối hoặc truy vấn MySQL (đã được bọc từ mysql.connector.Error)."""


class ValidationError(NotesAppError):
    """Dữ liệu đầu vào không hợp lệ. `field` giúp UI tô đỏ đúng ô nhập."""

    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.field = field


class AuthenticationError(NotesAppError):
    """Sai tên đăng nhập/mật khẩu."""


class AccountLockedError(AuthenticationError):
    """Tài khoản bị khoá tạm thời do đăng nhập sai nhiều lần."""

    def __init__(self, message: str, locked_until=None) -> None:
        super().__init__(message)
        self.locked_until = locked_until


class DuplicateError(NotesAppError):
    """Vi phạm ràng buộc duy nhất (username/email/tên sổ tay/tên thẻ...)."""


class NotFoundError(NotesAppError):
    """Không tìm thấy bản ghi (hoặc không thuộc về người dùng hiện tại)."""
