from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from ..db import Database
from ..exceptions import DatabaseError, DuplicateError, TaskWorkspaceError

T = TypeVar("T")


class BaseRepository:
    """Lớp cha của mọi repository: chỉ chứa SQL tham số hoá, không chứa quy tắc nghiệp vụ.

    Quy ước: khoá chính là UUID sinh bằng `utils.ids.new_id()`; bản ghi có `is_deleted` chỉ bị xoá mềm.
    """

    def __init__(self, db: Database) -> None:
        self._db = db

    @staticmethod
    def _translate_error(error: Exception) -> TaskWorkspaceError:
        """Map driver exceptions to the public application error hierarchy."""
        if isinstance(error, TaskWorkspaceError):
            return error
        if getattr(error, "errno", None) == 1062:
            return DuplicateError("Bản ghi đã tồn tại.")
        return DatabaseError("Không thể hoàn tất thao tác với cơ sở dữ liệu.")

    def _run(self, operation: Callable[[], T]) -> T:
        """Run a database operation without leaking connector-specific errors."""
        try:
            return operation()
        except TaskWorkspaceError:
            raise
        except Exception as error:
            raise self._translate_error(error) from error
