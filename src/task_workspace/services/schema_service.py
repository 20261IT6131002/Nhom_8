"""Quản lý Schema thuộc tính động — chủ sở hữu: TV-04 (API-02, UC-01.1)."""

from __future__ import annotations

from typing import Any

from ..exceptions import NotFoundError, SchemaError, ValidationError
from ..models import PropertyDefinition, PropertyType
from ..repositories import PropertyRepository
from ..utils.ids import new_id
from ..utils.property_values import property_slug
from .session import SessionManager


_STATUS_GROUPS = ("todo", "in_progress", "complete")


def _default_status_config() -> dict[str, Any]:
    return {
        "groups": {
            "todo": [{"id": "st_todo", "label": "Chưa làm", "color": "default"}],
            "in_progress": [{"id": "st_doing", "label": "Đang làm", "color": "blue"}],
            "complete": [{"id": "st_done", "label": "Hoàn thành", "color": "green"}],
        }
    }


def _validate_config(kind: str, config: dict[str, Any]) -> dict[str, Any]:
    """Validate config fields that are required to interpret a dynamic property."""
    if not isinstance(config, dict):
        raise SchemaError("Cấu hình thuộc tính phải là JSON object.")
    result = dict(config)
    if kind == "status":
        groups = result.get("groups")
        if not isinstance(groups, dict) or any(group not in groups for group in _STATUS_GROUPS):
            raise SchemaError("Status phải có đủ ba nhóm todo, in_progress và complete.")
        seen: set[str] = set()
        for group in _STATUS_GROUPS:
            options = groups[group]
            if not isinstance(options, list):
                raise SchemaError(f"Nhóm Status {group} phải là danh sách option.")
            for option in options:
                if not isinstance(option, dict) or not option.get("id") or not str(option.get("label", "")).strip():
                    raise SchemaError("Mỗi option Status cần id và label.")
                option_id = str(option["id"])
                if option_id in seen:
                    raise SchemaError(f"Option Status bị trùng id: {option_id}.")
                seen.add(option_id)
    elif kind in {"select", "multi_select"}:
        options = result.get("options", [])
        if not isinstance(options, list):
            raise SchemaError("Select options phải là danh sách.")
        seen = set()
        for option in options:
            if not isinstance(option, dict) or not option.get("id") or not str(option.get("label", "")).strip():
                raise SchemaError("Mỗi Select option cần id và label.")
            option_id = str(option["id"])
            if option_id in seen:
                raise SchemaError(f"Select option bị trùng id: {option_id}.")
            seen.add(option_id)
    elif kind == "date":
        for field in ("include_time", "allow_end_date"):
            if field in result and not isinstance(result[field], bool):
                raise SchemaError(f"Date.{field} phải là boolean.")
    elif kind == "relation":
        if not result.get("target_database_id"):
            raise SchemaError("Relation cần target_database_id.")
        if result.get("cardinality", "many_to_many") not in {"one_to_many", "many_to_many"}:
            raise SchemaError("Relation cardinality không hợp lệ.")
        result["two_way"] = bool(result.get("two_way", False))
    elif kind == "rollup":
        if not result.get("relation_property_id") or not result.get("target_property_id"):
            raise SchemaError("Rollup cần relation_property_id và target_property_id.")
        if result.get("function") not in {"count", "percent_checked", "percent_per_group", "sum", "earliest", "latest"}:
            raise SchemaError("Rollup function không hợp lệ.")
    return result


class SchemaService:
    def __init__(self, properties: PropertyRepository, session: SessionManager) -> None:
        self._properties, self._session = properties, session

    def list_properties(self, database_id: str) -> list[PropertyDefinition]:
        if not database_id:
            raise ValidationError("Database ID không được để trống.", "database_id")
        return self._properties.list_definitions(database_id)

    def add_property(
        self, database_id: str, name: str, type_: PropertyType, config: dict | None = None
    ) -> PropertyDefinition:
        """Thêm cột; mọi bản ghi hiện có hiển thị giá trị mặc định của kiểu đó (UC-01.1 bước 4)."""
        if not isinstance(name, str):
            raise ValidationError("Tên thuộc tính không hợp lệ.", "name")
        name = " ".join(name.split())
        if not name or len(name) > 150:
            raise ValidationError("Tên thuộc tính phải có từ 1 đến 150 ký tự.", "name")
        try:
            kind = type_.value if isinstance(type_, PropertyType) else PropertyType(str(type_).lower()).value
        except ValueError as error:
            raise SchemaError("Kiểu thuộc tính không hợp lệ.") from error
        if kind == PropertyType.TITLE.value:
            raise SchemaError("Title gốc được tạo cùng Database và không thể thêm lần thứ hai.")
        selected_config = config if config is not None else self._default_config(kind)
        selected_config = _validate_config(kind, selected_config)
        existing = self._properties.list_definitions(database_id)
        position = max((prop.position for prop in existing), default=-1) + 1
        definition = PropertyDefinition(
            id=new_id(), database_id=database_id, name=name, slug=property_slug(name), type=kind,
            position=position, config=selected_config,
        )
        return self._properties.insert_definition(definition)

    def update_property(
        self, property_id: str, name: str | None = None, config: dict | None = None
    ) -> PropertyDefinition:
        current = self._properties.get_definition(property_id)
        if current is None:
            raise NotFoundError("Không tìm thấy thuộc tính.")
        updates: dict[str, Any] = {}
        if name is not None:
            name = " ".join(name.split()) if isinstance(name, str) else ""
            if not name or len(name) > 150:
                raise ValidationError("Tên thuộc tính phải có từ 1 đến 150 ký tự.", "name")
            updates.update(name=name, slug=property_slug(name))
        if config is not None:
            updates["config"] = _validate_config(current.type, config)
        if not updates:
            return current
        return self._properties.update_definition(property_id, **updates)

    def change_type(self, property_id: str, new_type: PropertyType) -> PropertyDefinition:
        """Đổi kiểu cột và ánh xạ giá trị hiện có (vd. Select → Status khớp theo nhãn văn bản; UC-01.1 A1).
        Cột Title gốc không được đổi kiểu (`SchemaError`)."""
        current = self._properties.get_definition(property_id)
        if current is None:
            raise NotFoundError("Không tìm thấy thuộc tính.")
        try:
            kind = new_type.value if isinstance(new_type, PropertyType) else PropertyType(str(new_type).lower()).value
        except ValueError as error:
            raise SchemaError("Kiểu thuộc tính không hợp lệ.") from error
        if current.is_system or current.type == PropertyType.TITLE.value:
            raise SchemaError("Không thể đổi kiểu thuộc tính Title gốc.")
        if current.type == kind:
            return current
        config = self._converted_config(current, kind)
        config = _validate_config(kind, config)
        return self._properties.change_type(property_id, kind, config)

    def delete_property(self, property_id: str) -> None:
        """Xoá cột và toàn bộ giá trị. Cột Title gốc (`is_system`) → `SchemaError` (US-01.1 AC1)."""
        definition = self._properties.get_definition(property_id)
        if definition is None:
            raise NotFoundError("Không tìm thấy thuộc tính.")
        if definition.is_system or definition.type == PropertyType.TITLE.value:
            raise SchemaError("Không thể xoá thuộc tính Title gốc.")
        self._properties.delete_definition(property_id)

    def next_task_code(self, database_id: str) -> str:
        """Mã định danh tự tăng kèm tiền tố, vd. `TASK-7`."""
        return self._properties.next_id_code(database_id)[0]

    @staticmethod
    def _default_config(kind: str) -> dict[str, Any]:
        if kind == "status":
            return _default_status_config()
        if kind in {"select", "multi_select"}:
            return {"options": []}
        if kind == "date":
            return {"include_time": False, "allow_end_date": True}
        if kind == "id":
            return {"prefix": "TASK"}
        if kind == "relation":
            return {"target_database_id": "", "two_way": False, "cardinality": "many_to_many"}
        if kind == "rollup":
            return {}
        return {}

    @staticmethod
    def _converted_config(current: PropertyDefinition, new_type: str) -> dict[str, Any]:
        old_config = current.config or {}
        if new_type == "status":
            groups = {"todo": [], "in_progress": [], "complete": []}
            if current.type == "select":
                groups["todo"] = list(old_config.get("options", []))
            else:
                groups = _default_status_config()["groups"]
            return {"groups": groups}
        if new_type == "select" and current.type == "status":
            options = [option for group in _STATUS_GROUPS for option in old_config.get("groups", {}).get(group, [])]
            return {"options": options}
        return SchemaService._default_config(new_type)
