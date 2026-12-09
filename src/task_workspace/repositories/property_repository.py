"""Bảng `property_definitions` và `property_values` — chủ sở hữu: TV-04 (API-02)."""

from __future__ import annotations

from ..models import PropertyDefinition, PropertyValue
from .base import BaseRepository


class PropertyRepository(BaseRepository):
    # ---- schema cột ----
    def list_definitions(self, database_id: str) -> list[PropertyDefinition]:
        raise NotImplementedError("API-02")

    def get_definition(self, property_id: str) -> PropertyDefinition | None:
        raise NotImplementedError("API-02")

    def insert_definition(self, definition: PropertyDefinition) -> PropertyDefinition:
        raise NotImplementedError("API-02")

    def update_definition(self, property_id: str, **changes) -> PropertyDefinition:
        raise NotImplementedError("API-02")

    def delete_definition(self, property_id: str) -> None:
        raise NotImplementedError("API-02")

    def next_id_code(self, database_id: str) -> tuple[str, int]:
        """Tăng nguyên tử `databases.id_sequence`, trả `(task_code, task_seq)` — thuộc tính ID (US-01.1)."""
        raise NotImplementedError("API-02")

    # ---- giá trị ----
    def get_values(self, page_id: str) -> list[PropertyValue]:
        raise NotImplementedError("API-02")

    def upsert_value(self, page_id: str, property_id: str, value_json: dict) -> PropertyValue:
        """INSERT ... ON DUPLICATE KEY UPDATE trên (page_id, property_id); đồng bộ val_date_start/end từ JSON."""
        raise NotImplementedError("API-02")

    def list_values_by_property(self, property_id: str) -> list[PropertyValue]:
        """Dùng khi đổi kiểu cột để ánh xạ lại toàn bộ giá trị (UC-01.1 A1)."""
        raise NotImplementedError("API-02")
