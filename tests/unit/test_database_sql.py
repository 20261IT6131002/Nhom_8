from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

from task_workspace.models import AggregateFn, DatabaseView, FilterGroup

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_SQL = (ROOT / "database" / "01_schema_mysql.sql").read_text(encoding="utf-8")
SEED_SQL = (ROOT / "database" / "02_seed_data_mysql.sql").read_text(encoding="utf-8")
VERIFY_SQL = (ROOT / "database" / "03_verify_queries_mysql.sql").read_text(encoding="utf-8")

EXPECTED_TABLES = {
    "users",
    "workspaces",
    "workspace_members",
    "databases",
    "property_definitions",
    "pages",
    "property_values",
    "page_blocks",
    "database_views",
    "page_relations",
    "task_dependencies",
    "database_templates",
    "recurring_schedules",
    "database_automations",
    "automation_execution_logs",
}


def _seed_section(table_name: str) -> list[str]:
    pattern = rf"-- \[{table_name}\] \(\d+ bản ghi\)\nINSERT INTO `{table_name}`[^\n]+\n(.*?)(?:\n\n|\nCOMMIT;)"
    match = re.search(pattern, SEED_SQL, flags=re.DOTALL)
    assert match, f"Không tìm thấy dữ liệu seed cho bảng {table_name}"
    return [ln for ln in match.group(1).splitlines() if ln.startswith("  ('")]


def test_schema_defines_all_15_tables_indexes_and_triggers() -> None:
    created = set(re.findall(r"CREATE TABLE `(\w+)`", SCHEMA_SQL))
    assert created == EXPECTED_TABLES
    assert "UNIQUE KEY `uq_prop_def_one_title` (`database_id`, `title_guard`)" in SCHEMA_SQL
    assert "KEY `idx_recurring_worker_due` (`is_active`, `next_run_at`)" in SCHEMA_SQL
    assert "KEY `idx_pv_mv_option_ids`" in SCHEMA_SQL
    assert "KEY `idx_pv_mv_user_ids`" in SCHEMA_SQL
    for trg in (
        "trg_pages_before_insert",
        "trg_pages_before_update",
        "trg_page_blocks_before_insert",
        "trg_page_blocks_before_update",
        "trg_page_relations_before_insert",
        "trg_page_relations_before_update",
        "trg_task_dependencies_before_insert",
        "trg_task_dependencies_before_update",
    ):
        assert f"CREATE TRIGGER `{trg}`" in SCHEMA_SQL


def test_seed_covers_all_15_tables_and_exceeds_500_rows() -> None:
    total = 0
    for table in EXPECTED_TABLES:
        rows = _seed_section(table)
        assert rows, f"Bảng {table} không có dòng seed nào"
        total += len(rows)
    assert total >= 500


def test_property_definitions_follow_data_contract_keys() -> None:
    rows = _seed_section("property_definitions")
    for row in rows:
        m = re.search(r"'(\{.*\})'\)[,;]?$", row)
        assert m, f"Không tách được JSON config: {row}"
        cfg = json.loads(m.group(1))
        assert "enable_end_date" not in cfg
        assert "is_two_way" not in cfg
        assert "paired_property_id" not in cfg
        assert "aggregation" not in cfg
        assert "target_group" not in cfg
        assert "display_format" not in cfg
        if "relation_property_id" in cfg:
            assert {"function", "group", "display"} <= set(cfg)
        if "target_database_id" in cfg:
            assert {"two_way", "reverse_property_id", "cardinality"} <= set(cfg)


def test_db02_every_database_has_5_layouts_and_all_filters_decode() -> None:
    rows = _seed_section("database_views")
    native_layouts: dict[str, set[str]] = defaultdict(set)
    has_me_linked_view = False

    # Tách cột SQL từng dòng database_views để kiểm chứng FilterGroup + DatabaseView.to_query
    view_row_re = re.compile(
        r"^\s*\('([^']+)',\s*'([^']+)',\s*(NULL|'[^']+'),\s*(\d),\s*'([^']+)',\s*'([^']+)',\s*(\d+),\s*(\d),\s*"
        r"'(\{.*?\})',\s*(NULL|'\{.*?\}'),\s*(NULL|'\[.*?\]'),\s*(NULL|'\{.*?\}'),\s*(NULL|'\{.*?\}'),\s*'([^']+)'\)[,;]?$"
    )
    for row in rows:
        m = view_row_re.match(row)
        assert m, f"Không parse được dòng database_views: {row[:120]}"
        (
            vid,
            db_id,
            host_page,
            is_linked,
            name,
            layout,
            pos,
            is_default,
            view_cfg,
            filter_cfg,
            sort_cfg,
            group_cfg,
            agg_cfg,
            created_by,
        ) = m.groups()
        linked = is_linked == "1"
        if not linked:
            native_layouts[db_id].add(layout)

        filter_obj = None if filter_cfg == "NULL" else json.loads(filter_cfg.strip("'"))
        if filter_obj is not None:
            parsed = FilterGroup.from_json(filter_obj)
            assert parsed.to_json() == filter_obj
            if linked and "$ME" in filter_cfg:
                has_me_linked_view = True

        dv = DatabaseView.from_row(
            {
                "id": vid,
                "database_id": db_id,
                "host_page_id": None if host_page == "NULL" else host_page.strip("'"),
                "is_linked_view": int(is_linked),
                "name": name,
                "layout_type": layout,
                "position": int(pos),
                "is_default": int(is_default),
                "view_config": view_cfg,
                "filter_config": None if filter_cfg == "NULL" else filter_cfg.strip("'"),
                "sort_config": None if sort_cfg == "NULL" else sort_cfg.strip("'"),
                "group_config": None if group_cfg == "NULL" else group_cfg.strip("'"),
                "aggregate_config": None if agg_cfg == "NULL" else agg_cfg.strip("'"),
                "created_by": created_by,
            }
        )
        query = dv.to_query(current_user_id="00000001-0000-4000-8000-000000000001")
        for fn in query.aggregates.values():
            assert isinstance(fn, AggregateFn)

    expected_layouts = {"table", "board", "timeline", "calendar", "list"}
    assert len(native_layouts) == 3
    for db_id, layouts in native_layouts.items():
        assert layouts == expected_layouts, f"Database {db_id} thiếu layout: {expected_layouts - layouts}"
    assert has_me_linked_view is True


def test_db03_subitems_3_levels_and_dependencies_dag_chain_ge_3() -> None:
    parent_of: dict[str, str | None] = {}
    for row in _seed_section("pages"):
        m = re.match(r"\s*\('([^']+)',\s*'[^']+',\s*(NULL|'[^']+'),\s*(NULL|'[^']+')", row)
        assert m
        pid, _, parent = m.groups()
        parent_of[pid] = None if parent == "NULL" else parent.strip("'")

    def depth(pid: str) -> int:
        seen = {pid}
        cur = parent_of[pid]
        d = 0
        while cur:
            assert cur not in seen, "Phát hiện vòng lặp trong parent_page_id"
            seen.add(cur)
            d += 1
            cur = parent_of[cur]
        return d

    assert max(depth(pid) for pid in parent_of) >= 2

    adj: dict[str, list[str]] = defaultdict(list)
    for row in _seed_section("task_dependencies"):
        m = re.match(r"\s*\('([^']+)',\s*'([^']+)',\s*'([^']+)',\s*'([^']+)'", row)
        assert m
        _, _, blocking, blocked = m.groups()
        assert blocking != blocked
        adj[blocking].append(blocked)

    memo: dict[str, int] = {}

    def longest(node: str, visiting: set[str]) -> int:
        assert node not in visiting, "Phát hiện vòng lặp trong task_dependencies"
        if node in memo:
            return memo[node]
        best = 1 + max((longest(nxt, visiting | {node}) for nxt in adj.get(node, [])), default=0)
        memo[node] = best
        return best

    assert max(longest(n, set()) for n in adj) >= 3


def test_db04_weekly_monday_0830_and_automation_loop_pair() -> None:
    sched_rows = _seed_section("recurring_schedules")
    assert any(
        "'weekly'" in r and '["MON"]' in r and "'08:30:00'" in r for r in sched_rows
    ), "Thiếu lịch lặp weekly Thứ Hai 08:30"

    auto_rows = _seed_section("database_automations")
    assert "$TRIGGER_USER" not in SEED_SQL, "Phải dùng $TRIGGERED_BY theo docs/data-contract.md"

    auto_row_re = re.compile(
        r"^\s*\('[^']+',\s*'[^']+',\s*'[^']+',\s*'[^']+',\s*\d,\s*'([^']+)',\s*'(\{.*?\})',\s*'(\[.*?\])'"
    )
    edges: list[tuple[str, str]] = []
    for row in auto_rows:
        m = auto_row_re.match(row)
        assert m, f"Không parse được dòng database_automations: {row[:120]}"
        _, trig_raw, actions_raw = m.groups()
        trig = json.loads(trig_raw)
        actions = json.loads(actions_raw)
        src_prop = trig.get("property_id")
        if src_prop:
            for act in actions:
                if act.get("action") == "edit_property" and act.get("property_id"):
                    edges.append((src_prop, act["property_id"]))

    edge_set = set(edges)
    has_mutual_loop = any((dst, src) in edge_set and src != dst for src, dst in edge_set)
    assert has_mutual_loop is True, "Thiếu cặp Automation có thể tạo vòng lặp để TV-05 thử ngắt mạch"


def test_verify_queries_include_recursive_cte_and_explain_checks() -> None:
    assert "WITH RECURSIVE" in VERIFY_SQL
    assert VERIFY_SQL.count("EXPLAIN") >= 4
    assert "COALESCE(" in VERIFY_SQL and "AS completion_percent" in VERIFY_SQL
