"""Validation and application logic for Database Views and Linked Views (API-03)."""

from __future__ import annotations

from typing import Any

from ..exceptions import FilterError, NotFoundError, ValidationError
from ..models import (
    AggregateFn,
    DatabaseView,
    FilterGroup,
    LayoutType,
    PropertyDefinition,
    PropertyType,
)
from ..repositories import DatabaseRepository, PageRepository, PropertyRepository, ViewRepository
from ..utils.ids import new_id
from .session import SessionManager


class ViewService:
    def __init__(
        self,
        views: ViewRepository,
        databases: DatabaseRepository,
        properties: PropertyRepository,
        session: SessionManager,
        pages: PageRepository | None = None,
    ) -> None:
        self._views, self._databases, self._properties, self._session = views, databases, properties, session
        self._pages = pages

    def list_views(self, database_id: str) -> list[DatabaseView]:
        if self._databases.get(database_id) is None:
            raise NotFoundError("Không tìm thấy Database.")
        return self._views.list_by_database(database_id)

    def create_view(self, database_id: str, name: str, layout: LayoutType) -> DatabaseView:
        database = self._databases.get(database_id)
        if database is None:
            raise NotFoundError("Không tìm thấy Database.")
        name = self._name(name)
        layout_value = self._layout(layout)
        user = self._session.require_user()
        properties = self._properties.list_definitions(database_id)
        config: dict[str, Any] = {}
        date_property = next((prop for prop in properties if prop.type == PropertyType.DATE.value), None)
        if layout_value in {LayoutType.TIMELINE.value, LayoutType.CALENDAR.value}:
            if date_property is None:
                used_slugs = {prop.slug for prop in properties}
                slug = "date"
                suffix = 2
                while slug in used_slugs:
                    slug = f"date_{suffix}"
                    suffix += 1
                date_property = PropertyDefinition(
                    id=new_id(), database_id=database_id, name="Date", slug=slug, type="date",
                    position=len(properties), config={"include_time": False, "allow_end_date": True},
                )
                config["date_property_id"] = date_property.id
                view = DatabaseView(
                    id=new_id(), database_id=database_id, name=name, created_by=user.id,
                    layout_type=layout_value, view_config=config,
                )
                return self._views.insert_with_date_property(view, date_property)
            config["date_property_id"] = date_property.id
        view = DatabaseView(
            id=new_id(), database_id=database_id, name=name, created_by=user.id,
            layout_type=layout_value, view_config=config,
        )
        return self._views.insert(view)

    def update_view_config(self, view_id: str, **changes: Any) -> DatabaseView:
        current = self._views.get(view_id)
        if current is None:
            raise NotFoundError("Không tìm thấy View.")
        allowed = {
            "name",
            "layout_type",
            "view_config",
            "filter_config",
            "sort_config",
            "group_config",
            "aggregate_config",
        }
        unknown = set(changes) - allowed
        if unknown:
            raise ValidationError(f"Trường cấu hình không hỗ trợ: {', '.join(sorted(unknown))}.")
        if "name" in changes:
            changes["name"] = self._name(changes["name"])
        if "layout_type" in changes:
            changes["layout_type"] = self._layout(changes["layout_type"])
        props = {prop.id: prop for prop in self._properties.list_definitions(current.database_id)}
        if "filter_config" in changes:
            try:
                tree = FilterGroup.from_json(changes["filter_config"])
            except (TypeError, ValueError, KeyError) as error:
                raise FilterError("filter_config không phải FilterGroup hợp lệ.") from error
            self._validate_filter(tree, props)
            changes["filter_config"] = tree.to_json()
        if "sort_config" in changes:
            sorts = changes["sort_config"]
            if not isinstance(sorts, list):
                raise ValidationError("sort_config phải là danh sách.", "sort_config")
            for rule in sorts:
                if not isinstance(rule, dict) or rule.get("property_id") not in props:
                    raise ValidationError("Sort tham chiếu thuộc tính không tồn tại.", "sort_config")
                if rule.get("direction", "asc") not in {"asc", "desc"}:
                    raise ValidationError("Sort direction chỉ nhận asc hoặc desc.", "sort_config")
        if "group_config" in changes and changes["group_config"] is not None:
            group = changes["group_config"]
            if not isinstance(group, dict) or group.get("property_id") not in props:
                raise ValidationError("Group tham chiếu thuộc tính không tồn tại.", "group_config")
        if "aggregate_config" in changes and changes["aggregate_config"] is not None:
            aggregate = changes["aggregate_config"]
            if not isinstance(aggregate, dict) or any(pid not in props for pid in aggregate):
                raise ValidationError("Aggregate tham chiếu thuộc tính không tồn tại.", "aggregate_config")
            for function in aggregate.values():
                try:
                    AggregateFn(function)
                except ValueError as error:
                    raise ValidationError(
                        f"Aggregate function không hợp lệ: {function}.", "aggregate_config"
                    ) from error
        if "view_config" in changes:
            self._validate_view_config(changes["view_config"], props)
        for key in ("view_config", "filter_config", "sort_config", "group_config", "aggregate_config"):
            if key in changes and not isinstance(changes[key], (dict, list)) and changes[key] is not None:
                raise ValidationError(f"{key} phải là JSON object hoặc danh sách.", key)
        return self._views.update(view_id, **changes)

    def set_date_property(self, view_id: str, property_id: str) -> DatabaseView:
        """Set the Timeline/Calendar axis; an empty ID asks the backend to create Date if needed."""
        view = self._views.get(view_id)
        if view is None:
            raise NotFoundError("Không tìm thấy View.")
        if view.layout_type not in {LayoutType.TIMELINE.value, LayoutType.CALENDAR.value}:
            raise ValidationError("Chỉ Timeline và Calendar có thuộc tính trục Date.", "view_id")
        definitions = self._properties.list_definitions(view.database_id)
        config = dict(view.view_config or {})
        if property_id:
            selected = next((prop for prop in definitions if prop.id == property_id), None)
            if selected is None or selected.type != PropertyType.DATE.value:
                raise ValidationError("Thuộc tính trục phải là Date trong cùng Database.", "property_id")
            config["date_property_id"] = selected.id
            return self.update_view_config(view_id, view_config=config)

        selected = next((prop for prop in definitions if prop.type == PropertyType.DATE.value), None)
        if selected is not None:
            config["date_property_id"] = selected.id
            return self.update_view_config(view_id, view_config=config)

        used_slugs = {prop.slug for prop in definitions}
        slug = "date"
        suffix = 2
        while slug in used_slugs:
            slug = f"date_{suffix}"
            suffix += 1
        created = PropertyDefinition(
            id=new_id(), database_id=view.database_id, name="Date", slug=slug, type=PropertyType.DATE.value,
            position=len(definitions), config={"include_time": False, "allow_end_date": True},
        )
        config["date_property_id"] = created.id
        self._validate_view_config(config, {**{item.id: item for item in definitions}, created.id: created})
        return self._views.set_date_property(view_id, created, config)

    def reorder_views(self, database_id: str, ordered_view_ids: list[str]) -> None:
        views = self.list_views(database_id)
        allowed = {view.id for view in views}
        if len(ordered_view_ids) != len(allowed) or set(ordered_view_ids) != allowed:
            raise ValidationError("Cần truyền đủ ID View thuộc Database theo thứ tự mới.", "view_ids")
        self._views.reorder(ordered_view_ids)

    def delete_view(self, view_id: str) -> None:
        view = self._views.get(view_id)
        if view is None:
            raise NotFoundError("Không tìm thấy View.")
        self._views.delete(view_id)

    def create_linked_view(
        self, host_page_id: str, source_database_id: str, name: str, layout: LayoutType
    ) -> DatabaseView:
        source = self._databases.get(source_database_id)
        if source is None:
            raise NotFoundError("Không tìm thấy Database nguồn.")
        if self._pages is None:
            raise ValidationError("Chưa cấu hình PageRepository để kiểm tra Dashboard.")
        host = self._pages.get(host_page_id)
        if host is None or host.page_kind != "dashboard" or host.database_id is not None:
            raise ValidationError("Linked View chỉ có thể đặt trên Dashboard.", "host_page_id")
        user = self._session.require_user()
        view = DatabaseView(
            id=new_id(), database_id=source_database_id, host_page_id=host_page_id,
            is_linked_view=True, name=self._name(name), created_by=user.id,
            layout_type=self._layout(layout), view_config={},
        )
        return self._views.insert(view)

    def resolve_linked_source(self, view_id: str) -> tuple[DatabaseView, bool]:
        view = self._views.get(view_id)
        if view is None:
            raise NotFoundError("Không tìm thấy View.")
        if not view.is_linked_view or view.host_page_id is None:
            raise ValidationError("View này không phải Linked View.", "view_id")
        source = self._databases.get(view.database_id, include_deleted=True)
        return view, bool(source and not source.is_deleted)

    @staticmethod
    def _name(name: str) -> str:
        value = " ".join(name.split()) if isinstance(name, str) else ""
        if not value or len(value) > 150:
            raise ValidationError("Tên View phải có từ 1 đến 150 ký tự.", "name")
        return value

    @staticmethod
    def _layout(layout: LayoutType | str) -> str:
        try:
            return layout.value if isinstance(layout, LayoutType) else LayoutType(str(layout).lower()).value
        except ValueError as error:
            raise ValidationError("Layout View không hợp lệ.", "layout_type") from error

    @classmethod
    def _validate_filter(cls, tree: FilterGroup, props: dict[str, PropertyDefinition]) -> None:
        for condition in tree.conditions:
            if isinstance(condition, FilterGroup):
                cls._validate_filter(condition, props)
            elif condition.property_id not in props:
                raise FilterError(f"Filter tham chiếu thuộc tính không tồn tại: {condition.property_id}.")

    @staticmethod
    def _validate_view_config(config: Any, props: dict[str, PropertyDefinition]) -> None:
        if not isinstance(config, dict):
            raise ValidationError("view_config phải là JSON object.", "view_config")
        property_ids = []
        for key in ("date_property_id", "board_group_by_property_id"):
            if config.get(key):
                property_ids.append(config[key])
        for key in ("card_properties", "visible_property_ids", "visible_properties"):
            if config.get(key) is not None:
                if not isinstance(config[key], list):
                    raise ValidationError(f"{key} phải là danh sách property ID.", "view_config")
                property_ids.extend(config[key])
        visibility = config.get("properties_visibility", [])
        if not isinstance(visibility, list):
            raise ValidationError("properties_visibility phải là danh sách.", "view_config")
        for entry in visibility:
            if not isinstance(entry, dict) or not entry.get("property_id"):
                raise ValidationError("Mỗi cấu hình visibility cần property_id.", "view_config")
            property_ids.append(entry["property_id"])
        missing = [property_id for property_id in property_ids if property_id not in props]
        if missing:
            raise ValidationError(f"view_config tham chiếu thuộc tính không tồn tại: {missing[0]}.", "view_config")
