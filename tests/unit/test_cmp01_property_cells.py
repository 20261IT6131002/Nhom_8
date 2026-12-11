"""Unit & GUI tests cho CMP-01 (PropertyCell và các lớp con)."""

from __future__ import annotations

import os
import tkinter as tk
from typing import Any

import pytest


def _new_tk_root() -> tk.Tk:
    if os.name != "nt" and not os.environ.get("DISPLAY"):
        pytest.skip("Không có màn hình để chạy Tk")
    try:
        root = tk.Tk()
        root.withdraw()
        return root
    except tk.TclError as exc:  # pragma: no cover
        pytest.skip(f"Tk không khả dụng: {exc}")


def test_cmp01_pure_helpers():
    from task_workspace.ui.components.property_cells import (
        _normalize_date_input,
        format_date_display,
        resolve_option_color,
    )

    assert resolve_option_color("blue") == "#D3E5EF"
    assert resolve_option_color("unknown_color") == "#E3E2E0"
    assert format_date_display({"start": "2026-12-02", "end": "2026-12-05", "include_time": False}) == (
        "2026-12-02 → 2026-12-05"
    )
    assert format_date_display({"start": "2026-12-02T08:30:00", "include_time": True}) == "2026-12-02 08:30"
    assert _normalize_date_input("2026-12-02", "08:30", True) == "2026-12-02T08:30:00"
    with pytest.raises(ValueError):
        _normalize_date_input("2026-13-40", "08:30", False)


@pytest.mark.gui
def test_cmp01_create_cell_all_types_and_events():
    from task_workspace.ui.components.property_cells import (
        CheckboxCell,
        DateCell,
        IdCell,
        MultiSelectCell,
        NumberCell,
        PersonCell,
        PropertyCell,
        RollupCell,
        SelectCell,
        StatusCell,
        TitleCell,
        create_cell,
    )

    root = _new_tk_root()
    try:
        status_def = {
            "id": "p-status",
            "name": "Status",
            "type": "status",
            "config": {
                "groups": {
                    "todo": [{"id": "st_todo", "label": "Chưa làm", "color": "default"}],
                    "in_progress": [{"id": "st_doing", "label": "Đang làm", "color": "blue"}],
                    "complete": [{"id": "st_done", "label": "Hoàn thành", "color": "green"}],
                }
            },
        }
        select_def = {
            "id": "p-pri",
            "name": "Priority",
            "type": "select",
            "config": {"options": [{"id": "pri_high", "label": "High", "color": "orange"}]},
        }
        multi_def = {
            "id": "p-tags",
            "name": "Tags",
            "type": "multi_select",
            "config": {"options": [{"id": "t1", "label": "Backend", "color": "blue"}]},
        }
        date_def = {"id": "p-due", "name": "Due Date", "type": "date", "config": {"allow_end_date": True}}
        person_def = {"id": "p-person", "name": "Assignee", "type": "person", "config": {}}
        num_def = {"id": "p-num", "name": "Hours", "type": "number", "config": {}}
        chk_def = {"id": "p-chk", "name": "QA", "type": "checkbox", "config": {}}
        id_def = {"id": "p-id", "name": "ID", "type": "id", "config": {"prefix": "TASK"}}
        rollup_bar_def = {"id": "p-bar", "name": "Progress", "type": "rollup", "config": {"display": "bar"}}
        rollup_ring_def = {"id": "p-ring", "name": "Ring", "type": "rollup", "config": {"display": "ring"}}
        title_def = {"id": "p-title", "name": "Title", "type": "title", "config": {}}
        weird_def = {"id": "p-weird", "name": "Weird", "type": "unknown_future_type", "config": {}}

        events: list[dict[str, Any]] = []
        s_cell = create_cell(
            root, status_def, {"option_id": "st_todo", "label": "Chưa làm", "group": "todo"}, events.append
        )
        assert isinstance(s_cell, StatusCell)
        s_cell.select_option("st_doing")
        assert events == [{"option_id": "st_doing", "label": "Đang làm", "group": "in_progress"}]

        ro_events: list[dict[str, Any]] = []
        ro_cell = create_cell(root, status_def, None, ro_events.append, readonly=True)
        ro_cell.select_option("st_doing")
        assert ro_events == []

        sel_events: list[dict[str, Any]] = []
        sel_cell = create_cell(root, select_def, None, sel_events.append)
        assert isinstance(sel_cell, SelectCell)
        sel_cell.select_option("pri_high")
        assert sel_events == [{"option_id": "pri_high", "label": "High"}]

        ms_events: list[dict[str, Any]] = []
        ms_cell = create_cell(root, multi_def, None, ms_events.append)
        assert isinstance(ms_cell, MultiSelectCell)
        ms_cell.set_selected_ids(["t1"])
        assert ms_events == [{"option_ids": ["t1"]}]

        dt_events: list[dict[str, Any]] = []
        dt_cell = create_cell(root, date_def, None, dt_events.append)
        assert isinstance(dt_cell, DateCell)
        dt_cell.set_date_range("2026-12-02", "2026-12-05", include_time=False)
        assert dt_events == [{"start": "2026-12-02", "end": "2026-12-05", "include_time": False}]

        p_events: list[dict[str, Any]] = []
        p_cell = create_cell(root, person_def, None, p_events.append, current_user_id="u-me")
        assert isinstance(p_cell, PersonCell)
        p_cell.select_user("u-me")
        assert p_events == [{"user_id": "u-me"}]

        n_events: list[dict[str, Any]] = []
        n_cell = create_cell(root, num_def, None, n_events.append)
        assert isinstance(n_cell, NumberCell)
        assert n_cell.set_number("16") is True
        assert n_cell.set_number("abc") is False
        assert n_events == [{"number": 16}]

        c_events: list[dict[str, Any]] = []
        c_cell = create_cell(root, chk_def, {"checked": False}, c_events.append)
        assert isinstance(c_cell, CheckboxCell)
        c_cell.toggle()
        assert c_events == [{"checked": True}]

        id_cell = create_cell(root, id_def, {"text": "TASK-7"})
        assert isinstance(id_cell, IdCell) and id_cell.readonly is True
        assert isinstance(create_cell(root, title_def, {"text": "Hello"}), TitleCell)
        assert isinstance(create_cell(root, rollup_bar_def, {"number": 60}), RollupCell)
        assert isinstance(create_cell(root, rollup_ring_def, {"number": 80}), RollupCell)
        unknown_cell = create_cell(root, weird_def, {"text": "Safe"})
        assert isinstance(unknown_cell, PropertyCell)
    finally:
        root.destroy()
