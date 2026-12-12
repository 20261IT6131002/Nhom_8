"""Unit & GUI tests cho CMP-03 (SchemaPopover — quản lý Schema cột)."""

from __future__ import annotations

import os
from types import SimpleNamespace
from typing import Any

import pytest

pytest.importorskip("tkinter")
import tkinter as tk  # noqa: E402

from task_workspace.exceptions import SchemaError, ValidationError  # noqa: E402
from task_workspace.models import PropertyDefinition, PropertyType  # noqa: E402
from task_workspace.ui.components.schema_popover import (  # noqa: E402
    SchemaPopover,
    default_config,
    is_protected,
    normalize_config,
    slot_for_field,
    validate_config,
    validate_draft,
)
from task_workspace.ui.context import UIContext  # noqa: E402
from task_workspace.ui.events import EventBus, Events  # noqa: E402

DB = "db-tasks"


def _new_tk_root() -> tk.Tk:
    if os.name != "nt" and not os.environ.get("DISPLAY"):
        pytest.skip("Không có màn hình để chạy Tk")
    try:
        root = tk.Tk()
        root.withdraw()
        return root
    except tk.TclError as exc:  # pragma: no cover
        pytest.skip(f"Tk không khả dụng: {exc}")


def _props() -> list[PropertyDefinition]:
    return [
        PropertyDefinition("p-title", DB, "Tên", "ten", "title", is_system=True, position=0),
        PropertyDefinition("p-status", DB, "Trạng thái", "trang_thai", "status", position=1,
                           config=default_config("status")),
        PropertyDefinition("p-hours", DB, "Giờ", "gio", "number", position=2, config={"unit": "h"}),
    ]


class _FakeSchema:
    """Service giả: ghi lại lời gọi, có thể ép ném lỗi qua `fail`."""

    def __init__(self, props: list[PropertyDefinition]) -> None:
        self.props = list(props)
        self.calls: list[tuple[str, tuple, dict]] = []
        self.fail: dict[str, Exception] = {}

    def _record(self, op: str, *args: Any, **kwargs: Any) -> None:
        self.calls.append((op, args, kwargs))
        if op in self.fail:
            raise self.fail[op]

    def names(self) -> list[str]:
        return [c[0] for c in self.calls]

    def list_properties(self, database_id: str) -> list[PropertyDefinition]:
        return [p for p in self.props if p.database_id == database_id]

    def add_property(self, database_id, name, type_, config=None):
        self._record("add_property", database_id, name, type_, config=config)
        prop = PropertyDefinition(f"p-{len(self.props)}", database_id, name, name.lower(), type_.value,
                                  position=len(self.props), config=config or {})
        self.props.append(prop)
        return prop

    def update_property(self, property_id, name=None, config=None):
        self._record("update_property", property_id, name=name, config=config)
        prop = next(p for p in self.props if p.id == property_id)
        prop.name = name or prop.name
        if config is not None:
            prop.config = config
        return prop

    def change_type(self, property_id, new_type):
        self._record("change_type", property_id, new_type)
        prop = next(p for p in self.props if p.id == property_id)
        prop.type = new_type.value
        return prop

    def delete_property(self, property_id):
        self._record("delete_property", property_id)
        self.props = [p for p in self.props if p.id != property_id]


def _make(root, confirm=None, **kwargs):
    fake = _FakeSchema(_props())
    bus = EventBus()
    events: list[str] = []
    bus.subscribe(Events.SCHEMA_CHANGED, lambda database_id: events.append(database_id))
    ctx = UIContext(services=SimpleNamespace(schema=fake), bus=bus)  # type: ignore[arg-type]
    pop = SchemaPopover(root, ctx, DB, confirm=confirm, **kwargs)
    pop.pack()
    pop.wait_idle()
    return pop, fake, events


# ----------------------------------------------------------------------------- hàm thuần
def test_cmp03_default_status_config_has_three_groups():
    cfg = default_config("status")
    assert list(cfg["groups"]) == ["todo", "in_progress", "complete"]
    assert all(len(opts) == 1 for opts in cfg["groups"].values())
    assert normalize_config("status", {"groups": {"todo": []}})["groups"].keys() == cfg["groups"].keys()


def test_cmp03_validate_config_and_draft():
    assert validate_config("status", {"groups": {"todo": [], "in_progress": [], "complete": []}})
    dup = {"groups": {"todo": [{"label": "A"}], "in_progress": [{"label": "a"}], "complete": []}}
    assert "trùng" in (validate_config("status", dup) or "")
    assert validate_config("id", {"prefix": "1BAD"})
    assert validate_config("id", {"prefix": "TASK"}) is None
    assert validate_config("rollup", {"relation_property_id": "", "target_property_id": ""})
    errors = validate_draft("", "status", default_config("status"), [])
    assert "name" in errors
    assert "name" in validate_draft(" hạn ", "date", {}, ["Hạn"])  # trùng tên, không phân biệt hoa thường
    assert validate_draft("Mới", "text", {}, ["Hạn"]) == {}


def test_cmp03_slot_for_field_and_protection():
    assert slot_for_field("name") == "name"
    assert slot_for_field("type") == "type"
    assert slot_for_field("prefix") == "config"
    assert slot_for_field(None) == "general"
    assert is_protected({"type": "title"}) and is_protected({"type": "text", "is_system": True})
    assert not is_protected({"type": "status"})


# ----------------------------------------------------------------------------- GUI
@pytest.mark.gui
def test_cmp03_add_status_column_with_in_progress_labels():
    """Tiêu chí: thêm cột Status với nhãn "Đang làm", "Chờ duyệt" vào nhóm In Progress và thấy cột mới."""
    root = _new_tk_root()
    try:
        pop, fake, events = _make(root)
        pop.start_new()
        pop.set_name("Tiến độ")
        pop.set_type("status")
        editor = pop.config_editor
        editor.clear_group("in_progress")
        editor.add_label("in_progress", "Đang làm", "blue")
        editor.add_label("in_progress", "Chờ duyệt", "yellow")
        pop.save()
        pop.wait_idle()

        name, args, _ = fake.calls[0]
        assert name == "add_property"
        assert args[1] == "Tiến độ" and args[2] == PropertyType.STATUS
        groups = fake.calls[0][2]["config"]["groups"]
        assert [o["label"] for o in groups["in_progress"]] == ["Đang làm", "Chờ duyệt"]
        assert [o["label"] for o in groups["todo"]] == ["Chưa làm"]
        assert events == [DB]
        assert "Tiến độ" in [pop.tree.item(i, "values")[1] for i in pop.tree.get_children()]
        assert pop.selected()["name"] == "Tiến độ"
    finally:
        root.destroy()


@pytest.mark.gui
def test_cmp03_title_column_cannot_be_deleted_or_retyped():
    """Tiêu chí: thử xoá cột Title → bị chặn rõ ràng, không gọi service."""
    root = _new_tk_root()
    try:
        asked: list[str] = []
        pop, fake, events = _make(root, confirm=lambda t, m: asked.append(m) or True)
        pop.select("p-title")
        assert str(pop._btn_delete.cget("state")) == "disabled"
        assert str(pop._type_combo.cget("state")) == "disabled"
        pop.delete_selected()
        assert "Title" in pop.errors()["general"]
        assert "delete_property" not in fake.names() and not asked and not events
    finally:
        root.destroy()


@pytest.mark.gui
def test_cmp03_delete_requires_confirmation_and_warns_data_loss():
    root = _new_tk_root()
    try:
        messages: list[str] = []
        answer = {"ok": False}
        pop, fake, events = _make(root, confirm=lambda t, m: messages.append(m) or answer["ok"])
        pop.select("p-hours")
        pop.delete_selected()
        pop.wait_idle()
        assert "vĩnh viễn" in messages[0] and "Giờ" in messages[0]
        assert "delete_property" not in fake.names()  # người dùng huỷ

        answer["ok"] = True
        pop.delete_selected()
        pop.wait_idle()
        assert fake.names().count("delete_property") == 1
        assert events == [DB]
        assert "p-hours" not in pop.tree.get_children()
    finally:
        root.destroy()


@pytest.mark.gui
def test_cmp03_change_type_warns_then_maps_values():
    root = _new_tk_root()
    try:
        messages: list[str] = []
        pop, fake, events = _make(root, confirm=lambda t, m: messages.append(m) or True)
        pop.select("p-hours")
        pop.set_type("text")
        pop.save()
        pop.wait_idle()
        assert messages and "ánh xạ" in messages[0]
        assert fake.names() == ["change_type", "update_property"]
        assert fake.calls[0][1] == ("p-hours", PropertyType.TEXT)
        assert events == [DB]
    finally:
        root.destroy()


@pytest.mark.gui
def test_cmp03_change_type_cancelled_does_not_call_service():
    root = _new_tk_root()
    try:
        pop, fake, events = _make(root, confirm=lambda t, m: False)
        pop.select("p-hours")
        pop.set_type("text")
        pop.save()
        pop.wait_idle()
        assert fake.names() == [] and events == []
    finally:
        root.destroy()


@pytest.mark.gui
def test_cmp03_rename_and_config_only_calls_update_once():
    root = _new_tk_root()
    try:
        pop, fake, events = _make(root)
        pop.select("p-hours")
        pop.set_name("Giờ ước tính")
        pop.config_editor.unit_var.set("giờ")
        pop.save()
        pop.wait_idle()
        assert fake.names() == ["update_property"]
        assert fake.calls[0][2] == {"name": "Giờ ước tính", "config": {"unit": "giờ"}}
        assert events == [DB]
    finally:
        root.destroy()


@pytest.mark.gui
def test_cmp03_client_validation_blocks_service_call():
    root = _new_tk_root()
    try:
        pop, fake, events = _make(root)
        pop.start_new()
        pop.set_name("giờ")  # trùng "Giờ" (không phân biệt hoa thường)
        pop.save()
        pop.wait_idle()
        assert "đã tồn tại" in pop.errors()["name"]
        assert fake.names() == [] and events == []
    finally:
        root.destroy()


@pytest.mark.gui
def test_cmp03_service_errors_show_at_the_right_field():
    root = _new_tk_root()
    try:
        pop, fake, events = _make(root)
        pop.start_new()
        pop.set_name("Cột mới")
        fake.fail["add_property"] = ValidationError("Tên không hợp lệ.", "name")
        pop.save()
        pop.wait_idle()
        assert pop.errors() == {"name": "Tên không hợp lệ."}

        fake.fail["add_property"] = ValidationError("Tiền tố đã dùng.", "prefix")
        pop.save()
        pop.wait_idle()
        assert pop.errors() == {"config": "Tiền tố đã dùng."}

        fake.fail["add_property"] = SchemaError("Thao tác không được phép.")
        pop.save()
        pop.wait_idle()
        assert pop.errors() == {"general": "Thao tác không được phép."}
        assert events == []  # lỗi thì không phát SCHEMA_CHANGED
    finally:
        root.destroy()


@pytest.mark.gui
def test_cmp03_unimplemented_service_is_friendly():
    root = _new_tk_root()
    try:
        pop, fake, _ = _make(root)
        pop.start_new()
        pop.set_name("Cột mới")
        fake.fail["add_property"] = NotImplementedError("API-02")
        pop.save()
        pop.wait_idle()
        assert "API-02" in pop.errors()["general"]
    finally:
        root.destroy()


@pytest.mark.gui
def test_cmp03_reorder_and_visibility_callbacks():
    root = _new_tk_root()
    try:
        orders: list[list[str]] = []
        visibility: list[tuple[str, bool]] = []
        pop, _, _ = _make(
            root,
            on_reorder=orders.append,
            on_visibility_change=lambda pid, vis: visibility.append((pid, vis)),
        )
        pop.select("p-hours")
        pop.move_selected(-1)
        assert orders == [["p-title", "p-hours", "p-status"]]
        pop.toggle_visibility()
        assert visibility == [("p-hours", False)]
        assert pop.tree.item("p-hours", "values")[0] == ""
        pop.toggle_visibility()
        assert visibility[-1] == ("p-hours", True)
        pop.select("p-title")
        pop.toggle_visibility()  # Title không ẩn được
        assert len(visibility) == 2
    finally:
        root.destroy()


@pytest.mark.gui
def test_cmp03_select_and_id_and_relation_config_roundtrip():
    root = _new_tk_root()
    try:
        pop, fake, _ = _make(root, databases=[{"id": "db-2", "name": "Projects"}])
        pop.start_new()
        pop.set_name("Ưu tiên")
        pop.set_type("select")
        pop.config_editor.add_label("Cao", "red")
        pop.config_editor.add_label("Thấp", "green")
        pop.save()
        pop.wait_idle()
        opts = fake.calls[-1][2]["config"]["options"]
        assert [(o["label"], o["color"]) for o in opts] == [("Cao", "red"), ("Thấp", "green")]

        pop.start_new()
        pop.set_name("Mã")
        pop.set_type("id")
        pop.config_editor.prefix_var.set("tsk")
        pop.save()
        pop.wait_idle()
        assert fake.calls[-1][2]["config"] == {"prefix": "TSK"}

        pop.start_new()
        pop.set_name("Dự án")
        pop.set_type("relation")
        pop.save()  # chưa chọn database đích
        assert "database đích" in pop.errors()["config"]
        pop.config_editor.target.set_value("db-2")
        pop.save()
        pop.wait_idle()
        assert fake.calls[-1][2]["config"]["target_database_id"] == "db-2"
    finally:
        root.destroy()


@pytest.mark.gui
def test_cmp03_event_loop_does_not_rebuild_open_form():
    """Sự kiện <<TreeviewSelect>> gửi trễ không được dựng lại form (mất chữ đang gõ / lặp vô hạn)."""
    root = _new_tk_root()
    try:
        pop, _, _ = _make(root)
        pop.select("p-hours")
        pop.set_name("Đang gõ dở")
        editor = pop.config_editor
        for _ in range(5):
            root.update()
        assert pop.name_var.get() == "Đang gõ dở"
        assert pop.config_editor is editor
        pop.tree.selection_set("p-status")  # người dùng bấm sang cột khác → phải mở form mới
        for _ in range(3):
            root.update()
        assert pop.selected()["id"] == "p-status"
    finally:
        root.destroy()
