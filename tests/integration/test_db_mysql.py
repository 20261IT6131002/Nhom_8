from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from task_workspace.config import DatabaseConfig
from task_workspace.db import Database
from task_workspace.exceptions import DatabaseError, DuplicateError
from task_workspace.models import DatabaseView, FilterGroup
from task_workspace.utils.ids import new_id

pytestmark = pytest.mark.integration

WS_ID = "00000002-0000-4000-8000-000000000001"
USER_ID = "00000001-0000-4000-8000-000000000001"
DB_PROJECTS = "10000000-0000-4000-8000-000000000001"
DB_TASKS = "10000000-0000-4000-8000-000000000002"
PROP_PRIORITY = "20000000-0000-4000-8000-000000000204"
PROP_DUE_DATE = "20000000-0000-4000-8000-000000000207"
PROP_EST_HOURS = "20000000-0000-4000-8000-000000000209"
PROP_PROJECT_REL = "20000000-0000-4000-8000-000000000211"
TASK_1_ID = "30000200-0000-4000-8000-000000000001"
TASK_34_ID = "30000200-0000-4000-8000-000000000034"
LINKED_VIEW_ID = "60000000-0000-4000-8000-000000000009"


def test_db01_schema_is_idempotent(test_db_config: DatabaseConfig, apply_schema_sql) -> None:
    apply_schema_sql()
    apply_schema_sql()
    db = Database(test_db_config)
    try:
        tables = db.fetch_all("SHOW TABLES")
        assert len(tables) == 15
    finally:
        db.close()


def test_db01_rejects_second_title_property_in_same_database(seeded_test_db: Database) -> None:
    with pytest.raises(DuplicateError):
        seeded_test_db.execute(
            """
            INSERT INTO `property_definitions`
              (`id`, `database_id`, `name`, `slug`, `type`, `config`)
            VALUES (%s, %s, %s, %s, 'title', '{}')
            """,
            (new_id(), DB_TASKS, "Tiêu đề thứ hai", "title_dup"),
        )


def test_db01_auto_task_code_is_sequential_and_concurrent_safe(seeded_test_db: Database) -> None:
    def insert_one(idx: int) -> str:
        pid = new_id()
        seeded_test_db.execute(
            """
            INSERT INTO `pages` (`id`, `workspace_id`, `database_id`, `page_kind`, `title`, `created_by`)
            VALUES (%s, %s, %s, 'record', %s, %s)
            """,
            (pid, WS_ID, DB_TASKS, f"Concurrent Task {idx}", USER_ID),
        )
        row = seeded_test_db.fetch_one("SELECT task_code, task_seq FROM `pages` WHERE id = %s", (pid,))
        assert row is not None and row["task_code"] == f"TASK-{row['task_seq']}"
        return str(row["task_code"])

    with ThreadPoolExecutor(max_workers=4) as pool:
        codes = list(pool.map(insert_one, range(6)))

    assert len(set(codes)) == 6
    seqs = sorted(int(code.split("-")[1]) for code in codes)
    assert seqs == list(range(37, 43))


def test_db01_generated_columns_handle_json_null_without_error(seeded_test_db: Database) -> None:
    seeded_test_db.execute(
        """
        UPDATE `property_values`
           SET `value_json` = '{"number": null}'
         WHERE `page_id` = %s AND `property_id` = %s
        """,
        (TASK_1_ID, PROP_EST_HOURS),
    )
    row = seeded_test_db.fetch_one(
        "SELECT val_number FROM `property_values` WHERE page_id = %s AND property_id = %s",
        (TASK_1_ID, PROP_EST_HOURS),
    )
    assert row is not None and row["val_number"] is None


def test_db01_and_db04_explain_uses_expected_indexes(seeded_test_db: Database) -> None:
    opt_plan = seeded_test_db.fetch_one(
        "EXPLAIN SELECT page_id FROM `property_values` WHERE property_id = %s AND val_option_id = %s",
        (PROP_PRIORITY, "pri_high"),
    )
    assert opt_plan and opt_plan["key"] == "idx_pv_prop_option"

    date_plan = seeded_test_db.fetch_one(
        "EXPLAIN SELECT page_id FROM `property_values` WHERE property_id = %s AND val_date_start <= %s",
        (PROP_DUE_DATE, "2026-12-04 23:59:59"),
    )
    assert date_plan and (
        date_plan["key"] == "idx_pv_prop_date"
        or "idx_pv_prop_date" in str(date_plan.get("possible_keys") or "")
    )

    num_plan = seeded_test_db.fetch_one(
        "EXPLAIN SELECT page_id FROM `property_values` WHERE property_id = %s AND val_number >= %s",
        (PROP_EST_HOURS, 10.0),
    )
    assert num_plan and (
        num_plan["key"] == "idx_pv_prop_number"
        or "idx_pv_prop_number" in str(num_plan.get("possible_keys") or "")
    )

    cron_plan = seeded_test_db.fetch_one(
        """
        EXPLAIN SELECT id, template_id, next_run_at
          FROM `recurring_schedules`
         WHERE is_active = 1 AND next_run_at <= %s
         ORDER BY next_run_at ASC
        """,
        ("2026-12-10 00:00:00",),
    )
    assert cron_plan and cron_plan["key"] == "idx_recurring_worker_due"


def test_db02_delete_linked_view_preserves_source_and_filters_decode(seeded_test_db: Database) -> None:
    views = seeded_test_db.fetch_all("SELECT * FROM `database_views`")
    assert len(views) == 17
    for row in views:
        raw_filter = row["filter_config"]
        parsed_filter = json.loads(raw_filter) if isinstance(raw_filter, str) else raw_filter
        FilterGroup.from_json(parsed_filter)
        DatabaseView.from_row(row).to_query(current_user_id=USER_ID)

    before_native = seeded_test_db.fetch_one(
        "SELECT COUNT(*) AS cnt FROM `database_views` WHERE database_id = %s AND is_linked_view = 0",
        (DB_TASKS,),
    )
    before_pages = seeded_test_db.fetch_one(
        "SELECT COUNT(*) AS cnt FROM `pages` WHERE database_id = %s",
        (DB_TASKS,),
    )

    deleted = seeded_test_db.execute("DELETE FROM `database_views` WHERE id = %s", (LINKED_VIEW_ID,))
    assert deleted == 1

    after_native = seeded_test_db.fetch_one(
        "SELECT COUNT(*) AS cnt FROM `database_views` WHERE database_id = %s AND is_linked_view = 0",
        (DB_TASKS,),
    )
    after_pages = seeded_test_db.fetch_one(
        "SELECT COUNT(*) AS cnt FROM `pages` WHERE database_id = %s",
        (DB_TASKS,),
    )
    assert after_native == before_native and after_pages == before_pages


def test_db03_recursive_subtree_rollup_and_self_ref_guards(seeded_test_db: Database) -> None:
    subtree = seeded_test_db.fetch_all(
        """
        WITH RECURSIVE st AS (
          SELECT id, task_code, 0 AS depth FROM `pages` WHERE id = %s
          UNION ALL
          SELECT c.id, c.task_code, s.depth + 1
            FROM `pages` c JOIN st s ON c.parent_page_id = s.id
        )
        SELECT task_code, depth FROM st ORDER BY depth
        """,
        (TASK_34_ID,),
    )
    assert [(r["task_code"], r["depth"]) for r in subtree] == [("TASK-34", 0), ("TASK-35", 1), ("TASK-36", 2)]

    rollups = seeded_test_db.fetch_all(
        """
        SELECT
          proj.task_code,
          ROUND(
            100.0 * SUM(CASE WHEN pv_st.val_status_group = 'complete' THEN 1 ELSE 0 END)
            / NULLIF(COUNT(t.id), 0),
            1
          ) AS pct
        FROM `pages` proj
        LEFT JOIN `page_relations` pr
          ON pr.target_page_id = proj.id AND pr.relation_property_id = %s
        LEFT JOIN `pages` t ON t.id = pr.source_page_id AND t.is_deleted = 0
        LEFT JOIN `property_values` pv_st
          ON pv_st.page_id = t.id AND pv_st.property_id = '20000000-0000-4000-8000-000000000203'
        WHERE proj.database_id = %s
        GROUP BY proj.id, proj.task_code, proj.task_seq
        ORDER BY proj.task_seq
        """,
        (PROP_PROJECT_REL, DB_PROJECTS),
    )
    pct_by_proj = {r["task_code"]: float(r["pct"]) for r in rollups}
    assert pct_by_proj["PROJ-1"] == 100.0
    assert pct_by_proj["PROJ-2"] == 28.6
    assert pct_by_proj["PROJ-5"] == 0.0

    with pytest.raises(DatabaseError):
        seeded_test_db.execute("UPDATE `pages` SET parent_page_id = id WHERE id = %s", (TASK_1_ID,))

    with pytest.raises(DatabaseError):
        seeded_test_db.execute(
            """
            INSERT INTO `page_relations` (`id`, `relation_property_id`, `source_page_id`, `target_page_id`)
            VALUES (%s, %s, %s, %s)
            """,
            (new_id(), PROP_PROJECT_REL, TASK_1_ID, TASK_1_ID),
        )

    with pytest.raises(DatabaseError):
        seeded_test_db.execute(
            """
            INSERT INTO `task_dependencies` (`id`, `database_id`, `blocking_page_id`, `blocked_page_id`)
            VALUES (%s, %s, %s, %s)
            """,
            (new_id(), DB_TASKS, TASK_1_ID, TASK_1_ID),
        )


def test_db05_ping_timezone_and_transaction_rollback(seeded_test_db: Database) -> None:
    assert seeded_test_db.ping() is True

    # Kiểm tra time_zone = +07:00 giữ nguyên sau nhiều lần mượn lại connection từ pool
    for _ in range(3):
        tz = seeded_test_db.fetch_one("SELECT @@session.time_zone AS tz")
        assert tz is not None and tz["tz"] == "+07:00"

    ghost_id = new_id()
    with pytest.raises(RuntimeError, match="force rollback"), seeded_test_db.transaction() as cur:
        cur.execute(
            """
            INSERT INTO `pages` (`id`, `workspace_id`, `database_id`, `page_kind`, `title`, `created_by`)
            VALUES (%s, %s, %s, 'record', 'Rollback Task', %s)
            """,
            (ghost_id, WS_ID, DB_TASKS, USER_ID),
        )
        raise RuntimeError("force rollback")

    assert seeded_test_db.fetch_one("SELECT id FROM `pages` WHERE id = %s", (ghost_id,)) is None
