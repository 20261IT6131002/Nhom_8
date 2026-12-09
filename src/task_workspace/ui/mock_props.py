"""Mock Props cố định cho TV-02/TV-03 làm việc độc lập với Backend.

Cấu trúc `ViewProps` là HỢP ĐỒNG: Controller (TV-04) sẽ trả đúng dạng này ở `QueryEngine.run_view`.
Chạy thử một View: `view.render(MOCK_VIEW_PROPS)`; các View kiểm thử bằng dữ liệu này, không cần MySQL.
"""

from __future__ import annotations

from typing import Any, TypedDict


class ViewProps(TypedDict, total=False):
    database: dict[str, Any]  # id, name, id_prefix, sub_items_enabled, dependencies_enabled, dependency_shift_mode
    properties: list[dict[str, Any]]  # id, name, type, config, position  (theo thứ tự hiển thị)
    view: dict[str, Any]  # id, name, layout_type, view_config, filter/sort/group/aggregate_config
    views: list[dict[str, Any]]  # các tab của Database: id, name, layout_type
    groups: list[dict[str, Any]]  # key, label, page_ids, aggregates — rỗng nếu View không Group
    pages: list[dict[str, Any]]  # id, title, task_code, parent_page_id, values{property_id: value_json}
    dependencies: list[dict[str, str]]  # blocking_page_id, blocked_page_id
    totals: dict[str, Any]  # property_id -> kết quả hàm chân cột toàn bảng
    current_user_id: str


_STATUS = {
    "groups": {
        "todo": [{"id": "st_todo", "label": "Chưa làm", "color": "default"}],
        "in_progress": [{"id": "st_doing", "label": "Đang làm", "color": "blue"}],
        "complete": [{"id": "st_done", "label": "Hoàn thành", "color": "green"}],
    }
}

MOCK_VIEW_PROPS: ViewProps = {
    "database": {
        "id": "db-tasks",
        "name": "Tasks",
        "id_prefix": "TASK",
        "sub_items_enabled": True,
        "dependencies_enabled": True,
        "dependency_shift_mode": "shift_only_overlap",
    },
    "properties": [
        {"id": "p-title", "name": "Tên", "type": "title", "config": {}, "position": 0},
        {"id": "p-status", "name": "Trạng thái", "type": "status", "config": _STATUS, "position": 1},
        {"id": "p-due", "name": "Hạn", "type": "date", "config": {"include_time": False}, "position": 2},
        {"id": "p-hours", "name": "Giờ ước tính", "type": "number", "config": {}, "position": 3},
    ],
    "views": [
        {"id": "v-table", "name": "Bảng", "layout_type": "table", "view_config": {}},
        {"id": "v-board", "name": "Kanban", "layout_type": "board",
         "view_config": {"board_group_by_property_id": "p-status"}},
        {"id": "v-timeline", "name": "Timeline", "layout_type": "timeline",
         "view_config": {"date_property_id": "p-due", "timeline_scale": "week"}},
        {"id": "v-calendar", "name": "Lịch", "layout_type": "calendar",
         "view_config": {"date_property_id": "p-due", "calendar_mode": "month"}},
        {"id": "v-list", "name": "Danh sách", "layout_type": "list", "view_config": {}},
    ],
    "view": {"id": "v-table", "name": "Bảng", "layout_type": "table", "view_config": {}},
    "groups": [],
    "pages": [
        {
            "id": "t1", "title": "Thiết kế schema", "task_code": "TASK-1", "parent_page_id": None,
            "values": {
                "p-status": {"option_id": "st_done", "label": "Hoàn thành", "group": "complete"},
                "p-due": {"start": "2026-12-02", "end": "2026-12-05"},
                "p-hours": {"number": 16},
            },
        },
        {
            "id": "t2", "title": "Dựng Board View", "task_code": "TASK-2", "parent_page_id": None,
            "values": {
                "p-status": {"option_id": "st_doing", "label": "Đang làm", "group": "in_progress"},
                "p-due": {"start": "2026-12-06", "end": "2026-12-12"},
                "p-hours": {"number": 24},
            },
        },
        {
            "id": "t2a", "title": "Kéo thả thẻ", "task_code": "TASK-3", "parent_page_id": "t2",
            "values": {
                "p-status": {"option_id": "st_todo", "label": "Chưa làm", "group": "todo"},
                "p-due": {"start": "2026-12-10", "end": "2026-12-12"},
                "p-hours": {"number": 8},
            },
        },
    ],
    "dependencies": [{"blocking_page_id": "t1", "blocked_page_id": "t2"}],
    "totals": {"p-hours": 48},
    "current_user_id": "u-me",
}


# Danh sách Database ở cột trái (mock) — `MockSession` đổi props theo id này.
MOCK_DATABASES: list[dict[str, str]] = [
    {"id": "db-tasks", "name": "Tasks"},
    {"id": "db-projects", "name": "Projects"},
]

MOCK_PROJECTS_PROPS: ViewProps = {
    "database": {
        "id": "db-projects", "name": "Projects", "id_prefix": "PRJ",
        "sub_items_enabled": False, "dependencies_enabled": False, "dependency_shift_mode": "shift_only_overlap",
    },
    "properties": [
        {"id": "pp-title", "name": "Tên dự án", "type": "title", "config": {}, "position": 0},
        {"id": "pp-status", "name": "Trạng thái", "type": "status", "config": _STATUS, "position": 1},
    ],
    "views": [
        {"id": "pv-table", "name": "Bảng", "layout_type": "table", "view_config": {}},
        {"id": "pv-board", "name": "Kanban", "layout_type": "board",
         "view_config": {"board_group_by_property_id": "pp-status"}},
    ],
    "view": {"id": "pv-table", "name": "Bảng", "layout_type": "table", "view_config": {}},
    "groups": [],
    "pages": [
        {"id": "pj1", "title": "Task Workspace", "task_code": "PRJ-1", "parent_page_id": None,
         "values": {"pp-status": {"option_id": "st_doing", "label": "Đang làm", "group": "in_progress"}}},
        {"id": "pj2", "title": "Báo cáo cuối kỳ", "task_code": "PRJ-2", "parent_page_id": None,
         "values": {"pp-status": {"option_id": "st_todo", "label": "Chưa làm", "group": "todo"}}},
    ],
    "dependencies": [],
    "totals": {},
    "current_user_id": "u-me",
}

MOCK_PROPS_BY_DATABASE: dict[str, ViewProps] = {"db-tasks": MOCK_VIEW_PROPS, "db-projects": MOCK_PROJECTS_PROPS}
