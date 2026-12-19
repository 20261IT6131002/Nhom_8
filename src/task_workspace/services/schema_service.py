"""Quản lý Schema thuộc tính động"""

from __future__ import annotations

import copy
import re
import unicodedata
from typing import Any

from ..exceptions import NotFoundError, SchemaError, ValidationError
from ..models import PropertyDefinition, PropertyType, StatusGroup
from ..repositories import PropertyRepository
from .database_service import DEFAULT_STATUS_CONFIG
from .session import SessionManager

_REQUIRED_STATUS_GROUPS = {g.value for g in StatusGroup}


def _slugify(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", normalized.lower()).strip("_")
    return slug or "prop"


def _validate_config(type_: PropertyType, config: dict[str, Any] | None) -> dict[str, Any]:
    cfg = copy.deepcopy(config) if config is not None else {}
    if type_ is PropertyType.STATUS:
        if not cfg:
            return copy.deepcopy(DEFAULT_STATUS_CONFIG)
        groups = cfg.get("groups")
        if not isinstance(groups, dict) or not set(groups) >= _REQUIRED_STATUS_GROUPS:
            raise ValidationError(
                "Thuộc tính Status phải có đủ 3 nhóm: todo, in_progress, complete.",
                field="config",
            )
        return cfg

    if type_ in (PropertyType.SELECT, PropertyType.MULTI_SELECT):
        options = cfg.setdefault("options", [])
        if not isinstance(options, list):
            raise ValidationError("Cấu hình options phải là danh sách.", field="config")
        return cfg

    if type_ is PropertyType.DATE:
        cfg.setdefault("include_time", False)
        cfg.setdefault("allow_end_date", True)
        return cfg

    if type_ is PropertyType.ID:
        cfg.setdefault("prefix", "TASK")
        return cfg

    if type_ is PropertyType.RELATION:
        if cfg and not cfg.get("target_database_id"):
            raise ValidationError("Thuộc tính Relation cần `target_database_id`.", field="config")
        cfg.setdefault("two_way", False)
        cfg.setdefault("cardinality", "many_to_many")
        return cfg

    if type_ is PropertyType.ROLLUP:
        if cfg and not (cfg.get("relation_property_id") and cfg.get("target_property_id")):
            raise ValidationError(
                "Thuộc tính Rollup cần `relation_property_id` và `target_property_id`.",
                field="config",
            )
        cfg.setdefault("function", "count")
        cfg.setdefault("display", "number")
        return cfg

    return cfg


def _unique_slug(base: str, existing_slugs: set[str]) -> str:
    if base not in existing_slugs:
        return base
    idx = 2
    while f"{base}_{idx}" in existing_slugs:
        idx += 1
    return f"{base}_{idx}"


class SchemaService:
    def __init__(self, properties: PropertyRepository, session: SessionManager) -> None:
        self._properties, self._session = properties, session

    def list_properties(self, database_id: str) -> list[PropertyDefinition]:
        return self._properties.list_definitions(database_id)

    def add_property(
        self, database_id: str, name: str, type_: PropertyType, config: dict[str, Any] | None = None
    ) -> PropertyDefinition:
        """Thêm cột; mọi bản ghi hiện có hiển thị giá trị mặc định của kiểu đó ( bước 4)."""
        clean_name = name.strip()
        if not clean_name:
            raise ValidationError("Tên thuộc tính không được để trống.", field="name")
        if isinstance(type_, str):
            type_ = PropertyType(type_)

        existing = self._properties.list_definitions(database_id)
        if type_ is PropertyType.TITLE and any(d.type == PropertyType.TITLE.value for d in existing):
            raise SchemaError("Mỗi Database chỉ được có duy nhất 1 cột Title gốc.", field="type")

        validated_cfg = _validate_config(type_, config)
        slug = _unique_slug(_slugify(clean_name), {d.slug for d in existing})
        position = max((d.position for d in existing), default=0) + 1

        from ..utils.ids import new_id

        definition = PropertyDefinition(
            id=new_id(),
            database_id=database_id,
            name=clean_name,
            slug=slug,
            type=type_.value,
            is_system=(type_ is PropertyType.TITLE),
            is_required=(type_ is PropertyType.TITLE),
            position=position,
            config=validated_cfg,
        )
        return self._properties.insert_definition(definition)

    def update_property(
        self, property_id: str, name: str | None = None, config: dict[str, Any] | None = None
    ) -> PropertyDefinition:
        existing = self._properties.get_definition(property_id)
        if existing is None:
            raise NotFoundError(f"Không tìm thấy thuộc tính: {property_id}")

        changes: dict[str, Any] = {}
        if name is not None:
            clean_name = name.strip()
            if not clean_name:
                raise ValidationError("Tên thuộc tính không được để trống.", field="name")
            changes["name"] = clean_name
        if config is not None:
            changes["config"] = _validate_config(PropertyType(existing.type), config)
        return self._properties.update_definition(property_id, **changes)

    def change_type(self, property_id: str, new_type: PropertyType) -> PropertyDefinition:
        """Đổi kiểu cột và ánh xạ giá trị hiện có (vd."""
        if isinstance(new_type, str):
            new_type = PropertyType(new_type)

        existing = self._properties.get_definition(property_id)
        if existing is None:
            raise NotFoundError(f"Không tìm thấy thuộc tính: {property_id}")
        if existing.type == PropertyType.TITLE.value or existing.is_system:
            raise SchemaError("Không thể đổi kiểu cột hệ thống / cột Title gốc.", field="type")
        if new_type is PropertyType.TITLE:
            raise SchemaError("Không thể đổi một cột thường thành cột Title gốc.", field="type")
        if existing.type == new_type.value:
            return existing

        values = self._properties.list_values_by_property(property_id)
        new_cfg, mapped_values = _remap_property_values(existing, new_type, values)

        updated = self._properties.update_definition(property_id, type=new_type.value, config=new_cfg)
        for page_id, new_val in mapped_values:
            if new_val:
                self._properties.upsert_value(page_id, property_id, new_val)
            else:
                self._properties.delete_value(page_id, property_id)
        return updated

    def delete_property(self, property_id: str) -> None:
        """Xoá cột và toàn bộ giá trị. Cột Title gốc (`is_system`) → `SchemaError` ( AC1)."""
        existing = self._properties.get_definition(property_id)
        if existing is None:
            raise NotFoundError(f"Không tìm thấy thuộc tính: {property_id}")
        if existing.type == PropertyType.TITLE.value or existing.is_system:
            raise SchemaError("Không thể xoá cột Title gốc của Database.", field="property_id")
        self._properties.delete_definition(property_id)

    def next_task_code(self, database_id: str) -> str:
        """Mã định danh tự tăng kèm tiền tố, vd. `TASK-7`."""
        code, _seq = self._properties.next_id_code(database_id)
        return code


def _remap_property_values(
    old_def: PropertyDefinition, new_type: PropertyType, values: list[Any]
) -> tuple[dict[str, Any], list[tuple[str, dict[str, Any]]]]:
    """Ánh xạ cấu hình & giá trị khi đổi kiểu cột."""
    old_type = PropertyType(old_def.type)
    mapped: list[tuple[str, dict[str, Any]]] = []

    if new_type is PropertyType.STATUS:
        new_cfg = copy.deepcopy(DEFAULT_STATUS_CONFIG)
        by_label: dict[str, tuple[dict[str, Any], str]] = {}
        for grp_name, opts in new_cfg["groups"].items():
            for opt in opts:
                by_label[opt["label"].strip().lower()] = (opt, grp_name)

        for opt in old_def.config.get("options") or []:
            key = str(opt.get("label", "")).strip().lower()
            if key and key not in by_label:
                new_opt = {
                    "id": opt.get("id") or _slugify(key),
                    "label": opt["label"],
                    "color": opt.get("color", "gray"),
                }
                new_cfg["groups"]["todo"].append(new_opt)
                by_label[key] = (new_opt, "todo")

        for pv in values:
            val = pv.value_json or {}
            raw_label = str(val.get("label") or val.get("text") or "").strip()
            if not raw_label:
                mapped.append((pv.page_id, {}))
                continue
            hit = by_label.get(raw_label.lower())
            if hit is None:
                new_opt = {"id": f"st_{_slugify(raw_label)}", "label": raw_label, "color": "gray"}
                new_cfg["groups"]["todo"].append(new_opt)
                by_label[raw_label.lower()] = (new_opt, "todo")
                hit = (new_opt, "todo")
            opt_obj, grp_name = hit
            mapped.append((pv.page_id, {"option_id": opt_obj["id"], "label": opt_obj["label"], "group": grp_name}))
        return new_cfg, mapped

    if new_type is PropertyType.SELECT:
        options: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        if old_type is PropertyType.STATUS:
            for opts in (old_def.config.get("groups") or {}).values():
                for opt in opts:
                    if opt["id"] not in seen_ids:
                        options.append({"id": opt["id"], "label": opt["label"], "color": opt.get("color", "default")})
                        seen_ids.add(opt["id"])
        elif old_type is PropertyType.MULTI_SELECT:
            for opt in old_def.config.get("options") or []:
                options.append(dict(opt))
                seen_ids.add(opt["id"])

        opt_by_id = {o["id"]: o for o in options}
        for pv in values:
            val = pv.value_json or {}
            if old_type is PropertyType.STATUS and val.get("option_id"):
                mapped.append(
                    (pv.page_id, {"option_id": val["option_id"], "label": val.get("label", val["option_id"])})
                )
            elif old_type is PropertyType.MULTI_SELECT and val.get("option_ids"):
                first = val["option_ids"][0]
                label = opt_by_id.get(first, {}).get("label", first)
                mapped.append((pv.page_id, {"option_id": first, "label": label}))
            elif val.get("text"):
                txt = str(val["text"]).strip()
                oid = f"opt_{_slugify(txt)}"
                if oid not in opt_by_id:
                    opt = {"id": oid, "label": txt, "color": "default"}
                    options.append(opt)
                    opt_by_id[oid] = opt
                mapped.append((pv.page_id, {"option_id": oid, "label": txt}))
            else:
                mapped.append((pv.page_id, {}))
        return {"options": options}, mapped

    if new_type is PropertyType.MULTI_SELECT:
        options = list(old_def.config.get("options") or [])
        if old_type is PropertyType.STATUS:
            options = [opt for opts in (old_def.config.get("groups") or {}).values() for opt in opts]
        for pv in values:
            val = pv.value_json or {}
            if val.get("option_id"):
                mapped.append((pv.page_id, {"option_ids": [str(val["option_id"])]}))
            elif val.get("option_ids"):
                mapped.append((pv.page_id, {"option_ids": list(val["option_ids"])}))
            else:
                mapped.append((pv.page_id, {}))
        return {"options": options}, mapped

    if new_type is PropertyType.TEXT:
        for pv in values:
            val = pv.value_json or {}
            text = (
                val.get("text")
                or val.get("label")
                or (str(val["number"]) if "number" in val and val["number"] is not None else "")
                or (val.get("start") or "")
            )
            mapped.append((pv.page_id, {"text": str(text)} if text != "" else {}))
        return {}, mapped

    if new_type is PropertyType.NUMBER:
        for pv in values:
            val = pv.value_json or {}
            raw = val.get("number", val.get("text"))
            try:
                mapped.append((pv.page_id, {"number": float(raw)} if raw not in (None, "") else {}))
            except (TypeError, ValueError):
                mapped.append((pv.page_id, {}))
        return {"format": "number", "precision": 1}, mapped

    return _validate_config(new_type, {}), [(pv.page_id, {}) for pv in values]
