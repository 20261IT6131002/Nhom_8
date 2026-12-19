"""Phiên làm việc THẬT nối `ViewCallbacks` xuống MySQL qua `Container` ( + )."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime
from typing import Any

from ..bootstrap import Container
from ..exceptions import TaskWorkspaceError
from ..models import (
    DatabaseAutomation,
    DatabaseDef,
    DatabaseTemplate,
    DatabaseView,
    FilterGroup,
    GroupConfig,
    LayoutType,
    PropertyDefinition,
    PropertyType,
    RecurringSchedule,
    SortRule,
    User,
)
from ..services.recurring_worker import compute_next_run
from ..utils.ids import new_id
from .callbacks import ViewCallbacks
from .events import EventBus, Events
from .mock_props import ViewProps
from .views.board_view import group_property
from .views.value_format import choice_value, option_choices

logger = logging.getLogger(__name__)


class LiveSession:
    """Nối giao diện Tkinter với tầng Service/Repository/MySQL thật."""

    def __init__(
        self,
        services: Container,
        bus: EventBus,
        on_render: Callable[[ViewProps], None] | None = None,
    ) -> None:
        self.services = services
        self.bus = bus
        self.on_render: Callable[[ViewProps], None] = on_render or (lambda _props: None)
        self.on_dashboard_render: Callable[[list[dict[str, Any]]], None] = lambda _blocks: None

        self._users_by_id: dict[str, dict[str, Any]] = {}
        self._bootstrap_user()
        self._ensure_personal_notes_notebook()
        db_defs = self._load_databases()
        if not db_defs:
            raise TaskWorkspaceError("CSDL chưa có sổ ghi chú nào (hãy nạp database/02_seed_data_mysql.sql).")

        self.databases: list[dict[str, str]] = [
            {"id": d.id, "name": d.name, "icon": d.icon or "📝"} for d in db_defs
        ]
        self.database_id = db_defs[0].id
        self.current_view_id: str | None = None
        self.search_query: str = ""
        self._props_cache: ViewProps = {}
        self.callbacks = ViewCallbacks(
            on_view_select=self.select_view,
            on_view_create=self.create_view,
            on_view_rename=self.rename_view,
            on_view_delete=self.delete_view,
            on_view_reorder=self.reorder_views,
            on_date_property_pick=self.pick_date_property,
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
        self.refresh(emit=False)

    def _bootstrap_user(self) -> None:
        all_users = self.services.db.fetch_all("SELECT * FROM `users` WHERE `is_active` = 1 ORDER BY `created_at` ASC")
        self._users_by_id = {u["id"]: u for u in all_users}
        uid = self.services.config.current_user_id
        row = self._users_by_id.get(uid) if uid else None
        if row is None and all_users:
            row = all_users[0]
        if row is not None:
            self.services.session.start(User.from_row(row))

    def _ensure_personal_notes_notebook(self) -> None:
        """Đảm bảo luôn có sổ mặc định 'Ghi chú cá nhân' với Chủ đề, Mức độ ưu tiên, Lời nhắc và Ngày tạo."""
        try:
            existing = self.services.db.fetch_one(
                "SELECT id FROM `databases` WHERE `name` = %s AND `is_deleted` = 0 LIMIT 1",
                ("Ghi chú cá nhân",),
            )
            if existing is not None:
                return
            ws_row = self.services.db.fetch_one("SELECT id FROM `workspaces` ORDER BY created_at ASC LIMIT 1")
            if ws_row is None:
                return
            nb = self.services.databases.create_database(
                ws_row["id"], "Ghi chú cá nhân", id_prefix="NOTE"
            )
            self.services.db.execute(
                "UPDATE `databases` SET `icon` = %s WHERE `id` = %s",
                ("📝", nb.id),
            )
            topic_prop = self.services.schema.add_property(
                nb.id,
                "Chủ đề",
                PropertyType.SELECT,
                config={
                    "options": [
                        {"id": "topic_study", "label": "Học tập", "color": "blue"},
                        {"id": "topic_work", "label": "Công việc", "color": "purple"},
                        {"id": "topic_personal", "label": "Cá nhân", "color": "green"},
                        {"id": "topic_idea", "label": "Ý tưởng", "color": "yellow"},
                    ]
                },
            )
            prio_prop = self.services.schema.add_property(
                nb.id,
                "Mức độ ưu tiên",
                PropertyType.SELECT,
                config={
                    "options": [
                        {"id": "prio_high", "label": "Cao", "color": "red"},
                        {"id": "prio_med", "label": "Trung bình", "color": "orange"},
                        {"id": "prio_low", "label": "Thấp", "color": "gray"},
                    ]
                },
            )
            status_prop = self.services.schema.add_property(
                nb.id,
                "Trạng thái",
                PropertyType.STATUS,
                config={
                    "groups": {
                        "todo": [{"id": "st_new", "label": "Mới tạo", "color": "gray"}],
                        "in_progress": [{"id": "st_doing", "label": "Đang theo dõi", "color": "blue"}],
                        "complete": [{"id": "st_done", "label": "Đã xong", "color": "green"}],
                    }
                },
            )
            rem_prop = self.services.schema.add_property(nb.id, "Lời nhắc", PropertyType.DATE)
            self.services.schema.add_property(nb.id, "Ngày tạo", PropertyType.CREATED_TIME)

            self.services.views.create_view(nb.id, "Bảng ghi chú", LayoutType.TABLE)
            board_v = self.services.views.create_view(nb.id, "Theo trạng thái", LayoutType.BOARD)
            self.services.views.update_view_config(
                board_v.id, view_config={"board_group_by_property_id": status_prop.id}
            )
            cal_v = self.services.views.create_view(nb.id, "Lịch nhắc", LayoutType.CALENDAR)
            self.services.views.update_view_config(
                cal_v.id, view_config={"date_property_id": rem_prop.id}
            )
            self.services.views.create_view(nb.id, "Danh sách", LayoutType.LIST)

            self.services.pages.create_page(
                nb.id,
                "Ghi chú ôn tập Python nâng cao",
                values={
                    topic_prop.id: {"option_id": "topic_study", "label": "Học tập"},
                    prio_prop.id: {"option_id": "prio_high", "label": "Cao"},
                    status_prop.id: {"option_id": "st_doing", "label": "Đang theo dõi", "group": "in_progress"},
                    rem_prop.id: {"start": "2026-12-20T09:00:00", "include_time": True},
                },
            )
            self.services.pages.create_page(
                nb.id,
                "Ý tưởng cải thiện giao diện sổ ghi chú",
                values={
                    topic_prop.id: {"option_id": "topic_idea", "label": "Ý tưởng"},
                    prio_prop.id: {"option_id": "prio_med", "label": "Trung bình"},
                    status_prop.id: {"option_id": "st_new", "label": "Mới tạo", "group": "todo"},
                },
            )
        except Exception:
            logger.debug("Không thể tự tạo sổ 'Ghi chú cá nhân'", exc_info=True)

    def _load_databases(self) -> list[DatabaseDef]:
        rows = self.services.db.fetch_all("SELECT * FROM `databases` WHERE `is_deleted` = 0 ORDER BY `created_at` ASC")
        dbs = [DatabaseDef.from_row(r) for r in rows]
        dbs.sort(key=lambda d: (0 if d.name == "Ghi chú cá nhân" else 1))
        return dbs

    def reload_databases(self) -> list[dict[str, str]]:
        db_defs = self._load_databases()
        self.databases = [{"id": d.id, "name": d.name, "icon": d.icon or "📝"} for d in db_defs]
        return self.databases

    @property
    def props(self) -> ViewProps:
        return self._props_cache

    def _view_to_dict(self, v: DatabaseView) -> dict[str, Any]:
        return {
            "id": v.id,
            "name": v.name,
            "layout_type": v.layout_type,
            "view_config": dict(v.view_config or {}),
            "filter_config": v.filter_config,
            "sort_config": v.sort_config,
            "group_config": v.group_config,
            "aggregate_config": v.aggregate_config,
        }

    def _enrich_values(
        self,
        page_id: str,
        raw_values: dict[str, dict[str, Any]],
        defs: list[PropertyDefinition],
        rel_labels_by_page: dict[tuple[str, str], list[str]],
    ) -> dict[str, dict[str, Any]]:
        enriched: dict[str, dict[str, Any]] = {k: dict(v) for k, v in raw_values.items()}
        for d in defs:
            val = enriched.get(d.id)
            if d.type == PropertyType.PERSON.value and val:
                uid = val.get("user_id") or ((val.get("user_ids") or [None])[0])
                if uid and uid in self._users_by_id:
                    val["name"] = self._users_by_id[uid]["full_name"]
            elif d.type == PropertyType.MULTI_SELECT.value and val:
                opt_map = {o["id"]: o["label"] for o in (d.config.get("options") or [])}
                val["labels"] = [opt_map.get(oid, oid) for oid in (val.get("option_ids") or [])]
            elif d.type == PropertyType.RELATION.value:
                titles = rel_labels_by_page.get((page_id, d.id), [])
                if titles:
                    summary = ", ".join(titles[:2])
                    if len(titles) > 2:
                        summary += f" (+{len(titles) - 2})"
                    enriched[d.id] = {"label": summary, "titles": titles}
            elif d.type == PropertyType.ROLLUP.value and not val:
                try:
                    computed = self.services.rollups.compute(d.id, page_id)
                    if computed:
                        enriched[d.id] = computed
                except Exception:
                    logger.debug("Không tính được Rollup %s cho %s", d.id, page_id)
        return enriched

    def _load_relation_labels(
        self, page_ids: list[str], defs: list[PropertyDefinition]
    ) -> dict[tuple[str, str], list[str]]:
        rel_defs = [d for d in defs if d.type == PropertyType.RELATION.value]
        if not rel_defs or not page_ids:
            return {}
        out: dict[tuple[str, str], list[str]] = {}
        placeholders = ", ".join(["%s"] * len(page_ids))

        fwd_rows = self.services.db.fetch_all(
            f"""
            SELECT pr.source_page_id, pr.relation_property_id, p.title, p.task_code
              FROM `page_relations` pr
              JOIN `pages` p ON p.id = pr.target_page_id AND p.is_deleted = 0
             WHERE pr.source_page_id IN ({placeholders})
             ORDER BY pr.position ASC
            """,
            tuple(page_ids),
        )
        for r in fwd_rows:
            lbl = r["title"] or r["task_code"] or ""
            out.setdefault((r["source_page_id"], r["relation_property_id"]), []).append(lbl)

        rev_map: dict[str, str] = {}
        for d in rel_defs:
            rev = d.config.get("reverse_property_id") or d.config.get("paired_property_id")
            if rev:
                rev_map[str(rev)] = d.id
        if rev_map:
            rev_rows = self.services.db.fetch_all(
                f"""
                SELECT pr.target_page_id, pr.relation_property_id, p.title, p.task_code
                  FROM `page_relations` pr
                  JOIN `pages` p ON p.id = pr.source_page_id AND p.is_deleted = 0
                 WHERE pr.target_page_id IN ({placeholders})
                 ORDER BY pr.position ASC
                """,
                tuple(page_ids),
            )
            for r in rev_rows:
                prop_id = rev_map.get(r["relation_property_id"])
                if prop_id:
                    lbl = r["title"] or r["task_code"] or ""
                    lst = out.setdefault((r["target_page_id"], prop_id), [])
                    if lbl not in lst:
                        lst.append(lbl)
        return out

    def _build_props(self, database_id: str, view_id: str | None = None) -> ViewProps:
        db_row = self.services.db.fetch_one("SELECT * FROM `databases` WHERE `id` = %s", (database_id,))
        if db_row is None:
            raise TaskWorkspaceError(f"Không tìm thấy Database: {database_id}")

        defs = self.services.schema.list_properties(database_id)
        defs_by_id = {d.id: d for d in defs}
        views = self.services.views.list_views(database_id)
        if not views:
            views = [self.services.views.create_view(database_id, "Bảng", LayoutType.TABLE)]

        active_view = next((v for v in views if v.id == view_id), None) or views[0]
        self.current_view_id = active_view.id

        result = self.services.queries.run_view(active_view.id)
        all_page_ids = [pwv.page.id for grp in result.groups for pwv in grp.pages]
        rel_labels = self._load_relation_labels(all_page_ids, defs)

        q = self.search_query.strip().lower()
        pages_out: list[dict[str, Any]] = []
        groups_out: list[dict[str, Any]] = []
        has_grouping = active_view.group_config is not None
        group_prop_id = (active_view.group_config or {}).get("property_id") if has_grouping else None
        group_def = defs_by_id.get(group_prop_id) if group_prop_id else None

        for grp in result.groups:
            matched_ids: list[str] = []
            for pwv in grp.pages:
                enriched = self._enrich_values(pwv.page.id, pwv.values, defs, rel_labels)
                created_str = pwv.page.created_at.strftime("%Y-%m-%d %H:%M") if pwv.page.created_at else ""
                if q and not self._matches_search(pwv.page.title, pwv.page.task_code, created_str, enriched, q):
                    continue
                matched_ids.append(pwv.page.id)
                pages_out.append(
                    {
                        "id": pwv.page.id,
                        "title": pwv.page.title,
                        "task_code": pwv.page.task_code or "",
                        "created_at": created_str,
                        "parent_page_id": pwv.page.parent_page_id,
                        "values": enriched,
                    }
                )
            if has_grouping:
                label = grp.label
                if (
                    group_def is not None
                    and group_def.type == PropertyType.PERSON.value
                    and grp.key in self._users_by_id
                ):
                    label = self._users_by_id[grp.key]["full_name"]
                groups_out.append(
                    {
                        "key": grp.key,
                        "label": label,
                        "page_ids": matched_ids,
                        "aggregates": dict(grp.aggregates),
                    }
                )

        deps_rows = self.services.db.fetch_all(
            "SELECT blocking_page_id, blocked_page_id FROM `task_dependencies` WHERE `database_id` = %s",
            (database_id,),
        )
        current_uid = self.services.session.current_user.id if self.services.session.current_user else ""

        return {
            "database": {
                "id": db_row["id"],
                "name": db_row["name"],
                "id_prefix": db_row["id_prefix"],
                "sub_items_enabled": bool(db_row["sub_items_enabled"]),
                "dependencies_enabled": bool(db_row["dependencies_enabled"]),
                "dependency_shift_mode": db_row["dependency_shift_mode"],
            },
            "properties": [
                {
                    "id": d.id,
                    "name": d.name,
                    "type": d.type,
                    "is_system": d.is_system,
                    "config": dict(d.config or {}),
                    "position": d.position,
                }
                for d in defs
            ],
            "views": [self._view_to_dict(v) for v in views],
            "view": self._view_to_dict(active_view),
            "groups": groups_out,
            "pages": pages_out,
            "dependencies": [
                {"blocking_page_id": r["blocking_page_id"], "blocked_page_id": r["blocked_page_id"]}
                for r in deps_rows
            ],
            "totals": dict(result.total_aggregates),
            "current_user_id": current_uid,
        }

    @staticmethod
    def _matches_search(
        title: str | None,
        task_code: str | None,
        created_at: str,
        values: dict[str, dict[str, Any]],
        query: str,
    ) -> bool:
        if query in (title or "").lower() or query in (task_code or "").lower() or query in created_at.lower():
            return True
        for val in values.values():
            if not isinstance(val, dict):
                continue
            for key in ("text", "label", "start", "end"):
                raw = val.get(key)
                if raw and query in str(raw).lower():
                    return True
            for lst_key in ("labels", "option_ids"):
                raw_lst = val.get(lst_key)
                if isinstance(raw_lst, list) and any(query in str(x).lower() for x in raw_lst):
                    return True
        return False

    def refresh(self, *, emit: bool = True) -> None:
        self._props_cache = self._build_props(self.database_id, self.current_view_id)
        if emit:
            self.on_render(self._props_cache)

    def set_search_query(self, query: str) -> None:
        self.search_query = query
        self.refresh()

    def create_database(self, name: str, id_prefix: str = "TASK") -> dict[str, str]:
        ws_row = self.services.db.fetch_one("SELECT id FROM `workspaces` ORDER BY created_at ASC LIMIT 1")
        if ws_row is None:
            raise TaskWorkspaceError("Chưa có Workspace trong CSDL.")
        created = self.services.databases.create_database(ws_row["id"], name, id_prefix=id_prefix)
        self.services.views.create_view(created.id, "Bảng", LayoutType.TABLE)
        self.reload_databases()
        self.select_database(created.id)
        return {"id": created.id, "name": created.name, "icon": created.icon or "📝"}

    def delete_database(self, database_id: str) -> None:
        if len(self.databases) <= 1:
            raise TaskWorkspaceError("Không thể xoá sổ ghi chú cuối cùng.")
        self.services.databases.delete_database(database_id)
        self.reload_databases()
        if self.databases:
            self.database_id = self.databases[0]["id"]
            self.current_view_id = None
            self.refresh()
        self.bus.publish(Events.STATUS_MESSAGE, text="Đã xoá sổ ghi chú.")

    def delete_view(self, view_id: str) -> None:
        views = self.services.views.list_views(self.database_id)
        if len(views) <= 1:
            raise TaskWorkspaceError("Mỗi sổ cần giữ lại ít nhất 1 góc nhìn.")
        self.services.views.delete_view(view_id)
        if self.current_view_id == view_id:
            self.current_view_id = None
        self.refresh()
        self.bus.publish(Events.STATUS_MESSAGE, text="Đã xoá góc nhìn.")

    def select_database(self, database_id: str) -> None:
        self.database_id = database_id
        self.current_view_id = None
        self.search_query = ""
        self.refresh()

    def select_view(self, view_id: str) -> None:
        self.current_view_id = view_id
        self.bus.publish(Events.VIEW_CHANGED, database_id=self.database_id, view_id=view_id)
        self.refresh()

    def create_view(self, name: str, layout_type: str) -> None:
        created = self.services.views.create_view(self.database_id, name, LayoutType(layout_type))
        self.select_view(created.id)

    def rename_view(self, view_id: str, name: str) -> None:
        self.services.views.update_view_config(view_id, name=name)
        self.refresh()

    def reorder_views(self, ordered_ids: list[str]) -> None:
        self.services.views.reorder_views(self.database_id, ordered_ids)
        self.refresh()

    def pick_date_property(self, property_id: str) -> None:
        if not self.current_view_id:
            return
        if not property_id:
            prop = self.services.schema.add_property(self.database_id, "Ngày", PropertyType.DATE)
            property_id = prop.id
        cfg = dict(self.props["view"].get("view_config") or {})
        cfg["date_property_id"] = property_id
        self.services.views.update_view_config(self.current_view_id, view_config=cfg)
        self.refresh()

    def create_page(self, initial_values: dict[str, Any]) -> None:
        view_filter = FilterGroup.from_json(self.props["view"].get("filter_config"))
        defs = {d.id: d for d in self.services.schema.list_properties(self.database_id)}
        defaults = self.services.queries.defaults_for_new_page(view_filter, defs)
        merged = {**defaults, **dict(initial_values or {})}
        default_tpl = self.services.recurring._templates.get_default(self.database_id)
        created = self.services.pages.create_page(
            self.database_id,
            title="Công việc mới",
            values=merged,
            template_id=default_tpl.id if default_tpl else None,
        )
        self.bus.publish(Events.STATUS_MESSAGE, text=f"Đã tạo {created.task_code or created.title}")
        self.refresh()

    def delete_page(self, page_id: str) -> None:
        self.services.pages.delete_page(page_id)
        self.bus.publish(Events.STATUS_MESSAGE, text="Đã chuyển bản ghi vào thùng rác.")
        self.refresh()

    def edit_cell(self, page_id: str, property_id: str, value: dict[str, Any]) -> None:
        self.services.pages.set_property_value(page_id, property_id, value)
        self.refresh()

    def drop_page_into_group(self, page_id: str, group_key: Any) -> None:
        group_cfg = self.props["view"].get("group_config") or {}
        prop_id = group_cfg.get("property_id")
        prop = next((p for p in self.props["properties"] if p["id"] == prop_id), None)
        if prop is None:
            return
        if group_key is None:
            self.services.pages.set_property_value(page_id, prop["id"], {})
        elif prop["type"] == "person":
            self.services.pages.set_property_value(page_id, prop["id"], {"user_id": group_key})
        elif prop["type"] in ("status", "select"):
            opt = next((o for o in option_choices(prop) if o["id"] == group_key or o.get("group") == group_key), None)
            if opt is not None:
                self.services.pages.set_property_value(page_id, prop["id"], choice_value(prop, opt))
        self.refresh()

    def resize_column(self, property_id: str, width: int) -> None:
        if not self.current_view_id:
            return
        cfg = dict(self.props["view"].get("view_config") or {})
        entries = list(cfg.get("properties_visibility") or [])
        for entry in entries:
            if entry["property_id"] == property_id:
                entry["width"] = width
                break
        else:
            entries.append({"property_id": property_id, "visible": True, "width": width})
        cfg["properties_visibility"] = entries
        self.services.views.update_view_config(self.current_view_id, view_config=cfg)

    def change_calculate(self, property_id: str, function: str) -> None:
        if not self.current_view_id:
            return
        agg = dict(self.props["view"].get("aggregate_config") or {})
        if function:
            agg[property_id] = function
        else:
            agg.pop(property_id, None)
        self.services.views.update_view_config(self.current_view_id, aggregate_config=agg or None)
        self.refresh()

    def change_board_group(self, property_id: str) -> None:
        if not self.current_view_id:
            return
        cfg = dict(self.props["view"].get("view_config") or {})
        cfg["board_group_by_property_id"] = property_id
        self.services.views.update_view_config(self.current_view_id, view_config=cfg)
        self.refresh()

    def move_card(self, page_id: str, group_key: Any, before_page_id: str | None) -> None:
        prop = group_property(self.props)
        if prop is None:
            return
        if group_key is None:
            self.services.pages.set_property_value(page_id, prop["id"], {})
        elif prop["type"] == "person":
            self.services.pages.set_property_value(page_id, prop["id"], {"user_id": group_key})
        else:
            field = "group" if prop["type"] == "status" else "id"
            option = next((o for o in option_choices(prop) if o[field] == group_key), None)
            if option is not None:
                self.services.pages.set_property_value(page_id, prop["id"], choice_value(prop, option))
        self.services.pages.move_page(page_id, before_page_id)
        self.refresh()

    def resize_dates(self, page_id: str, start_iso: str | None, end_iso: str | None) -> None:
        prop_id = (self.props["view"].get("view_config") or {}).get("date_property_id")
        if not prop_id or not start_iso:
            return
        value: dict[str, Any] = {"start": start_iso}
        if end_iso and end_iso != start_iso:
            value["end"] = end_iso
        self.services.pages.set_property_value(page_id, prop_id, value)
        self.refresh()

    def apply_filter(self, tree: FilterGroup) -> None:
        if not self.current_view_id:
            return
        cfg = tree.to_json() if tree.conditions else None
        self.services.views.update_view_config(self.current_view_id, filter_config=cfg)
        self.bus.publish(Events.VIEW_CONFIG_CHANGED, view_id=self.current_view_id)
        self.refresh()

    def apply_sort_group(self, sorts: tuple[SortRule, ...], group: GroupConfig | None) -> None:
        if not self.current_view_id:
            return
        sort_cfg = [s.to_json() for s in sorts] if sorts else None
        group_cfg = (
            {"property_id": group.property_id, "hide_empty_groups": group.hide_empty_groups}
            if group is not None
            else None
        )
        self.services.views.update_view_config(
            self.current_view_id, sort_config=sort_cfg, group_config=group_cfg
        )
        self.bus.publish(Events.VIEW_CONFIG_CHANGED, view_id=self.current_view_id)
        self.refresh()

    def save_template_and_schedule(
        self, template_payload: dict[str, Any], schedule_payload: dict[str, Any] | None = None
    ) -> None:
        actor = self.services.session.require_user().id
        tpl = DatabaseTemplate(
            id=template_payload.get("id") or new_id(),
            database_id=self.database_id,
            name=template_payload["name"],
            is_default=bool(template_payload.get("is_default", False)),
            default_properties=dict(template_payload.get("default_properties") or {}),
            template_blocks=list(template_payload.get("template_blocks") or []),
            created_by=actor,
        )
        saved = self.services.recurring._templates.insert(tpl)
        if schedule_payload is not None:
            now = datetime.now()
            sched = RecurringSchedule(
                id=new_id(),
                database_id=self.database_id,
                template_id=saved.id,
                frequency=schedule_payload["frequency"],
                interval_value=int(schedule_payload.get("interval_value", 1)),
                days_of_week=schedule_payload.get("days_of_week"),
                day_of_month=schedule_payload.get("day_of_month"),
                month_of_year=schedule_payload.get("month_of_year"),
                run_time=schedule_payload["run_time"],
                timezone=schedule_payload.get("timezone", "Asia/Ho_Chi_Minh"),
                is_active=bool(schedule_payload.get("is_active", True)),
                next_run_at=now,
                created_by=actor,
            )
            sched.next_run_at = compute_next_run(sched, now)
            self.services.recurring._schedules.insert(sched)
        self.bus.publish(Events.STATUS_MESSAGE, text=f"Đã lưu mẫu '{saved.name}'.")

    def save_automation(self, rule_payload: dict[str, Any]) -> None:
        actor = self.services.session.require_user().id
        auto = DatabaseAutomation(
            id=new_id(),
            database_id=self.database_id,
            name=rule_payload["name"],
            is_active=bool(rule_payload.get("is_active", True)),
            trigger_type=rule_payload["trigger_type"],
            trigger_config=dict(rule_payload.get("trigger_config") or {}),
            actions_config=list(rule_payload.get("actions_config") or []),
            max_recursion_depth=int(rule_payload.get("max_recursion_depth", 3)),
            created_by=actor,
        )
        self.services.automations._automations.insert(auto)
        self.bus.publish(Events.STATUS_MESSAGE, text=f"Đã tạo quy tắc Automation '{auto.name}'.")

    def dashboard_blocks(self) -> list[dict[str, Any]]:
        rows = self.services.db.fetch_all(
            "SELECT * FROM `database_views` WHERE `is_linked_view` = 1 ORDER BY `position` ASC"
        )
        blocks: list[dict[str, Any]] = []
        for row in rows:
            view, available = self.services.views.resolve_linked_source(row["id"])
            if available:
                props = self._build_props(view.database_id, view.id)
                props["view"] = self._view_to_dict(view)
            else:
                props = {
                    "database": {"id": view.database_id, "name": "Database đã xoá"},
                    "view": self._view_to_dict(view),
                    "pages": [],
                    "properties": [],
                    "views": [],
                    "groups": [],
                }
            blocks.append({"props": props, "source_available": available})
        return blocks

    def restore_source(self, database_id: str) -> None:
        self.services.databases.restore_database(database_id)
        self.reload_databases()
        self.bus.publish(Events.STATUS_MESSAGE, text="Đã khôi phục Database gốc.")
        self.on_dashboard_render(self.dashboard_blocks())

    def create_subitem(self, parent_page_id: str) -> None:
        self.services.pages.create_page(self.database_id, title="Việc con mới", parent_page_id=parent_page_id)
        self.refresh()

    def create_dependency(self, blocking_id: str, blocked_id: str) -> None:
        try:
            self.services.graph.add_dependency(blocking_id, blocked_id)
            self.refresh()
        except TaskWorkspaceError as exc:
            self.bus.publish(Events.STATUS_MESSAGE, text=str(exc))
