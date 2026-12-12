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

The schema declares `idx_pv_mv_option_ids` for the JSON array membership expression. For datasets with at least 500 pages, record the elapsed time and the chosen access paths alongside the `EXPLAIN FORMAT=TREE` output in the review notes.
