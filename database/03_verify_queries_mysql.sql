-- BỘ TRUY VẤN KIỂM ĐỊNH & MẪU TÍCH HỢP CHO / (MySQL 8.0+)
-- Chạy sau khi đã import `01_schema_mysql.sql` và `02_seed_data_mysql.sql`

USE `task_workspace_db`;

-- 1. THỐNG KÊ TỔNG SỐ BẢN GHI TRÊN TOÀN BỘ 15 BẢNG (Xác nhận ~500 bản ghi mẫu)
SELECT table_name, row_count
FROM (
  SELECT 'users'                     AS table_name, COUNT(*) AS row_count FROM `users`
  UNION ALL SELECT 'workspaces',                    COUNT(*) FROM `workspaces`
  UNION ALL SELECT 'workspace_members',             COUNT(*) FROM `workspace_members`
  UNION ALL SELECT 'databases',                     COUNT(*) FROM `databases`
  UNION ALL SELECT 'property_definitions',          COUNT(*) FROM `property_definitions`
  UNION ALL SELECT 'pages',                         COUNT(*) FROM `pages`
  UNION ALL SELECT 'property_values',               COUNT(*) FROM `property_values`
  UNION ALL SELECT 'page_blocks',                   COUNT(*) FROM `page_blocks`
  UNION ALL SELECT 'database_views',                COUNT(*) FROM `database_views`
  UNION ALL SELECT 'page_relations',                COUNT(*) FROM `page_relations`
  UNION ALL SELECT 'task_dependencies',             COUNT(*) FROM `task_dependencies`
  UNION ALL SELECT 'database_templates',            COUNT(*) FROM `database_templates`
  UNION ALL SELECT 'recurring_schedules',           COUNT(*) FROM `recurring_schedules`
  UNION ALL SELECT 'database_automations',          COUNT(*) FROM `database_automations`
  UNION ALL SELECT 'automation_execution_logs',     COUNT(*) FROM `automation_execution_logs`
) AS stats
UNION ALL
SELECT '=== TỔNG CỘNG ===',
  (SELECT COUNT(*) FROM `users`) +
  (SELECT COUNT(*) FROM `workspaces`) +
  (SELECT COUNT(*) FROM `workspace_members`) +
  (SELECT COUNT(*) FROM `databases`) +
  (SELECT COUNT(*) FROM `property_definitions`) +
  (SELECT COUNT(*) FROM `pages`) +
  (SELECT COUNT(*) FROM `property_values`) +
  (SELECT COUNT(*) FROM `page_blocks`) +
  (SELECT COUNT(*) FROM `database_views`) +
  (SELECT COUNT(*) FROM `page_relations`) +
  (SELECT COUNT(*) FROM `task_dependencies`) +
  (SELECT COUNT(*) FROM `database_templates`) +
  (SELECT COUNT(*) FROM `recurring_schedules`) +
  (SELECT COUNT(*) FROM `database_automations`) +
  (SELECT COUNT(*) FROM `automation_execution_logs`);

-- 2. TRUY VẤN LỌC LỒNG NHAU AND / OR + NGÀY THAM CHIẾU CỐ ĐỊNH
-- Điều kiện: Status != Complete AND (Priority IN (Urgent, High) OR Due Date <= 2026-12-04)
-- Lưu ý: 2026-12-04 là ngày tham chiếu cố định khớp với mốc dữ liệu mẫu (02_seed_data_mysql.sql);
-- khi chạy trong ứng dụng thật, FilterEngine biên dịch biến $TODAY thành ngày hiện tại của hệ thống.
-- Tận dụng B-Tree Index trên Generated Columns & val_date_start
SELECT
  p.task_code,
  p.title,
  pv_st.val_status_group                                 AS status_group,
  JSON_UNQUOTE(pv_st.value_json->'$.label')              AS status_label,
  JSON_UNQUOTE(pv_pr.value_json->'$.label')              AS priority,
  pv_dt.val_date_start                                   AS due_date
FROM `pages` p
JOIN `property_values` pv_st
  ON pv_st.page_id = p.id
 AND pv_st.property_id = '20000000-0000-4000-8000-000000000203' -- Tasks.Status
LEFT JOIN `property_values` pv_pr
  ON pv_pr.page_id = p.id
 AND pv_pr.property_id = '20000000-0000-4000-8000-000000000204' -- Tasks.Priority
LEFT JOIN `property_values` pv_dt
  ON pv_dt.page_id = p.id
 AND pv_dt.property_id = '20000000-0000-4000-8000-000000000207' -- Tasks.Due Date
WHERE p.database_id = '10000000-0000-4000-8000-000000000002'    -- Database Tasks
  AND p.is_deleted = 0
  AND pv_st.val_status_group <> 'complete'
  AND (
    pv_pr.val_option_id IN ('pri_urgent', 'pri_high')
    OR pv_dt.val_date_start <= '2026-12-04 23:59:59'
  )
ORDER BY pv_dt.val_date_start ASC;

-- 3. LỌC MULTI-SELECT TAGS BẰNG MEMBER OF
-- Tương đương truy vấn GIN Index `@>` trên JSONB của PostgreSQL
SELECT p.task_code, p.title, pv_tag.value_json->'$.option_ids' AS tags
FROM `pages` p
JOIN `property_values` pv_tag
  ON pv_tag.page_id = p.id
 AND pv_tag.property_id = '20000000-0000-4000-8000-000000000205' -- Tasks.Tags
WHERE 'tag_backend' MEMBER OF (pv_tag.value_json->'$.option_ids')
ORDER BY p.task_seq;

-- 4. GOM NHÓM THEO ASSIGNEE & TÍNH TỔNG ESTIMATED HOURS
SELECT
  u.full_name                          AS assignee,
  COUNT(p.id)                          AS total_tasks,
  COALESCE(SUM(pv_hr.val_number), 0)   AS total_estimated_hours,
  ROUND(AVG(pv_hr.val_number), 2)      AS avg_hours_per_task
FROM `pages` p
JOIN `property_values` pv_asg
  ON pv_asg.page_id = p.id
 AND pv_asg.property_id = '20000000-0000-4000-8000-000000000206' -- Tasks.Assignee
JOIN `users` u
  ON u.id = pv_asg.val_user_id
LEFT JOIN `property_values` pv_hr
  ON pv_hr.page_id = p.id
 AND pv_hr.property_id = '20000000-0000-4000-8000-000000000209' -- Tasks.Estimated Hours
WHERE p.database_id = '10000000-0000-4000-8000-000000000002'
  AND p.is_deleted = 0
GROUP BY u.id, u.full_name
ORDER BY total_estimated_hours DESC;

-- 5. ROLLUP TỰ ĐỘNG TÍNH % HOÀN THÀNH CỦA TỪNG PROJECT
-- (Percent per group -> Complete)
SELECT
  proj.task_code AS project_code,
  proj.title     AS project_name,
  COUNT(t.id)    AS total_tasks,
  SUM(CASE WHEN pv_st.val_status_group = 'complete' THEN 1 ELSE 0 END) AS completed_tasks,
  COALESCE(
    ROUND(
      100.0 * SUM(CASE WHEN pv_st.val_status_group = 'complete' THEN 1 ELSE 0 END)
      / NULLIF(COUNT(t.id), 0),
      1
    ),
    0.0
  ) AS completion_percent
FROM `pages` proj
LEFT JOIN `page_relations` pr
  ON pr.target_page_id = proj.id
 AND pr.relation_property_id = '20000000-0000-4000-8000-000000000211' -- Tasks.Project relation
LEFT JOIN `pages` t
  ON t.id = pr.source_page_id AND t.is_deleted = 0
LEFT JOIN `property_values` pv_st
  ON pv_st.page_id = t.id
 AND pv_st.property_id = '20000000-0000-4000-8000-000000000203'       -- Tasks.Status
WHERE proj.database_id = '10000000-0000-4000-8000-000000000001'       -- Database Projects
GROUP BY proj.id, proj.task_code, proj.title
ORDER BY proj.task_seq;

-- 6. TRUY VẤN CÂY PHÂN CẤP SUB-ITEMS BẰNG RECURSIVE CTE
-- 6a. Toàn bộ cây phân cấp Sub-items trong Database Tasks
WITH RECURSIVE task_tree AS (
  SELECT
    id, task_code, title, parent_page_id,
    0 AS depth,
    CAST(task_code AS CHAR(500)) AS hierarchy_path
  FROM `pages`
  WHERE database_id = '10000000-0000-4000-8000-000000000002'
    AND parent_page_id IS NULL
    AND is_deleted = 0
  UNION ALL
  SELECT
    c.id, c.task_code, c.title, c.parent_page_id,
    p.depth + 1,
    CONCAT(p.hierarchy_path, ' -> ', c.task_code)
  FROM `pages` c
  JOIN task_tree p ON c.parent_page_id = p.id
  WHERE c.is_deleted = 0 AND p.depth < 10
)
SELECT depth, hierarchy_path, title
FROM task_tree
WHERE depth > 0
ORDER BY hierarchy_path;

-- 6b. Trả về toàn bộ cây con của 1 Task cụ thể (VD: TASK-34 -> TASK-35 -> TASK-36, 3 cấp)
WITH RECURSIVE subtree AS (
  SELECT
    id, task_code, title, parent_page_id,
    0 AS depth,
    CAST(task_code AS CHAR(500)) AS path
  FROM `pages`
  WHERE id = '30000200-0000-4000-8000-000000000034'
    AND is_deleted = 0
  UNION ALL
  SELECT
    c.id, c.task_code, c.title, c.parent_page_id,
    s.depth + 1,
    CONCAT(s.path, ' -> ', c.task_code)
  FROM `pages` c
  JOIN subtree s ON c.parent_page_id = s.id
  WHERE c.is_deleted = 0 AND s.depth < 10
)
SELECT depth, task_code, path, title
FROM subtree
ORDER BY depth, task_code;

-- 7. DANH SÁCH DEPENDENCIES BLOCKING -> BLOCKED BY TRÊN TIMELINE
SELECT
  p1.task_code AS blocking_code,
  p1.title     AS blocking_task,
  d1.val_date_end   AS blocking_end,
  td.dependency_type,
  p2.task_code AS blocked_code,
  p2.title     AS blocked_task,
  d2.val_date_start AS blocked_start,
  CASE
    WHEN d1.val_date_end > d2.val_date_start THEN 'OVERLAP_NEED_SHIFT'
    ELSE 'OK'
  END AS schedule_status
FROM `task_dependencies` td
JOIN `pages` p1 ON p1.id = td.blocking_page_id
JOIN `pages` p2 ON p2.id = td.blocked_page_id
LEFT JOIN `property_values` d1
  ON d1.page_id = p1.id AND d1.property_id = '20000000-0000-4000-8000-000000000207'
LEFT JOIN `property_values` d2
  ON d2.page_id = p2.id AND d2.property_id = '20000000-0000-4000-8000-000000000207'
ORDER BY p1.task_seq, p2.task_seq;

-- 8. KIỂM TRA LỊCH CHẠY ĐỊNH KỲ & AUTOMATION LOGS
SELECT
  rs.id,
  dt.name AS template_name,
  rs.frequency,
  rs.days_of_week,
  rs.run_time,
  rs.next_run_at,
  rs.is_active
FROM `recurring_schedules` rs
JOIN `database_templates` dt ON dt.id = rs.template_id
WHERE rs.is_active = 1
ORDER BY rs.next_run_at ASC;

SELECT
  da.name AS automation_name,
  ael.correlation_id,
  ael.recursion_depth,
  ael.status,
  ael.executed_at
FROM `automation_execution_logs` ael
JOIN `database_automations` da ON da.id = ael.automation_id
ORDER BY ael.executed_at DESC;

-- 9. EXPLAIN KIỂM ĐỊNH SỬ DỤNG INDEX TRÊN PROPERTY_VALUES & CRON
-- 9a. Lọc theo option (idx_pv_prop_option)
EXPLAIN
SELECT page_id
FROM `property_values`
WHERE property_id = '20000000-0000-4000-8000-000000000204'
  AND val_option_id = 'pri_high';

-- 9b. Lọc theo ngày (idx_pv_prop_date)
EXPLAIN
SELECT page_id, val_date_start
FROM `property_values`
WHERE property_id = '20000000-0000-4000-8000-000000000207'
  AND val_date_start <= '2026-12-04 23:59:59';

-- 9c. Lọc theo số (idx_pv_prop_number)
EXPLAIN
SELECT page_id, val_number
FROM `property_values`
WHERE property_id = '20000000-0000-4000-8000-000000000209'
  AND val_number >= 10.0;

-- 9d. Truy vấn "lịch đến hạn" cho Cron Worker (idx_recurring_worker_due)
EXPLAIN
SELECT id, database_id, template_id, next_run_at
FROM `recurring_schedules`
WHERE is_active = 1
  AND next_run_at <= '2026-12-10 00:00:00'
ORDER BY next_run_at ASC;
