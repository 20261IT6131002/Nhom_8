"""CRUD Database / Page / Page Blocks"""

from __future__ import annotations

from typing import Any

from ..exceptions import NotFoundError, ValidationError
from ..models import (
    BlockType,
    DatabaseDef,
    Page,
    PageBlock,
    PageWithValues,
    PropertyDefinition,
    PropertyType,
)
from ..repositories import (
    BlockRepository,
    DatabaseRepository,
    PageRepository,
    PropertyRepository,
    TemplateRepository,
)
from ..utils.event_bus import EventBus
from ..utils.ids import new_id
from .hooks import Hooks
from .session import SessionManager

DEFAULT_STATUS_CONFIG: dict[str, Any] = {
    "groups": {
        "todo": [{"id": "st_todo", "label": "Chưa làm", "color": "default"}],
        "in_progress": [
            {"id": "st_doing", "label": "Đang làm", "color": "blue"},
            {"id": "st_review", "label": "Chờ duyệt", "color": "yellow"},
        ],
        "complete": [{"id": "st_done", "label": "Hoàn thành", "color": "green"}],
    },
    "default_option_id": "st_todo",
}


def _actor_id(session: SessionManager, fallback: str | None = None) -> str:
    if fallback:
        return fallback
    if session.current_user is not None:
        return session.current_user.id
    return session.require_user().id


def normalize_property_value(definition: PropertyDefinition | None, value: dict[str, Any] | None) -> dict[str, Any]:
    """Chuẩn hoá `value_json` theo kiểu thuộc tính (docs/data-contract.md)."""
    if not value:
        return {}
    if definition is None:
        return dict(value)

    ptype = definition.type
    if ptype == PropertyType.NUMBER.value:
        raw = value.get("number")
        if raw is None or raw == "":
            return {}
        try:
            return {"number": float(raw)}
        except (TypeError, ValueError) as exc:
            raise ValidationError(
                f"Giá trị số không hợp lệ cho cột '{definition.name}': {raw!r}",
                field=definition.id,
            ) from exc

    if ptype == PropertyType.CHECKBOX.value:
        return {"checked": bool(value.get("checked", False))}

    if ptype == PropertyType.STATUS.value:
        opt_id = value.get("option_id")
        if not opt_id:
            return {}
        label = value.get("label")
        group = value.get("group")
        if not label or not group:
            for grp_name, opts in (definition.config.get("groups") or {}).items():
                for opt in opts:
                    if opt.get("id") == opt_id:
                        label = label or opt.get("label", opt_id)
                        group = group or grp_name
                        break
        return {"option_id": str(opt_id), "label": str(label or opt_id), "group": str(group or "todo")}

    if ptype == PropertyType.SELECT.value:
        opt_id = value.get("option_id")
        if not opt_id:
            return {}
        label = value.get("label")
        if not label:
            for opt in definition.config.get("options") or []:
                if opt.get("id") == opt_id:
                    label = opt.get("label", opt_id)
                    break
        return {"option_id": str(opt_id), "label": str(label or opt_id)}

    if ptype == PropertyType.MULTI_SELECT.value:
        option_ids = [str(x) for x in (value.get("option_ids") or []) if x]
        return {"option_ids": option_ids} if option_ids else {}

    if ptype == PropertyType.PERSON.value:
        user_ids = [str(x) for x in (value.get("user_ids") or []) if x]
        user_id = value.get("user_id")
        if user_id and str(user_id) not in user_ids:
            user_ids.insert(0, str(user_id))
        if not user_id and user_ids:
            user_id = user_ids[0]
        if not user_id:
            return {}
        return {"user_id": str(user_id), "user_ids": user_ids}

    if ptype == PropertyType.DATE.value:
        start = value.get("start")
        if not start:
            return {}
        normalized: dict[str, Any] = {"start": str(start), "include_time": bool(value.get("include_time", False))}
        if value.get("end"):
            normalized["end"] = str(value["end"])
        return normalized

    if ptype in (PropertyType.TITLE.value, PropertyType.TEXT.value, PropertyType.URL.value):
        text = value.get("text")
        return {"text": str(text)} if text is not None else {}

    return dict(value)


class DatabaseService:
    def __init__(self, databases: DatabaseRepository, properties: PropertyRepository, session: SessionManager) -> None:
        self._databases, self._properties, self._session = databases, properties, session

    def list_databases(self, workspace_id: str) -> list[DatabaseDef]:
        return self._databases.list_by_workspace(workspace_id, include_deleted=False)

    def create_database(self, workspace_id: str, name: str, id_prefix: str = "TASK") -> DatabaseDef:
        """Tạo Database + thuộc tính Title gốc (không xoá được) + vài cột mặc định trong một transaction."""
        clean_name = name.strip()
        if not clean_name:
            raise ValidationError("Tên Database không được để trống.", field="name")
        clean_prefix = id_prefix.strip().upper() or "TASK"
        if len(clean_prefix) > 20:
            raise ValidationError("Tiền tố mã định danh không được vượt quá 20 ký tự.", field="id_prefix")

        creator_id = _actor_id(self._session)
        db_def = DatabaseDef(
            id=new_id(),
            workspace_id=workspace_id,
            name=clean_name,
            id_prefix=clean_prefix,
            created_by=creator_id,
        )
        default_props = [
            PropertyDefinition(
                id=new_id(),
                database_id=db_def.id,
                name="Tên",
                slug="title",
                type=PropertyType.TITLE.value,
                is_system=True,
                is_required=True,
                position=1,
                config={},
            ),
            PropertyDefinition(
                id=new_id(),
                database_id=db_def.id,
                name="Mã",
                slug="task_id",
                type=PropertyType.ID.value,
                is_system=True,
                is_required=False,
                position=2,
                config={"prefix": clean_prefix},
            ),
            PropertyDefinition(
                id=new_id(),
                database_id=db_def.id,
                name="Trạng thái",
                slug="status",
                type=PropertyType.STATUS.value,
                is_system=False,
                is_required=False,
                position=3,
                config=dict(DEFAULT_STATUS_CONFIG),
            ),
            PropertyDefinition(
                id=new_id(),
                database_id=db_def.id,
                name="Hạn",
                slug="due_date",
                type=PropertyType.DATE.value,
                is_system=False,
                is_required=False,
                position=4,
                config={"include_time": False, "allow_end_date": True},
            ),
        ]

        created = self._databases.insert(db_def)
        for prop in default_props:
            self._properties.insert_definition(prop)
        return created

    def rename_database(self, database_id: str, name: str) -> DatabaseDef:
        clean_name = name.strip()
        if not clean_name:
            raise ValidationError("Tên Database không được để trống.", field="name")
        return self._databases.update(database_id, name=clean_name)

    def delete_database(self, database_id: str) -> None:
        """Xoá mềm (đưa vào thùng rác)."""
        existing = self._databases.get(database_id, include_deleted=False)
        if existing is None:
            raise NotFoundError(f"Không tìm thấy Database: {database_id}")
        self._databases.set_deleted(database_id, True)

    def restore_database(self, database_id: str) -> DatabaseDef:
        existing = self._databases.get(database_id, include_deleted=True)
        if existing is None:
            raise NotFoundError(f"Không tìm thấy Database: {database_id}")
        self._databases.set_deleted(database_id, False)
        return self._databases.get(database_id, include_deleted=False) or existing


class PageService:
    def __init__(
        self,
        pages: PageRepository,
        hooks: EventBus,
        session: SessionManager,
        *,
        properties: PropertyRepository | None = None,
        blocks: BlockRepository | None = None,
        templates: TemplateRepository | None = None,
        databases: DatabaseRepository | None = None,
    ) -> None:
        self._pages = pages
        self._hooks = hooks
        self._session = session
        db = getattr(pages, "_db", None)
        self._properties = properties or (PropertyRepository(db) if db is not None else None)
        self._blocks = blocks or (BlockRepository(db) if db is not None else None)
        self._templates = templates or (TemplateRepository(db) if db is not None else None)
        self._databases = databases or (DatabaseRepository(db) if db is not None else None)

    def get_page(self, page_id: str) -> PageWithValues:
        page = self._pages.get(page_id)
        if page is None:
            raise NotFoundError(f"Không tìm thấy Page: {page_id}")
        values: dict[str, dict[str, Any]] = {}
        if self._properties is not None:
            values = {pv.property_id: pv.value_json for pv in self._properties.get_values(page_id)}
        return PageWithValues(page=page, values=values)

    def create_page(
        self,
        database_id: str,
        title: str = "",
        values: dict[str, dict[str, Any]] | None = None,
        parent_page_id: str | None = None,
        template_id: str | None = None,
        *,
        depth: int = 0,
        correlation_id: str | None = None,
        created_by: str | None = None,
    ) -> Page:
        """Tạo Task. Phát `Hooks.PAGE_ADDED`. `template_id` do cung cấp phần sao chép mẫu."""
        workspace_id = "default"
        if self._databases is not None:
            db_def = self._databases.get(database_id)
            if db_def is None:
                raise NotFoundError(f"Không tìm thấy Database: {database_id}")
            workspace_id = db_def.workspace_id

        template = None
        if template_id is not None and self._templates is not None:
            template = self._templates.get(template_id)
            if template is None:
                raise NotFoundError(f"Không tìm thấy Template: {template_id}")

        actor = _actor_id(self._session, fallback=created_by or (template.created_by if template else None))

        merged_values: dict[str, dict[str, Any]] = {}
        if template is not None:
            for pid, val in (template.default_properties or {}).items():
                merged_values[pid] = dict(val) if isinstance(val, dict) else val
        for pid, val in (values or {}).items():
            merged_values[pid] = dict(val) if isinstance(val, dict) else val

        if self._properties is not None and merged_values:
            defs = {d.id: d for d in self._properties.list_definitions(database_id)}
            merged_values = {
                pid: normalize_property_value(defs.get(pid), val)
                for pid, val in merged_values.items()
                if val
            }

        siblings = self._pages.list_by_database(database_id) if hasattr(self._pages, "list_by_database") else []
        next_order = max((float(p.sort_order) for p in siblings), default=0.0) + 1000.0

        page = Page(
            id=new_id(),
            workspace_id=workspace_id,
            database_id=database_id,
            parent_page_id=parent_page_id,
            page_kind="record",
            title=title or (template.name if template is not None else ""),
            icon=template.icon if template is not None else None,
            sort_order=next_order,
            created_by=actor,
        )
        created = self._pages.insert(page, values=merged_values)

        if template is not None and self._blocks is not None and template.template_blocks:
            self._clone_template_blocks(created.id, template.template_blocks, parent_block_id=None)

        self._hooks.publish(Hooks.PAGE_ADDED, page=created, depth=depth, correlation_id=correlation_id)
        return created

    def _clone_template_blocks(
        self, page_id: str, blocks_spec: list[dict[str, Any]], parent_block_id: str | None
    ) -> None:
        assert self._blocks is not None
        for idx, spec in enumerate(blocks_spec, start=1):
            block = PageBlock(
                id=new_id(),
                page_id=page_id,
                parent_block_id=parent_block_id,
                block_type=str(spec.get("block_type", BlockType.PARAGRAPH.value)),
                content=dict(spec.get("content") or {}),
                position=float(idx * 100),
            )
            inserted = self._blocks.insert(block)
            children = spec.get("children") or []
            if children:
                self._clone_template_blocks(page_id, children, parent_block_id=inserted.id)

    def update_title(self, page_id: str, title: str) -> Page:
        existing = self._pages.get(page_id)
        if existing is None:
            raise NotFoundError(f"Không tìm thấy Page: {page_id}")
        return self._pages.update(page_id, title=title)

    def set_property_value(
        self,
        page_id: str,
        property_id: str,
        value: dict[str, Any],
        *,
        depth: int = 0,
        correlation_id: str | None = None,
    ) -> PageWithValues:
        """Ghi giá trị một thuộc tính."""
        page = self._pages.get(page_id)
        if page is None:
            raise NotFoundError(f"Không tìm thấy Page: {page_id}")

        definition = self._properties.get_definition(property_id) if self._properties is not None else None
        normalized = normalize_property_value(definition, value)

        old_value: dict[str, Any] | None = None
        if definition is not None and definition.type == PropertyType.TITLE.value:
            old_value = {"text": page.title}
            page = self._pages.update(page_id, title=str(normalized.get("text", "")))
        else:
            if self._properties is None:
                raise ValidationError("Không có PropertyRepository để lưu thuộc tính.")
            current_values = {pv.property_id: pv.value_json for pv in self._properties.get_values(page_id)}
            old_value = current_values.get(property_id)
            if normalized:
                self._properties.upsert_value(page_id, property_id, normalized)
            else:
                self._properties.delete_value(page_id, property_id)

        self._hooks.publish(
            Hooks.PROPERTY_EDITED,
            page_id=page_id,
            database_id=page.database_id,
            property_id=property_id,
            old=old_value,
            new=normalized,
            depth=depth,
            correlation_id=correlation_id,
        )
        if definition is not None and definition.type == PropertyType.DATE.value:
            self._hooks.publish(
                Hooks.DATES_CHANGED,
                page_id=page_id,
                database_id=page.database_id,
                depth=depth,
                correlation_id=correlation_id,
            )
        return self.get_page(page_id)

    def move_page(self, page_id: str, before_page_id: str | None) -> None:
        page = self._pages.get(page_id)
        if page is None:
            raise NotFoundError(f"Không tìm thấy Page: {page_id}")
        if not page.database_id:
            return
        siblings = [p for p in self._pages.list_by_database(page.database_id) if p.id != page_id]
        if before_page_id is None:
            new_order = max((float(p.sort_order) for p in siblings), default=0.0) + 1000.0
        else:
            target_idx = next((i for i, p in enumerate(siblings) if p.id == before_page_id), None)
            if target_idx is None:
                new_order = max((float(p.sort_order) for p in siblings), default=0.0) + 1000.0
            elif target_idx == 0:
                new_order = float(siblings[0].sort_order) / 2.0
            else:
                new_order = (float(siblings[target_idx - 1].sort_order) + float(siblings[target_idx].sort_order)) / 2.0
        self._pages.move(page_id, new_order)

    def delete_page(self, page_id: str) -> None:
        page = self._pages.get(page_id)
        if page is None:
            raise NotFoundError(f"Không tìm thấy Page: {page_id}")
        self._pages.set_deleted(page_id, True)
        self._hooks.publish(Hooks.PAGE_DELETED, page_id=page_id, database_id=page.database_id)


class BlockService:
    def __init__(self, blocks: BlockRepository) -> None:
        self._blocks = blocks

    def list_blocks(self, page_id: str) -> list[PageBlock]:
        return self._blocks.list_by_page(page_id)

    def add_block(
        self,
        page_id: str,
        block_type: str,
        content: dict[str, Any],
        parent_block_id: str | None = None,
        after_block_id: str | None = None,
    ) -> PageBlock:
        try:
            BlockType(block_type)
        except ValueError as exc:
            raise ValidationError(f"Loại khối không hợp lệ: {block_type!r}", field="block_type") from exc

        existing = [b for b in self._blocks.list_by_page(page_id) if b.parent_block_id == parent_block_id]
        if after_block_id is None:
            position = max((float(b.position) for b in existing), default=0.0) + 100.0
        else:
            idx = next((i for i, b in enumerate(existing) if b.id == after_block_id), None)
            if idx is None or idx == len(existing) - 1:
                position = max((float(b.position) for b in existing), default=0.0) + 100.0
            else:
                position = (float(existing[idx].position) + float(existing[idx + 1].position)) / 2.0

        block = PageBlock(
            id=new_id(),
            page_id=page_id,
            parent_block_id=parent_block_id,
            block_type=block_type,
            content=dict(content),
            position=position,
        )
        return self._blocks.insert(block)

    def update_block(self, block_id: str, content: dict[str, Any]) -> PageBlock:
        """Auto-save từng thao tác."""
        return self._blocks.update(block_id, content=dict(content))

    def delete_block(self, block_id: str) -> None:
        self._blocks.delete(block_id)
