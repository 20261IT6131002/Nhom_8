# Mẫu kiểm tra truy vấn API-04/API-05

Chạy trên MySQL 8 sau khi nạp schema và dữ liệu mẫu. Thay các `%s` bằng literal test khi chạy `EXPLAIN`; trong ứng dụng các giá trị vẫn luôn truyền riêng qua connector.

## Status + Priority + Date

```sql
EXPLAIN FORMAT=TREE
SELECT p.id
FROM pages p
WHERE p.database_id = '00000000-0000-0000-0000-000000000001'
  AND p.is_deleted = 0
  AND EXISTS (
    SELECT 1 FROM property_values pv
    WHERE pv.page_id = p.id AND pv.property_id = 'status-property-id'
      AND COALESCE(pv.val_status_group, '') <> 'complete'
  )
  AND (
    EXISTS (
      SELECT 1 FROM property_values pv
      WHERE pv.page_id = p.id AND pv.property_id = 'priority-property-id'
        AND pv.val_option_id = 'pri_high'
    )
    OR EXISTS (
      SELECT 1 FROM property_values pv
      WHERE pv.page_id = p.id AND pv.property_id = 'due-date-property-id'
        AND pv.val_date_start <= '2026-12-09 23:59:59.999999'
    )
  );
```

Expected access paths use `idx_pages_db_active`, `idx_pv_prop_status_group`, `idx_pv_prop_option`, and `idx_pv_prop_date`. Confirm the actual plan on the target MySQL build because optimizer choices depend on row counts and statistics.

## Multi-select membership

```sql
EXPLAIN FORMAT=TREE
SELECT p.id
FROM pages p
WHERE p.database_id = '00000000-0000-0000-0000-000000000001'
  AND EXISTS (
    SELECT 1 FROM property_values pv
    WHERE pv.page_id = p.id AND pv.property_id = 'tags-property-id'
      AND 'tag-design' MEMBER OF (pv.value_json->'$.option_ids')
  );
```

The schema declares `idx_pv_mv_option_ids` for the JSON array membership expression.

## Observed MySQL 8.4.13 Results (`task_workspace_test_db`)

### 1. Status + Priority + Date (`EXPLAIN FORMAT=TREE`)

```text
-> Nested loop inner join  (cost=16.8 rows=36)
    -> Filter: ((p.database_id = '10000000-0000-4000-8000-000000000002') and (exists(select #3) or exists(select #4)))  (cost=4.16 rows=36)
        -> Covering index lookup on p using idx_pages_db_active (database_id='10000000-0000-4000-8000-000000000002', is_deleted=0)  (cost=4.16 rows=36)
        -> Select #3 (subquery in condition; dependent)
            -> Limit: 1 row(s)  (cost=0.26 rows=0.1)
                -> Filter: (pv.val_option_id = 'pri_high')  (cost=0.26 rows=0.1)
                    -> Single-row index lookup on pv using uq_pv_page_prop (page_id=p.id, property_id='20000000-0000-4000-8000-000000000204'), with index condition: (pv.property_id = '20000000-0000-4000-8000-000000000204')  (cost=0.26 rows=1)
        -> Select #4 (subquery in condition; dependent)
            -> Limit: 1 row(s)  (cost=0.283 rows=0.333)
                -> Filter: (pv.val_date_start <= TIMESTAMP'2026-12-09 23:59:59.999999')  (cost=0.283 rows=0.333)
                    -> Single-row index lookup on pv using uq_pv_page_prop (page_id=p.id, property_id='20000000-0000-4000-8000-000000000207'), with index condition: (pv.property_id = '20000000-0000-4000-8000-000000000207')  (cost=0.283 rows=1)
    -> Filter: (coalesce(pv.val_status_group,'') <> 'complete')  (cost=0.253 rows=1)
        -> Single-row index lookup on pv using uq_pv_page_prop (page_id=p.id, property_id='20000000-0000-4000-8000-000000000203'), with index condition: (pv.property_id = '20000000-0000-4000-8000-000000000203')  (cost=0.253 rows=1)
```

### 2. Multi-select membership (`EXPLAIN FORMAT=TREE`)

```text
-> Nested loop inner join  (cost=5.5 rows=0.153)
    -> Filter: ((pv.property_id = '20000000-0000-4000-8000-000000000205') and json'"tag_backend"' member of (cast(json_extract(value_json,_utf8mb4'$.option_ids') as char(64) array)))  (cost=4.72 rows=2.21)
        -> Index lookup on pv using idx_pv_mv_option_ids (cast(json_extract(value_json,_utf8mb4'$.option_ids') as char(64) array)=json'"tag_backend"')  (cost=4.72 rows=19)
    -> Filter: ((p.is_deleted = 0) and (p.database_id = '10000000-0000-4000-8000-000000000002'))  (cost=0.253 rows=0.0692)
        -> Single-row index lookup on p using PRIMARY (id=pv.page_id)  (cost=0.253 rows=1)
```

### 3. 500-Page `QueryEngine.run` Benchmark

- Dataset: 500 pages in a fresh database inside `task_workspace_test_db`, nested `AND/OR` filter (`Status != complete AND (Priority = High OR Due Date <= 2026-12-15)`), multi-level sort (`Due Date ASC, Status ASC`), group by `Status`, and `SUM(Estimated Hours)`.
- Matched rows: 347 / 500.
- Elapsed time across 3 runs: `32.9 ms`, `32.4 ms`, `32.38 ms` (median `32.4 ms`).
