"""Phiên làm việc GIẢ: nối `ViewCallbacks` vào dữ liệu Mock Props để ứng dụng chạy được khi chưa có Backend."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

from ..models import AggregateFn, FilterGroup, GroupConfig, Page, PageWithValues, PropertyDefinition, SortRule
from ..services.filter_engine import FilterEngine
from ..services.query_engine import _apply_sorts, _build_groups, _compute_aggregates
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
            on_view_delete=self.delete_view,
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
            on_page_drop_group=self.drop_page_into_group,
            on_card_drop=self.move_card,
            on_board_group_by_change=self.change_board_group,
            on_date_range_resize=self.resize_dates,
            on_linked_source_restore=self.restore_source,
            on_subitem_create=self.create_subitem,
            on_dependency_create=self.create_dependency,
        )
        self.trashed_databases = {"db-projects"}
        self.on_dashboard_render: Callable[[list[dict[str, Any]]], None] = lambda _blocks: None
        self._raw_pages: dict[str, list[dict[str, Any]]] = {
            k: copy.deepcopy(v["pages"]) for k, v in self._props.items()
        }
        self._filter_engine = FilterEngine()
        self.search_query: str = ""

    def set_search_query(self, query: str) -> None:
        self.search_query = query
        self._recompute_mock_view()
        self._render()

    def delete_page(self, page_id: str) -> None:
        self.props["pages"] = [p for p in self.props["pages"] if p["id"] != page_id]
        self._raw_pages[self.database_id] = [
            p for p in self._raw_pages.get(self.database_id, []) if p["id"] != page_id
        ]
        self._recompute_mock_view()
        self.bus.publish(Events.STATUS_MESSAGE, text="Đã xoá bản ghi (Mock).")
        self._render()

    def drop_page_into_group(self, page_id: str, group_key: Any) -> None:
        group_cfg = self.props["view"].get("group_config") or {}
        prop_id = group_cfg.get("property_id")
        prop = next((p for p in self.props["properties"] if p["id"] == prop_id), None)
        if prop is None:
            return
        if group_key is None:
            self.edit_cell(page_id, prop["id"], {})
        elif prop["type"] == "person":
            self.edit_cell(page_id, prop["id"], {"user_id": group_key})
        elif prop["type"] in ("status", "select"):
            opt = next((o for o in option_choices(prop) if o["id"] == group_key or o.get("group") == group_key), None)
            if opt is not None:
                self.edit_cell(page_id, prop["id"], choice_value(prop, opt))
        self._recompute_mock_view()
        self._render()

    @property
    def props(self) -> ViewProps:
        return self._props[self.database_id]

    def apply_filter(self, tree: FilterGroup) -> None:
        view = self._view(self.props["view"]["id"])
        cfg = tree.to_json() if tree.conditions else None
        if view is not None:
            view["filter_config"] = cfg
            self.props["view"] = dict(view)
        self._recompute_mock_view()
        self.bus.publish(Events.VIEW_CONFIG_CHANGED, view_id=self.props["view"]["id"])
        self._render()

    def apply_sort_group(self, sorts: tuple[SortRule, ...], group: GroupConfig | None) -> None:
        view = self._view(self.props["view"]["id"])
        sort_cfg = [s.to_json() for s in sorts] if sorts else None
        group_cfg = (
            {"property_id": group.property_id, "hide_empty_groups": group.hide_empty_groups}
            if group is not None
            else None
        )
        if view is not None:
            view["sort_config"] = sort_cfg
            view["group_config"] = group_cfg
            self.props["view"] = dict(view)
        self._recompute_mock_view()
        self.bus.publish(Events.VIEW_CONFIG_CHANGED, view_id=self.props["view"]["id"])
        self._render()

    def apply_schema_properties(self, properties: list[dict[str, Any]]) -> None:
        self.props["properties"] = [dict(p) for p in properties]
        self._render()

    def _recompute_mock_view(self) -> None:
        props = self.props
        view = props["view"]
        raw = self._raw_pages.setdefault(self.database_id, list(props["pages"]))
        defs = {
            p["id"]: PropertyDefinition(
                id=p["id"],
                database_id=self.database_id,
                name=p["name"],
                slug=p["id"],
                type=p["type"],
                config=dict(p.get("config") or {}),
                position=p.get("position", 0),
            )
            for p in props["properties"]
        }
        items = [
            PageWithValues(
                page=Page(
                    id=p["id"],
                    workspace_id="mock",
                    database_id=self.database_id,
                    parent_page_id=p.get("parent_page_id"),
                    title=p.get("title", ""),
                    task_code=p.get("task_code"),
                    created_by="u-me",
                ),
                values=dict(p.get("values") or {}),
            )
            for p in raw
        ]
        tree = FilterGroup.from_json(view.get("filter_config"))
        if tree.conditions:
            items = [
                it
                for it in items
                if self._filter_engine.matches_page(tree, it, defs, props.get("current_user_id"))
            ]
        q = self.search_query.strip().lower()
        if q:
            def _matches(it: PageWithValues) -> bool:
                if q in (it.page.title or "").lower() or q in (it.page.task_code or "").lower():
                    return True
                for val in it.values.values():
                    if not isinstance(val, dict):
                        continue
                    for key in ("text", "label", "start", "end"):
                        if val.get(key) and q in str(val[key]).lower():
                            return True
                    for lst_key in ("labels", "option_ids"):
                        raw_lst = val.get(lst_key)
                        if isinstance(raw_lst, list) and any(q in str(x).lower() for x in raw_lst):
                            return True
                return False

            items = [it for it in items if _matches(it)]
        sorts = tuple(SortRule(s["property_id"], s.get("direction", "asc")) for s in (view.get("sort_config") or []))
        items = _apply_sorts(items, sorts, defs)
        by_id = {p["id"]: p for p in raw}
        props["pages"] = [by_id[it.page.id] for it in items if it.page.id in by_id]

        agg_cfg = {pid: AggregateFn(fn) for pid, fn in (view.get("aggregate_config") or {}).items()}
        props["totals"] = _compute_aggregates(items, agg_cfg, defs)

        grp_raw = view.get("group_config")
        if grp_raw:
            grp_cfg = GroupConfig(grp_raw["property_id"], bool(grp_raw.get("hide_empty_groups")))
            groups = _build_groups(items, grp_cfg, defs, agg_cfg)
            props["groups"] = [
                {"key": g.key, "label": g.label, "page_ids": [p.page.id for p in g.pages], "aggregates": g.aggregates}
                for g in groups
            ]
        else:
            props["groups"] = []

    def _render(self) -> None:
        self.on_render(self.props)

    def _todo(self, what: str) -> None:
        self.bus.publish(Events.STATUS_MESSAGE, text=f"{what}: chưa nối Backend (đang dùng Mock Props).")

    def _view(self, view_id: str) -> dict[str, Any] | None:
        return next((v for v in self.props["views"] if v["id"] == view_id), None)

    def select_database(self, database_id: str) -> None:
        if database_id in self._props:
            self.database_id = database_id
            self._render()

    def delete_database(self, database_id: str) -> None:
        if len(self.databases) <= 1:
            return
        self.databases = [d for d in self.databases if d["id"] != database_id]
        self._props.pop(database_id, None)
        if self.database_id == database_id and self.databases:
            self.database_id = self.databases[0]["id"]
        self.bus.publish(Events.STATUS_MESSAGE, text="Đã xoá sổ ghi chú (cục bộ).")
        self._render()

    def delete_view(self, view_id: str) -> None:
        views = self.props["views"]
        if len(views) <= 1:
            return
        self.props["views"] = [v for v in views if v["id"] != view_id]
        if self.props["view"]["id"] == view_id:
            self.props["view"] = dict(self.props["views"][0])
        self.bus.publish(Events.STATUS_MESSAGE, text="Đã xoá góc nhìn.")
        self._render()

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
        """Chọn trục Date cho View hiện tại; `""` = chưa có cột Date → tạo mới (việc thật của )."""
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

    def _update_view_config(self, **changes: Any) -> None:
        view = self._view(self.props["view"]["id"])
        if view is not None:
            view.setdefault("view_config", {}).update(changes)
            self.props["view"] = dict(view)

    def create_page(self, initial_values: dict[str, Any]) -> None:
        pages = self.props["pages"]
        prefix = self.props["database"].get("id_prefix", "TASK")
        number = len(self._raw_pages.get(self.database_id, pages)) + 1
        new_page = {
            "id": new_id(), "title": "Chưa đặt tên", "task_code": f"{prefix}-{number}", "parent_page_id": None,
            "values": dict(initial_values),
        }
        pages.append(new_page)
        self._raw_pages.setdefault(self.database_id, []).append(new_page)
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
        for raw_page in self._raw_pages.get(self.database_id, []):
            if raw_page["id"] == page_id and raw_page is not page:
                raw_page["title"] = page["title"]
                raw_page["values"] = dict(page["values"])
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
        self.props.get("totals", {}).pop(property_id, None)
        self._render()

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

    def create_subitem(self, parent_page_id: str) -> None:
        self.create_page({})
        child = self.props["pages"][-1]
        child["parent_page_id"] = parent_page_id
        child["title"] = "Việc con mới"
        self._render()

    def create_dependency(self, blocking_id: str, blocked_id: str) -> None:
        """Giả lập Backend: từ chối nối vòng lặp bằng thông báo, ngược lại thêm mũi tên."""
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
