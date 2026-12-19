"""Cấu hình Database Views và Linked View"""

from __future__ import annotations

from typing import Any

from ..exceptions import FilterError, NotFoundError, ValidationError
from ..models import DatabaseView, FilterGroup, LayoutType, PropertyDefinition, PropertyType
from ..repositories import DatabaseRepository, PropertyRepository, ViewRepository
from ..utils.ids import new_id
from .session import SessionManager


class ViewService:
    def __init__(
        self,
        views: ViewRepository,
        databases: DatabaseRepository,
        properties: PropertyRepository,
        session: SessionManager,
    ) -> None:
        self._views, self._databases, self._properties, self._session = views, databases, properties, session

    def list_views(self, database_id: str) -> list[DatabaseView]:
        return self._views.list_by_database(database_id)

    def create_view(self, database_id: str, name: str, layout: LayoutType) -> DatabaseView:
        """Timeline/Calendar khi Database chưa có cột Date → tự tạo cột Date làm trục."""
        clean_name = name.strip()
        if not clean_name:
            raise ValidationError("Tên góc nhìn không được để trống.", field="name")
        if isinstance(layout, str):
            layout = LayoutType(layout)

        db_def = self._databases.get(database_id)
        if db_def is None:
            raise NotFoundError(f"Không tìm thấy Database: {database_id}")

        creator_id = self._session.require_user().id
        defs = self._properties.list_definitions(database_id)
        view_config: dict[str, Any] = {"open_mode": "side_peek"}

        if layout in (LayoutType.TIMELINE, LayoutType.CALENDAR):
            date_prop = next((d for d in defs if d.type == PropertyType.DATE.value), None)
            if date_prop is None:
                date_prop = self._properties.insert_definition(
                    PropertyDefinition(
                        id=new_id(),
                        database_id=database_id,
                        name="Ngày",
                        slug=f"date_{new_id()[:6]}",
                        type=PropertyType.DATE.value,
                        position=max((d.position for d in defs), default=0) + 1,
                        config={"include_time": False, "allow_end_date": True},
                    )
                )
            view_config["date_property_id"] = date_prop.id
            if layout is LayoutType.TIMELINE:
                view_config["timeline_scale"] = "week"
            else:
                view_config["calendar_mode"] = "month"
        elif layout is LayoutType.BOARD:
            group_prop = next(
                (d for d in defs if d.type in (PropertyType.STATUS.value, PropertyType.SELECT.value)),
                None,
            )
            if group_prop is not None:
                view_config["board_group_by_property_id"] = group_prop.id

        existing = self._views.list_by_database(database_id)
        view = DatabaseView(
            id=new_id(),
            database_id=database_id,
            name=clean_name,
            layout_type=layout.value,
            position=max((v.position for v in existing), default=0) + 1,
            is_default=(len(existing) == 0),
            view_config=view_config,
            created_by=creator_id,
        )
        return self._views.insert(view)

    def update_view_config(self, view_id: str, **changes: Any) -> DatabaseView:
        """Cập nhật layout, properties visibility, filter/sort/group/aggregate. Với Linked View chỉ sửa chính nó."""
        existing = self._views.get(view_id)
        if existing is None:
            raise NotFoundError(f"Không tìm thấy View: {view_id}")

        if "layout_type" in changes and isinstance(changes["layout_type"], LayoutType):
            changes["layout_type"] = changes["layout_type"].value
        if "layout_type" in changes:
            try:
                LayoutType(changes["layout_type"])
            except ValueError as exc:
                raise ValidationError(f"Layout không hợp lệ: {changes['layout_type']!r}", field="layout_type") from exc

        if "filter_config" in changes and changes["filter_config"] is not None:
            try:
                FilterGroup.from_json(changes["filter_config"])
            except ValueError as exc:
                raise FilterError(str(exc), field="filter_config") from exc

        if "name" in changes:
            clean_name = str(changes["name"]).strip()
            if not clean_name:
                raise ValidationError("Tên góc nhìn không được để trống.", field="name")
            changes["name"] = clean_name

        return self._views.update(view_id, **changes)

    def reorder_views(self, database_id: str, ordered_view_ids: list[str]) -> None:
        existing_ids = {v.id for v in self._views.list_by_database(database_id)}
        if not ordered_view_ids or not set(ordered_view_ids) <= existing_ids:
            raise ValidationError("Danh sách sắp xếp View không hợp lệ.")
        self._views.reorder(ordered_view_ids)

    def delete_view(self, view_id: str) -> None:
        existing = self._views.get(view_id)
        if existing is None:
            raise NotFoundError(f"Không tìm thấy View: {view_id}")
        self._views.delete(view_id)

    def create_linked_view(
        self, host_page_id: str, source_database_id: str, name: str, layout: LayoutType
    ) -> DatabaseView:
        """Linked View không nhân bản dữ liệu: `database_id` trỏ thẳng Database gốc ( AC)."""
        clean_name = name.strip()
        if not clean_name:
            raise ValidationError("Tên Linked View không được để trống.", field="name")
        if isinstance(layout, str):
            layout = LayoutType(layout)

        db_def = self._databases.get(source_database_id)
        if db_def is None:
            raise NotFoundError(f"Không tìm thấy Database nguồn: {source_database_id}")

        creator_id = self._session.require_user().id
        existing = self._views.list_by_host_page(host_page_id)
        view = DatabaseView(
            id=new_id(),
            database_id=source_database_id,
            host_page_id=host_page_id,
            is_linked_view=True,
            name=clean_name,
            layout_type=layout.value,
            position=max((v.position for v in existing), default=0) + 1,
            is_default=False,
            view_config={"show_source_arrow": True, "open_mode": "side_peek"},
            created_by=creator_id,
        )
        return self._views.insert(view)

    def resolve_linked_source(self, view_id: str) -> tuple[DatabaseView, bool]:
        """Trả `(view, source_available)`; `False` khi Database gốc đã vào thùng rác."""
        view = self._views.get(view_id)
        if view is None:
            raise NotFoundError(f"Không tìm thấy View: {view_id}")
        source_db = self._databases.get(view.database_id, include_deleted=True)
        available = source_db is not None and not source_db.is_deleted
        return view, available
