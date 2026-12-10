"""Phiên làm việc GIẢ: nối `ViewCallbacks` vào dữ liệu Mock Props để ứng dụng chạy được khi chưa có Backend.

Chỉ xử lý những gì liên quan tới khung màn hình (VIEW-01): chọn Database, chọn/tạo/đổi tên/sắp xếp View, chọn trục Date.
Khi API-03 xong, `app.py` thay lớp này bằng callback gọi service thật (`ViewService`, `QueryEngine`);
các View không đổi.
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

from ..utils.ids import new_id
from .callbacks import ViewCallbacks
from .events import EventBus, Events
from .mock_props import MOCK_DATABASES, MOCK_PROPS_BY_DATABASE, ViewProps
from .views.board_view import group_property
from .views.value_format import choice_value, option_choices


class MockSession:
    def __init__(self, bus: EventBus, on_render: Callable[[ViewProps], None] | None = None) -> None:
        self.bus = bus
        self.on_render: Callable[[ViewProps], None] = on_render or (lambda _props: None)
        self.databases = [dict(d) for d in MOCK_DATABASES]
        self._props: dict[str, ViewProps] = {k: copy.deepcopy(v) for k, v in MOCK_PROPS_BY_DATABASE.items()}
        self.database_id = self.databases[0]["id"]
        self.callbacks = ViewCallbacks(
            on_view_select=self.select_view,
            on_view_create=self.create_view,
            on_view_rename=self.rename_view,
            on_view_reorder=self.reorder_views,
            on_date_property_pick=self.pick_date_property,
            on_open_filter=lambda: self._todo("Filter (CMP-04)"),
            on_open_sort=lambda: self._todo("Sort (CMP-04)"),
            on_open_group=lambda: self._todo("Group (CMP-04)"),
            on_open_properties=lambda: self._todo("Properties (CMP-03)"),
            on_page_create=self.create_page,
            on_cell_edit=self.edit_cell,
            on_column_resize=self.resize_column,
            on_calculate_change=self.change_calculate,
            on_card_drop=self.move_card,
            on_board_group_by_change=self.change_board_group,
            on_date_range_resize=self.resize_dates,
            on_linked_source_restore=self.restore_source,
            on_subitem_create=self.create_subitem,
            on_dependency_create=self.create_dependency,
        )
        self.trashed_databases = {"db-projects"}  # nguồn mất → khối Linked View hiện nút khôi phục (UC-02.2 E1)
        self.on_dashboard_render: Callable[[list[dict[str, Any]]], None] = lambda _blocks: None

    @property
    def props(self) -> ViewProps:
        return self._props[self.database_id]

    def _render(self) -> None:
        self.on_render(self.props)

    def _todo(self, what: str) -> None:
        self.bus.publish(Events.STATUS_MESSAGE, text=f"{what}: chưa nối Backend (đang dùng Mock Props).")

    def _view(self, view_id: str) -> dict[str, Any] | None:
        return next((v for v in self.props["views"] if v["id"] == view_id), None)

    # ----- Database -----
    def select_database(self, database_id: str) -> None:
        if database_id in self._props:
            self.database_id = database_id
            self._render()

    # ----- View -----
    def select_view(self, view_id: str) -> None:
        view = self._view(view_id)
        if view is None:
            return
        self.props["view"] = dict(view)
        self.bus.publish(Events.VIEW_CHANGED, database_id=self.database_id, view_id=view_id)
        self._render()

    def create_view(self, name: str, layout_type: str) -> None:
        view = {"id": new_id(), "name": name, "layout_type": layout_type, "view_config": {}}
        self.props["views"].append(view)
        self.select_view(view["id"])

    def rename_view(self, view_id: str, name: str) -> None:
        view = self._view(view_id)
        if view is not None:
            view["name"] = name
            if self.props["view"]["id"] == view_id:
                self.props["view"]["name"] = name
            self._render()

    def reorder_views(self, ordered_ids: list[str]) -> None:
        by_id = {v["id"]: v for v in self.props["views"]}
        if set(ordered_ids) == set(by_id):
            self.props["views"] = [by_id[i] for i in ordered_ids]
        self._render()

    def pick_date_property(self, property_id: str) -> None:
        """Chọn trục Date cho View hiện tại; `""` = chưa có cột Date → tạo mới (việc thật của API-03)."""
        props = self.props
        if not property_id:
            property_id = new_id()
            props["properties"].append(
                {"id": property_id, "name": "Ngày", "type": "date", "config": {}, "position": len(props["properties"])}
            )
        view = self._view(props["view"]["id"])
        if view is not None:
            view.setdefault("view_config", {})["date_property_id"] = property_id
            props["view"] = dict(view)
        self._render()

    # ----- bản ghi / bảng (VIEW-02) -----
    def _update_view_config(self, **changes: Any) -> None:
        view = self._view(self.props["view"]["id"])
        if view is not None:
            view.setdefault("view_config", {}).update(changes)
            self.props["view"] = dict(view)

    def create_page(self, initial_values: dict[str, Any]) -> None:
        pages = self.props["pages"]
        prefix = self.props["database"].get("id_prefix", "TASK")
        number = len(pages) + 1
        pages.append({
            "id": new_id(), "title": "Chưa đặt tên", "task_code": f"{prefix}-{number}", "parent_page_id": None,
            "values": dict(initial_values),
        })
        self._render()

    def edit_cell(self, page_id: str, property_id: str, value: dict[str, Any]) -> None:
        page = next((p for p in self.props["pages"] if p["id"] == page_id), None)
        prop = next((p for p in self.props["properties"] if p["id"] == property_id), None)
        if page is None or prop is None:
            return
        if prop["type"] == "title":
            page["title"] = value.get("text", "")
        elif value:
            page["values"][property_id] = value
        else:
            page["values"].pop(property_id, None)
        self._render()

    def resize_column(self, property_id: str, width: int) -> None:
        view = self._view(self.props["view"]["id"])
        entries = list((view or {}).get("view_config", {}).get("properties_visibility") or [])
        for entry in entries:
            if entry["property_id"] == property_id:
                entry["width"] = width
                break
        else:
            entries.append({"property_id": property_id, "visible": True, "width": width})
        self._update_view_config(properties_visibility=entries)

    def change_calculate(self, property_id: str, function: str) -> None:
        view = self._view(self.props["view"]["id"])
        if view is None:
            return
        config = dict(view.get("aggregate_config") or {})
        if function:
            config[property_id] = function
        else:
            config.pop(property_id, None)
        view["aggregate_config"] = config
        self.props["view"] = dict(view)
        self.props.get("totals", {}).pop(property_id, None)  # để View tự tính lại từ dữ liệu
        self._render()

    # ----- Board (VIEW-03) -----
    def change_board_group(self, property_id: str) -> None:
        self._update_view_config(board_group_by_property_id=property_id)
        self._render()

    def move_card(self, page_id: str, group_key: Any, before_page_id: str | None) -> None:
        """Thả thẻ: đổi giá trị thuộc tính chia cột theo cột đích rồi đặt thẻ trước `before_page_id`."""
        props = self.props
        prop = group_property(props)
        page = next((p for p in props["pages"] if p["id"] == page_id), None)
        if prop is None or page is None:
            return
        if group_key is None:
            page["values"].pop(prop["id"], None)
        elif prop["type"] == "person":
            page["values"][prop["id"]] = {"user_id": group_key}
        else:
            field = "group" if prop["type"] == "status" else "id"
            option = next((o for o in option_choices(prop) if o[field] == group_key), None)
            if option is not None:
                page["values"][prop["id"]] = choice_value(prop, option)
        props["pages"].remove(page)
        index = next((i for i, p in enumerate(props["pages"]) if p["id"] == before_page_id), len(props["pages"]))
        props["pages"].insert(index, page)
        self._render()

    # ----- Timeline / Calendar (VIEW-04) -----
    def resize_dates(self, page_id: str, start_iso: str | None, end_iso: str | None) -> None:
        page = next((p for p in self.props["pages"] if p["id"] == page_id), None)
        prop_id = (self.props["view"].get("view_config") or {}).get("date_property_id")
        if page is None or not prop_id:
            return
        value = {"start": start_iso}
        if end_iso and end_iso != start_iso:
            value["end"] = end_iso
        page["values"][prop_id] = value
        self._render()

    # ----- Dashboard / Linked View (VIEW-05) -----
    def dashboard_blocks(self) -> list[dict[str, Any]]:
        """Các khối nhúng của Dashboard mẫu: cùng Database Tasks với bộ lọc khác nhau + một khối mất nguồn."""
        tasks = self._props["db-tasks"]
        projects = self._props["db-projects"]
        me = {"property_id": "p-assignee", "op": "equals", "value": "$ME"}
        due_today = {"property_id": "p-due", "op": "on_or_before", "value": "$TODAY"}

        def block(base: ViewProps, name: str, layout: str, page_ids: list[str] | None, filter_config: dict[str, Any],
                  **view_config: Any) -> dict[str, Any]:
            props = copy.deepcopy(base)
            props["pages"] = [p for p in props["pages"] if page_ids is None or p["id"] in page_ids]
            props["groups"] = []
            props["view"] = {"id": f"linked-{name}", "name": name, "layout_type": layout, "view_config": view_config,
                             "filter_config": filter_config}
            return {"props": props, "source_available": base["database"]["id"] not in self.trashed_databases}

        return [
            block(tasks, "Việc của tôi hôm nay", "list", ["t2", "t2a"],
                  {"operator": "AND", "conditions": [me, due_today]}),
            block(tasks, "Việc quá hạn", "board", ["t1"],
                  {"operator": "AND", "conditions": [{"property_id": "p-due", "op": "before", "value": "$TODAY"}]},
                  board_group_by_property_id="p-status"),
            block(projects, "Dự án đang chạy", "table", None, {"operator": "AND", "conditions": []}),
        ]

    def restore_source(self, database_id: str) -> None:
        self.trashed_databases.discard(database_id)
        self.bus.publish(Events.STATUS_MESSAGE, text="Đã khôi phục Database gốc (Mock Props).")
        self.on_dashboard_render(self.dashboard_blocks())

    # ----- Sub-items / Dependencies (VIEW-06) -----
    def create_subitem(self, parent_page_id: str) -> None:
        self.create_page({})
        child = self.props["pages"][-1]
        child["parent_page_id"] = parent_page_id
        child["title"] = "Việc con mới"
        self._render()

    def create_dependency(self, blocking_id: str, blocked_id: str) -> None:
        """Giả lập Backend: từ chối nối vòng lặp (UC-04.2 E1) bằng thông báo, ngược lại thêm mũi tên."""
        edges = [(d["blocking_page_id"], d["blocked_page_id"]) for d in self.props["dependencies"]]
        if self._reaches(edges, blocked_id, blocking_id):
            self.bus.publish(
                Events.STATUS_MESSAGE, text="Không thể nối: liên kết này tạo vòng lặp phụ thuộc."
            )
            return
        self.props["dependencies"].append({"blocking_page_id": blocking_id, "blocked_page_id": blocked_id})
        self._render()

    @staticmethod
    def _reaches(edges: list[tuple[str, str]], start: str, goal: str) -> bool:
        seen, stack = set(), [start]
        while stack:
            node = stack.pop()
            if node == goal:
                return True
            if node not in seen:
                seen.add(node)
                stack.extend(b for a, b in edges if a == node)
        return False
