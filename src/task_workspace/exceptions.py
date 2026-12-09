"""Hệ thống ngoại lệ dùng chung.

Quy ước: tầng repository/service chỉ ném các lớp dưới đây (không để lọt `mysql.connector.Error`
ra ngoài); tầng UI bắt `TaskWorkspaceError` và hiển thị `str(exc)` cho người dùng.
"""

from __future__ import annotations


class TaskWorkspaceError(Exception):
    """Gốc của mọi lỗi nghiệp vụ. `str(exc)` là thông báo thân thiện (tiếng Việt)."""


class ConfigError(TaskWorkspaceError):
    """Thiếu/sai cấu hình (.env)."""


class DatabaseError(TaskWorkspaceError):
    """Lỗi kết nối hoặc truy vấn MySQL (đã được bọc từ mysql.connector.Error)."""


class ValidationError(TaskWorkspaceError):
    """Dữ liệu đầu vào không hợp lệ. `field` giúp UI tô đỏ đúng ô nhập."""

    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.field = field


class DuplicateError(TaskWorkspaceError):
    """Vi phạm ràng buộc duy nhất (slug thuộc tính, task_code, cặp relation/dependency...)."""


class NotFoundError(TaskWorkspaceError):
    """Không tìm thấy bản ghi (hoặc đã bị xoá mềm)."""


class SchemaError(ValidationError):
    """Thao tác schema không hợp lệ, vd. xoá/đổi kiểu cột Title gốc (US-01.1 AC1)."""


class FilterError(ValidationError):
    """Cây điều kiện Filter AST sai cấu trúc hoặc toán tử không hỗ trợ kiểu thuộc tính (UC-03.1)."""


class CircularReferenceError(TaskWorkspaceError):
    """Liên kết tạo vòng lặp trong cây Sub-items hoặc đồ thị Dependencies (UC-04.2 E1)."""


class AutomationLoopError(TaskWorkspaceError):
    """Chuỗi Automation vượt `max_recursion_depth` và bị ngắt mạch (UC-05.2 E1)."""
