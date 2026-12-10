"""Hàm thuần của View (không cần Tk): định dạng giá trị, cột hiển thị, hàm Calculate."""

from __future__ import annotations

import pytest

from task_workspace.ui.mock_props import MOCK_VIEW_PROPS
from task_workspace.ui.views import value_format as vf

PROPS = {p["type"]: p for p in MOCK_VIEW_PROPS["properties"]}


def test_display_text_by_type():
    status = {"option_id": "x", "label": "Đang làm", "group": "in_progress"}
    assert vf.display_text(PROPS["status"], status) == "Đang làm"
    assert vf.display_text(PROPS["number"], {"number": 16}) == "16"
    assert vf.display_text(PROPS["number"], {"number": 2.5}) == "2.5"
    assert vf.display_text(PROPS["date"], {"start": "2026-12-02", "end": "2026-12-05"}) == "02/12/2026 → 05/12/2026"
    assert vf.display_text(PROPS["date"], {"start": "2026-12-02"}) == "02/12/2026"
    assert vf.display_text(PROPS["title"], None) == ""
    assert vf.display_text({"type": "checkbox"}, {"checked": True}) == "☑"


def test_page_value_reads_title_from_page():
    page = MOCK_VIEW_PROPS["pages"][0]
    assert vf.page_value(page, PROPS["title"]) == {"text": "Thiết kế schema"}
    assert vf.page_value(page, PROPS["number"]) == {"number": 16}


def test_option_choices_status_keeps_three_groups_in_order():
    groups = [o["group"] for o in vf.option_choices(PROPS["status"])]
    assert groups == ["todo", "in_progress", "complete"]
    option = vf.option_choices(PROPS["status"])[1]
    expected = {"option_id": "st_doing", "label": "Đang làm", "group": "in_progress"}
    assert vf.choice_value(PROPS["status"], option) == expected


def test_visible_columns_respect_visibility_and_width_and_keep_title():
    props = {
        "properties": MOCK_VIEW_PROPS["properties"],
        "view": {"view_config": {"properties_visibility": [
            {"property_id": "p-title", "visible": False, "width": 300},
            {"property_id": "p-status", "visible": False},
            {"property_id": "p-hours", "visible": True, "width": 90},
        ]}},
    }
    columns = vf.visible_columns(props)
    assert [(p["id"], w) for p, w in columns] == [("p-title", 300), ("p-due", 190), ("p-hours", 90)]


@pytest.mark.parametrize(
    ("function", "expected"),
    [
        ("count_all", "4"),
        ("count_values", "3"),
        ("percent_empty", "25%"),
        ("percent_not_empty", "75%"),
        ("sum", "48"),
        ("average", "16"),
        ("min", "8"),
        ("max", "24"),
    ],
)
def test_calculate_number_column(function, expected):
    values = [{"number": 16}, {"number": 24}, {"number": 8}, None]
    assert vf.calculate(PROPS["number"], values, function) == expected


def test_calculate_date_range_and_empty_inputs():
    values = [{"start": "2026-12-02", "end": "2026-12-05"}, {"start": "2026-12-10"}, None]
    assert vf.calculate(PROPS["date"], values, "date_range") == "02/12/2026 → 10/12/2026"
    assert vf.calculate(PROPS["number"], [], "sum") == ""
    assert vf.calculate(PROPS["number"], [], "percent_empty") == "0%"


def test_available_functions_depend_on_type():
    assert "sum" in vf.available_functions(PROPS["number"])
    assert "sum" not in vf.available_functions(PROPS["status"])
    assert "date_range" in vf.available_functions(PROPS["date"])
    assert "date_range" not in vf.available_functions(PROPS["number"])
    assert vf.available_functions(PROPS["title"])[:2] == ["count_all", "count_values"]
