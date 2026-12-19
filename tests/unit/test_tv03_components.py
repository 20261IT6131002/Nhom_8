from __future__ import annotations

import pytest

from task_workspace.bootstrap import build_container
from task_workspace.config import load_config
from task_workspace.models import BoolOp, FilterGroup, GroupConfig, OpenMode, SortRule
from task_workspace.ui.components import (
    AutomationBuilder,
    BlockEditor,
    FilterPopover,
    PeekWindow,
    RepeatDialog,
    SchemaPopover,
    SortGroupPopover,
    TemplateModal,
)
from task_workspace.ui.context import UIContext
from task_workspace.ui.events import EventBus, Events
from task_workspace.ui.mock_props import MOCK_VIEW_PROPS

pytestmark = pytest.mark.gui


def _ctx() -> UIContext:
    return UIContext(services=build_container(load_config(env_file=None, environ={})), bus=EventBus())


def test_cmp02_peek_window_modes_and_block_editor_todo_shortcut(root) -> None:
    ctx = _ctx()
    updated_events: list[str] = []
    ctx.bus.subscribe(Events.PAGE_UPDATED, lambda page_id: updated_events.append(page_id))

    edited: list[tuple[str, str, dict]] = []
    page = MOCK_VIEW_PROPS["pages"][0]
    peek = PeekWindow(
        root,
        ctx,
        page["id"],
        mode=OpenMode.SIDE_PEEK,
        page_data=page,
        properties=MOCK_VIEW_PROPS["properties"],
        on_property_change=lambda pid, prop_id, val: edited.append((pid, prop_id, val)),
    )
    peek.pack(fill="both", expand=True)

    peek.set_mode(OpenMode.CENTER_PEEK)
    assert peek.mode is OpenMode.CENTER_PEEK
    peek.set_mode(OpenMode.FULL_PAGE)
    assert peek.mode is OpenMode.FULL_PAGE

    peek.edit_property("p-hours", {"number": 20})
    assert edited == [(page["id"], "p-hours", {"number": 20})]
    assert page["id"] in updated_events

    editor = BlockEditor(root, ctx, page["id"], initial_blocks=[], persist=False)
    toggle = editor.add_block("toggle", "Chi tiết kỹ thuật")
    p = editor.add_block("paragraph", "")
    editor.update_block_content(p.id, {"text": "[] Hoàn thành unit test"}, immediate=True)
    assert editor.indent_block_into_previous_toggle(p.id) is True

    exported = editor.export_blocks()
    assert len(exported) == 1 and exported[0]["block_type"] == "toggle"
    assert exported[0]["children"][0]["block_type"] == "to_do"
    assert exported[0]["children"][0]["content"]["text"] == "Hoàn thành unit test"
    assert toggle.id


def test_cmp03_schema_popover_blocks_title_delete_and_adds_status(root) -> None:
    ctx = _ctx()
    changes: list[list[dict]] = []
    pop = SchemaPopover(
        root,
        ctx,
        "db-tasks",
        properties=MOCK_VIEW_PROPS["properties"],
        on_changed=lambda props: changes.append(props),
    )

    assert pop.delete_property("p-title", confirm=False) is False
    assert pop.change_property_type("p-title", "text") is False

    pop.new_name_var.set("Tiến độ QA")
    pop.new_type_var.set("status")
    created = pop.add_property()
    assert created is not None
    assert set(created["config"]["groups"]) == {"todo", "in_progress", "complete"}
    assert pop.delete_property(created["id"], confirm=False) is True
    assert len(changes) >= 2


def test_cmp04_filter_popover_and_sort_group_popover(root) -> None:
    props = list(MOCK_VIEW_PROPS["properties"]) + [
        {"id": "p-prio", "name": "Priority", "type": "select", "config": {"options": [{"id": "high", "label": "High"}]}}
    ]
    applied_trees: list[FilterGroup] = []
    fp = FilterPopover(root, props, FilterGroup(), on_apply=applied_trees.append)
    fp.add_rule(property_id="p-status", op="group_is_not", value="complete")
    or_grp = fp.add_group(operator="OR")
    fp.add_rule(or_grp, property_id="p-prio", op="equals", value="high")
    fp.add_rule(or_grp, property_id="p-due", op="on_or_before", value="$TODAY")

    result_tree = fp.apply()
    assert applied_trees[-1] == result_tree
    assert result_tree.operator is BoolOp.AND
    assert FilterGroup.from_json(result_tree.to_json()) == result_tree

    reloaded = FilterPopover(root, props, result_tree, on_apply=lambda _g: None)
    assert reloaded.build_filter_group() == result_tree

    sg_results: list[tuple[tuple[SortRule, ...], GroupConfig | None]] = []
    sg = SortGroupPopover(
        root,
        props,
        sorts=(SortRule("p-due", "asc"), SortRule("p-hours", "desc")),
        group=GroupConfig("p-status", hide_empty_groups=False),
        on_apply=lambda s, g: sg_results.append((s, g)),
    )
    sg.move_sort(1, -1)
    sg.set_group("p-status", hide_empty_groups=True)
    sorts, grp = sg.apply()
    assert [r.property_id for r in sorts] == ["p-hours", "p-due"]
    assert grp == GroupConfig("p-status", hide_empty_groups=True)


def test_cmp05_template_repeat_and_automation_builder(root) -> None:
    ctx = _ctx()

    saved_tpl: list[dict] = []
    modal = TemplateModal(
        root, ctx, "db-tasks", properties=MOCK_VIEW_PROPS["properties"], on_saved=saved_tpl.append
    )
    modal.name_var.set("Họp đồng bộ Sprint")
    modal.is_default_var.set(True)
    modal.block_editor.add_block("to_do", "Rà soát blocker")
    payload = modal.save()
    assert payload is not None and payload["name"] == "Họp đồng bộ Sprint" and payload["is_default"] is True
    assert len(payload["template_blocks"]) == 1

    saved_sched: list[dict] = []
    rep = RepeatDialog(root, on_save=saved_sched.append)
    rep.frequency_var.set("weekly")
    rep.time_var.set("08:30")
    sched = rep.save()
    assert sched is not None and sched["days_of_week"] == ["MON"] and sched["run_time"] == "08:30:00"

    created_rules: list[dict] = []
    ab = AutomationBuilder(root, MOCK_VIEW_PROPS["properties"], on_create=created_rules.append)
    ab.name_var.set("Tự điền Completed At")
    ab.trigger_prop_var.set("Trạng thái (p-status)")
    ab.trigger_op_var.set("group_is_set_to")
    ab.trigger_val_var.set("complete")
    ab.action_prop_var.set("Hạn (p-due)")
    ab.action_val_var.set("$NOW")
    rule = ab.create()
    assert rule is not None and rule["trigger_config"]["property_id"] == "p-status"
    assert rule["actions_config"][0]["value"] == "$NOW"

    ab.action_prop_var.set("Trạng thái (p-status)")
    assert ab._check_loop_warning() is True
    assert "vòng lặp" in ab.warning_label.cget("text")


def test_note_image_attachment_and_reminder(root) -> None:
    ctx = _ctx()
    changes: list[tuple[str, str, dict]] = []
    peek = PeekWindow(
        root,
        ctx,
        "t1",
        page_data={
            "id": "t1",
            "title": "Ghi chú kiểm thử",
            "task_code": "NOTE-1",
            "created_at": "2026-12-19 13:30",
            "values": {},
        },
        properties=MOCK_VIEW_PROPS["properties"],
        on_property_change=lambda pid, prop_id, val: changes.append((pid, prop_id, val)),
    )
    img_blk = peek.block_editor.add_image_block("demo_note.png", caption="Ảnh minh họa")
    assert img_blk is not None
    assert img_blk.block_type == "image"
    assert img_blk.content["path"] == "demo_note.png"

    peek.reminder_var.set("2026-12-20 08:30")
    peek._save_reminder()
    assert changes and changes[-1][2]["start"] == "2026-12-20T08:30:00"
    assert changes[-1][2]["include_time"] is True
