"""Quản lý Schema thuộc tính động — chủ sở hữu: TV-04 (API-02, UC-01.1)."""

from __future__ import annotations

from ..models import PropertyDefinition, PropertyType
from ..repositories import PropertyRepository
from .session import SessionManager


class SchemaService:
    def __init__(self, properties: PropertyRepository, session: SessionManager) -> None:
        self._properties, self._session = properties, session

    def list_properties(self, database_id: str) -> list[PropertyDefinition]:
        raise NotImplementedError("API-02")

    def add_property(
        self, database_id: str, name: str, type_: PropertyType, config: dict | None = None
    ) -> PropertyDefinition:
        """Thêm cột; mọi bản ghi hiện có hiển thị giá trị mặc định của kiểu đó (UC-01.1 bước 4)."""
        raise NotImplementedError("API-02")

    def update_property(
        self, property_id: str, name: str | None = None, config: dict | None = None
    ) -> PropertyDefinition:
        raise NotImplementedError("API-02")

    def change_type(self, property_id: str, new_type: PropertyType) -> PropertyDefinition:
        """Đổi kiểu cột và ánh xạ giá trị hiện có (vd. Select → Status khớp theo nhãn văn bản; UC-01.1 A1).
        Cột Title gốc không được đổi kiểu (`SchemaError`)."""
        raise NotImplementedError("API-02")

    def delete_property(self, property_id: str) -> None:
        """Xoá cột và toàn bộ giá trị. Cột Title gốc (`is_system`) → `SchemaError` (US-01.1 AC1)."""
        raise NotImplementedError("API-02")

    def next_task_code(self, database_id: str) -> str:
        """Mã định danh tự tăng kèm tiền tố, vd. `TASK-7`."""
        raise NotImplementedError("API-02")
