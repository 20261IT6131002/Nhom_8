-- DATABASE ARCHITECT — MYSQL 8.0+ SCHEMA (DDL)
-- Đề tài: Hệ thống Quản lý Công việc & Cơ sở dữ liệu Động (Notion-like)
-- Phạm vi:,,,,
-- Yêu cầu phiên bản: MySQL 8.0.17+ (hỗ trợ JSON, Multi-Valued Indexes,
-- Generated Columns, CHECK constraints, Recursive CTE)

SET NAMES utf8mb4;
SET TIME_ZONE = '+07:00';
SET FOREIGN_KEY_CHECKS = 0;

CREATE DATABASE IF NOT EXISTS `task_workspace_db`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;

USE `task_workspace_db`;

-- 0. NHÓM BẢNG NỀN TẢNG (USERS & WORKSPACES)
-- Hỗ trợ khóa ngoại người dùng, phân quyền & bộ lọc động "Me"

DROP TABLE IF EXISTS `automation_execution_logs`;
DROP TABLE IF EXISTS `database_automations`;
DROP TABLE IF EXISTS `recurring_schedules`;
DROP TABLE IF EXISTS `database_templates`;
DROP TABLE IF EXISTS `task_dependencies`;
DROP TABLE IF EXISTS `page_relations`;
DROP TABLE IF EXISTS `database_views`;
DROP TABLE IF EXISTS `page_blocks`;
DROP TABLE IF EXISTS `property_values`;
DROP TABLE IF EXISTS `pages`;
DROP TABLE IF EXISTS `property_definitions`;
DROP TABLE IF EXISTS `databases`;
DROP TABLE IF EXISTS `workspace_members`;
DROP TABLE IF EXISTS `workspaces`;
DROP TABLE IF EXISTS `users`;

CREATE TABLE `users` (
  `id`          CHAR(36)     NOT NULL COMMENT 'UUID v4 định danh người dùng',
  `full_name`   VARCHAR(120) NOT NULL,
  `email`       VARCHAR(191) NOT NULL,
  `avatar_url`  VARCHAR(500) NULL,
  `role`        ENUM('owner', 'admin', 'member', 'viewer') NOT NULL DEFAULT 'member',
  `timezone`    VARCHAR(64)  NOT NULL DEFAULT 'Asia/Ho_Chi_Minh',
  `is_active`   TINYINT      NOT NULL DEFAULT 1,
  `created_at`  DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at`  DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_users_email` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
  COMMENT='Danh sách người dùng hệ thống';

CREATE TABLE `workspaces` (
  `id`          CHAR(36)     NOT NULL,
  `name`        VARCHAR(150) NOT NULL,
  `slug`        VARCHAR(100) NOT NULL,
  `owner_id`    CHAR(36)     NOT NULL,
  `created_at`  DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at`  DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_workspaces_slug` (`slug`),
  KEY `idx_workspaces_owner` (`owner_id`),
  CONSTRAINT `fk_workspaces_owner`
    FOREIGN KEY (`owner_id`) REFERENCES `users` (`id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
  COMMENT='Không gian làm việc chứa các Database và Dashboard';

CREATE TABLE `workspace_members` (
  `workspace_id` CHAR(36)    NOT NULL,
  `user_id`      CHAR(36)    NOT NULL,
  `role`         ENUM('owner', 'admin', 'member', 'guest') NOT NULL DEFAULT 'member',
  `joined_at`    DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`workspace_id`, `user_id`),
  KEY `idx_wm_user` (`user_id`),
  CONSTRAINT `fk_wm_workspace`
    FOREIGN KEY (`workspace_id`) REFERENCES `workspaces` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_wm_user`
    FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
  COMMENT='Thành viên thuộc không gian làm việc';

-- 1. NHÓM BẢNG LÕI (: Lõi Database Động & Kiến trúc "Task-as-a-Page")
-- Gồm: databases, property_definitions, pages, property_values, page_blocks

CREATE TABLE `databases` (
  `id`                    CHAR(36)     NOT NULL,
  `workspace_id`          CHAR(36)     NOT NULL,
  `name`                  VARCHAR(200) NOT NULL,
  `description`           TEXT         NULL,
  `icon`                  VARCHAR(64)  NULL,
  `cover_url`             VARCHAR(500) NULL,
  `id_prefix`             VARCHAR(20)  NOT NULL DEFAULT 'TASK' COMMENT 'Tiền tố mã định danh tự tăng (US-01.1: TASK-1)',
  `id_sequence`           INT UNSIGNED NOT NULL DEFAULT 0      COMMENT 'Bộ đếm tự tăng cho thuộc tính ID',
  `sub_items_enabled`     TINYINT      NOT NULL DEFAULT 0      COMMENT 'Kích hoạt phân rã Sub-items (US-04.2)',
  `dependencies_enabled`  TINYINT      NOT NULL DEFAULT 0      COMMENT 'Kích hoạt Dependencies Blocking/Blocked by (US-04.2)',
  `dependency_shift_mode` ENUM('shift_only_overlap', 'shift_always', 'do_not_shift')
                                       NOT NULL DEFAULT 'shift_only_overlap' COMMENT 'Cơ chế tự tịnh tiến ngày (UC-04.2)',
  `is_deleted`            TINYINT      NOT NULL DEFAULT 0      COMMENT 'Xóa mềm (UC-02.2 E1: khôi phục nguồn Linked View)',
  `deleted_at`            DATETIME(3)  NULL,
  `created_by`            CHAR(36)     NOT NULL,
  `created_at`            DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at`            DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  KEY `idx_databases_ws_active` (`workspace_id`, `is_deleted`),
  KEY `idx_databases_creator` (`created_by`),
  CONSTRAINT `fk_databases_workspace`
    FOREIGN KEY (`workspace_id`) REFERENCES `workspaces` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_databases_creator`
    FOREIGN KEY (`created_by`) REFERENCES `users` (`id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
  COMMENT='Định nghĩa từng Database động (Projects, Tasks, Bug Tracker...)';

CREATE TABLE `property_definitions` (
  `id`             CHAR(36)     NOT NULL,
  `database_id`    CHAR(36)     NOT NULL,
  `name`           VARCHAR(150) NOT NULL,
  `slug`           VARCHAR(150) NOT NULL COMMENT 'Khóa kỹ thuật duy nhất trong phạm vi 1 Database',
  `type`           ENUM(
                     'title', 'status', 'select', 'multi_select',
                     'date', 'person', 'number', 'checkbox', 'id',
                     'relation', 'rollup', 'text', 'url',
                     'created_time', 'last_edited_time'
                   ) NOT NULL,
  `is_system`      TINYINT      NOT NULL DEFAULT 0 COMMENT '1 = thuộc tính hệ thống không thể xóa (ví dụ cột Title gốc)',
  `is_required`    TINYINT      NOT NULL DEFAULT 0,
  `position`       INT          NOT NULL DEFAULT 0,
  `config`         JSON         NOT NULL COMMENT 'Cấu hình options Status (3 nhóm), Select, Date, Relation, Rollup...',
-- Cột sinh tự động đảm bảo mỗi Database chỉ có DUY NHẤT 1 thuộc tính type = title ( AC1)
  `title_guard`    TINYINT      GENERATED ALWAYS AS (IF(`type` = 'title', 1, NULL)) STORED,
  `created_at`     DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at`     DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_prop_def_db_slug` (`database_id`, `slug`),
  UNIQUE KEY `uq_prop_def_one_title` (`database_id`, `title_guard`),
  KEY `idx_prop_def_db_pos` (`database_id`, `position`),
  KEY `idx_prop_def_type` (`database_id`, `type`),
  CONSTRAINT `fk_prop_def_database`
    FOREIGN KEY (`database_id`) REFERENCES `databases` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
  COMMENT='Schema thuộc tính động cho từng Database (EP-01, EP-04)';

CREATE TABLE `pages` (
  `id`             CHAR(36)       NOT NULL,
  `workspace_id`   CHAR(36)       NOT NULL,
  `database_id`    CHAR(36)       NULL     COMMENT 'NULL nếu là trang Dashboard độc lập chứa Linked Views (US-02.2)',
  `parent_page_id` CHAR(36)       NULL     COMMENT 'EP-04: Tự tham chiếu phân cấp Sub-items nhiều cấp (US-04.2)',
  `page_kind`      ENUM('record', 'dashboard', 'template_page') NOT NULL DEFAULT 'record',
  `title`          VARCHAR(500)   NOT NULL DEFAULT '',
  `task_code`      VARCHAR(40)    NULL     COMMENT 'Mã định danh tăng dần kèm tiền tố (VD: TASK-1, PROJ-1)',
  `task_seq`       INT UNSIGNED   NULL     COMMENT 'Số thứ tự nội bộ trong Database',
  `icon`           VARCHAR(64)    NULL,
  `cover_url`      VARCHAR(500)   NULL,
  `sort_order`     DECIMAL(18,6)  NOT NULL DEFAULT 1000.000000 COMMENT 'Fractional indexing hỗ trợ kéo thả',
  `is_archived`    TINYINT        NOT NULL DEFAULT 0,
  `is_deleted`     TINYINT        NOT NULL DEFAULT 0,
  `deleted_at`     DATETIME(3)    NULL,
  `created_by`     CHAR(36)       NOT NULL,
  `updated_by`     CHAR(36)       NULL,
  `created_at`     DATETIME(3)    NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at`     DATETIME(3)    NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_pages_db_task_code` (`database_id`, `task_code`),
  KEY `idx_pages_db_active` (`database_id`, `is_deleted`, `is_archived`, `sort_order`),
  KEY `idx_pages_parent` (`parent_page_id`),
  KEY `idx_pages_ws_kind` (`workspace_id`, `page_kind`, `is_deleted`),
  KEY `idx_pages_creator` (`created_by`),
  FULLTEXT KEY `ftx_pages_title` (`title`),
  CONSTRAINT `fk_pages_workspace`
    FOREIGN KEY (`workspace_id`) REFERENCES `workspaces` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_pages_database`
    FOREIGN KEY (`database_id`) REFERENCES `databases` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_pages_parent`
    FOREIGN KEY (`parent_page_id`) REFERENCES `pages` (`id`)
    ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT `fk_pages_creator`
    FOREIGN KEY (`created_by`) REFERENCES `users` (`id`)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_pages_updater`
    FOREIGN KEY (`updated_by`) REFERENCES `users` (`id`)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
  COMMENT='Mỗi bản ghi Task/Project là 1 Page đầy đủ; đồng thời lưu Dashboard & cây Sub-items';

CREATE TABLE `property_values` (
  `id`               CHAR(36)      NOT NULL,
  `page_id`          CHAR(36)      NOT NULL,
  `property_id`      CHAR(36)      NOT NULL,
  `value_json`       JSON          NOT NULL COMMENT 'Payload chuẩn hóa theo kiểu thuộc tính',
-- Cột thời gian tường minh để quét Range B-Tree Index cho Filter ngày tương đối (Today, Next 7 days...)
  `val_date_start`   DATETIME(3)   NULL     COMMENT 'Ngày bắt đầu / Due Date (đồng bộ với value_json.$.start)',
  `val_date_end`     DATETIME(3)   NULL     COMMENT 'Ngày kết thúc nếu bật End date (đồng bộ với value_json.$.end)',
-- Cột sinh tự động (Generated Columns) từ JSON để đánh B-Tree Index tốc độ cao trên MySQL 8.0+
-- Kiểm tra JSON_TYPE trước khi trích xuất để giá trị JSON null không biến thành chuỗi 'null' hay lỗi CAST (Error 1292)
  `val_text`         VARCHAR(255)  GENERATED ALWAYS AS (
                       CASE
                         WHEN JSON_TYPE(JSON_EXTRACT(`value_json`, '$.text')) = 'STRING'
                         THEN LEFT(JSON_UNQUOTE(JSON_EXTRACT(`value_json`, '$.text')), 255)
                         ELSE NULL
                       END
                     ) STORED,
  `val_number`       DECIMAL(18,4) GENERATED ALWAYS AS (
                       CASE
                         WHEN JSON_TYPE(JSON_EXTRACT(`value_json`, '$.number')) IN ('INTEGER', 'DOUBLE', 'DECIMAL')
                         THEN CAST(JSON_UNQUOTE(JSON_EXTRACT(`value_json`, '$.number')) AS DECIMAL(18,4))
                         ELSE NULL
                       END
                     ) STORED,
  `val_bool`         TINYINT       GENERATED ALWAYS AS (
                       CASE
                         WHEN JSON_TYPE(JSON_EXTRACT(`value_json`, '$.checked')) = 'BOOLEAN'
                         THEN IF(JSON_EXTRACT(`value_json`, '$.checked') = TRUE, 1, 0)
                         ELSE NULL
                       END
                     ) STORED,
  `val_option_id`    VARCHAR(64)   GENERATED ALWAYS AS (
                       CASE
                         WHEN JSON_TYPE(JSON_EXTRACT(`value_json`, '$.option_id')) = 'STRING'
                         THEN JSON_UNQUOTE(JSON_EXTRACT(`value_json`, '$.option_id'))
                         ELSE NULL
                       END
                     ) STORED,
  `val_status_group` VARCHAR(32)   GENERATED ALWAYS AS (
                       CASE
                         WHEN JSON_TYPE(JSON_EXTRACT(`value_json`, '$.group')) = 'STRING'
                         THEN JSON_UNQUOTE(JSON_EXTRACT(`value_json`, '$.group'))
                         ELSE NULL
                       END
                     ) STORED,
  `val_user_id`      CHAR(36)      GENERATED ALWAYS AS (
                       CASE
                         WHEN JSON_TYPE(JSON_EXTRACT(`value_json`, '$.user_id')) = 'STRING'
                         THEN JSON_UNQUOTE(JSON_EXTRACT(`value_json`, '$.user_id'))
                         ELSE NULL
                       END
                     ) STORED,
  `updated_at`       DATETIME(3)   NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_pv_page_prop` (`page_id`, `property_id`),
  KEY `idx_pv_prop_option` (`property_id`, `val_option_id`),
  KEY `idx_pv_prop_status_group` (`property_id`, `val_status_group`),
  KEY `idx_pv_prop_number` (`property_id`, `val_number`),
  KEY `idx_pv_prop_bool` (`property_id`, `val_bool`),
  KEY `idx_pv_prop_user` (`property_id`, `val_user_id`),
  KEY `idx_pv_prop_date` (`property_id`, `val_date_start`, `val_date_end`),
  KEY `idx_pv_prop_text` (`property_id`, `val_text`),
-- Multi-Valued Indexes (MySQL 8.0.17+): thay thế tương đương GIN Index cho mảng JSONB bên PostgreSQL
  KEY `idx_pv_mv_option_ids` ((CAST(`value_json`->'$.option_ids' AS CHAR(64) ARRAY))),
  KEY `idx_pv_mv_user_ids`   ((CAST(`value_json`->'$.user_ids'   AS CHAR(36) ARRAY))),
  CONSTRAINT `fk_pv_page`
    FOREIGN KEY (`page_id`) REFERENCES `pages` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_pv_property`
    FOREIGN KEY (`property_id`) REFERENCES `property_definitions` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
  COMMENT='Giá trị thuộc tính động (Hybrid EAV + JSON + Generated/Multi-Valued Indexes)';

CREATE TABLE `page_blocks` (
  `id`              CHAR(36)      NOT NULL,
  `page_id`         CHAR(36)      NOT NULL,
  `parent_block_id` CHAR(36)      NULL     COMMENT 'Khối cha (hỗ trợ lồng khối trong Toggle / List)',
  `block_type`      ENUM(
                      'paragraph', 'heading_1', 'heading_2', 'heading_3',
                      'to_do', 'bulleted_list', 'numbered_list', 'toggle',
                      'callout', 'divider', 'image', 'file', 'linked_database'
                    ) NOT NULL DEFAULT 'paragraph',
  `content`         JSON          NOT NULL COMMENT 'Nội dung khối: text, checked, file_url, linked_view_id...',
  `position`        DECIMAL(18,6) NOT NULL DEFAULT 1000.000000,
  `created_by`      CHAR(36)      NULL,
  `created_at`      DATETIME(3)   NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at`      DATETIME(3)   NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  KEY `idx_blocks_page_order` (`page_id`, `parent_block_id`, `position`),
  KEY `idx_blocks_type` (`page_id`, `block_type`),
  CONSTRAINT `fk_blocks_page`
    FOREIGN KEY (`page_id`) REFERENCES `pages` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_blocks_parent`
    FOREIGN KEY (`parent_block_id`) REFERENCES `page_blocks` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_blocks_creator`
    FOREIGN KEY (`created_by`) REFERENCES `users` (`id`)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
  COMMENT='Các khối nội dung thân trang Task (US-01.2) và khối nhúng Linked View (US-02.2)';

-- 2. NHÓM BẢNG GÓC NHÌN ( &: Multi-View, Linked View, Filter/Sort/Group)

CREATE TABLE `database_views` (
  `id`               CHAR(36)     NOT NULL,
  `database_id`      CHAR(36)     NOT NULL COMMENT 'Trỏ trực tiếp về ID Database nguồn dữ liệu',
  `host_page_id`     CHAR(36)     NULL     COMMENT 'NULL = View gốc; có giá trị = Linked View nhúng trên Dashboard (US-02.2)',
  `is_linked_view`   TINYINT      NOT NULL DEFAULT 0,
  `name`             VARCHAR(150) NOT NULL,
  `layout_type`      ENUM('table', 'board', 'timeline', 'calendar', 'list') NOT NULL DEFAULT 'table',
  `position`         INT          NOT NULL DEFAULT 0,
  `is_default`       TINYINT      NOT NULL DEFAULT 0,
  `view_config`      JSON         NOT NULL COMMENT 'Properties visibility, column widths, date_property_id, open_mode...',
  `filter_config`    JSON         NULL     COMMENT 'EP-03: Cây điều kiện Filter AST (AND/OR lồng nhau, $ME, relative dates)',
  `sort_config`      JSON         NULL     COMMENT 'EP-03: Mảng sắp xếp đa tầng Multi-level Sort',
  `group_config`     JSON         NULL     COMMENT 'EP-03: Cấu hình gom nhóm (property_id, hide_empty_groups...)',
  `aggregate_config` JSON         NULL     COMMENT 'EP-03: Hàm tính toán chân cột (sum, avg, count_all, percent_not_empty...)',
  `created_by`       CHAR(36)     NOT NULL,
  `created_at`       DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at`       DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  KEY `idx_views_db_pos` (`database_id`, `is_linked_view`, `position`),
  KEY `idx_views_host_page` (`host_page_id`, `position`),
  CONSTRAINT `fk_views_database`
    FOREIGN KEY (`database_id`) REFERENCES `databases` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_views_host_page`
    FOREIGN KEY (`host_page_id`) REFERENCES `pages` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_views_creator`
    FOREIGN KEY (`created_by`) REFERENCES `users` (`id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
  COMMENT='Cấu hình góc nhìn đa dạng (Table/Board/Timeline/Calendar/List) & Linked Views';

-- 3. NHÓM BẢNG QUAN HỆ (: Relation/Rollup, Sub-items & Dependencies)
-- Lưu ý: Cột tự tham chiếu parent_page_id đã được thiết kế trên bảng `pages`

CREATE TABLE `page_relations` (
  `id`                   CHAR(36)    NOT NULL,
  `relation_property_id` CHAR(36)    NOT NULL COMMENT 'ID của property_definitions có type = relation',
  `source_page_id`       CHAR(36)    NOT NULL COMMENT 'Bản ghi nguồn (ví dụ: Task)',
  `target_page_id`       CHAR(36)    NOT NULL COMMENT 'Bản ghi đích (ví dụ: Project)',
  `position`             INT         NOT NULL DEFAULT 0,
  `created_at`           DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_page_rel_unique` (`relation_property_id`, `source_page_id`, `target_page_id`),
  KEY `idx_rel_source` (`source_page_id`, `relation_property_id`),
  KEY `idx_rel_target` (`target_page_id`, `relation_property_id`),
  CONSTRAINT `fk_rel_property`
    FOREIGN KEY (`relation_property_id`) REFERENCES `property_definitions` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_rel_source_page`
    FOREIGN KEY (`source_page_id`) REFERENCES `pages` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_rel_target_page`
    FOREIGN KEY (`target_page_id`) REFERENCES `pages` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
  COMMENT='Liên kết chéo 1-nhiều / nhiều-nhiều giữa 2 Database & nguồn tính Rollup (US-04.1)';

CREATE TABLE `task_dependencies` (
  `id`               CHAR(36)    NOT NULL,
  `database_id`      CHAR(36)    NOT NULL,
  `blocking_page_id` CHAR(36)    NOT NULL COMMENT 'Công việc chặn (Task A.1)',
  `blocked_page_id`  CHAR(36)    NOT NULL COMMENT 'Công việc bị chặn (Task A.2)',
  `dependency_type`  ENUM('finish_to_start', 'start_to_start', 'finish_to_finish', 'start_to_finish')
                                 NOT NULL DEFAULT 'finish_to_start',
  `lag_days`         INT         NOT NULL DEFAULT 0 COMMENT 'Độ trễ (ngày) giữa 2 công việc',
  `created_by`       CHAR(36)    NULL,
  `created_at`       DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_task_dep_pair` (`blocking_page_id`, `blocked_page_id`),
  KEY `idx_dep_blocked` (`blocked_page_id`),
  KEY `idx_dep_database` (`database_id`),
  CONSTRAINT `fk_dep_database`
    FOREIGN KEY (`database_id`) REFERENCES `databases` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_dep_blocking`
    FOREIGN KEY (`blocking_page_id`) REFERENCES `pages` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_dep_blocked`
    FOREIGN KEY (`blocked_page_id`) REFERENCES `pages` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_dep_creator`
    FOREIGN KEY (`created_by`) REFERENCES `users` (`id`)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
  COMMENT='Quan hệ phụ thuộc Blocking / Blocked by cho Gantt Timeline & Auto-shift dates (US-04.2)';

-- 4. NHÓM BẢNG TỰ ĐỘNG HÓA (: Templates, Recurring Tasks & Automations)

CREATE TABLE `database_templates` (
  `id`                 CHAR(36)     NOT NULL,
  `database_id`        CHAR(36)     NOT NULL,
  `name`               VARCHAR(200) NOT NULL,
  `icon`               VARCHAR(64)  NULL,
  `is_default`         TINYINT      NOT NULL DEFAULT 0 COMMENT 'UC-05.1 A1: Tự áp dụng khi bấm nút + New',
  `default_properties` JSON         NOT NULL COMMENT 'Map {property_id: value_json} điền sẵn khi tạo từ mẫu',
  `template_blocks`    JSON         NOT NULL COMMENT 'Mảng cấu trúc page_blocks sao chép sang Task mới',
  `created_by`         CHAR(36)     NOT NULL,
  `created_at`         DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at`         DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  KEY `idx_templates_db_default` (`database_id`, `is_default`),
  CONSTRAINT `fk_templates_database`
    FOREIGN KEY (`database_id`) REFERENCES `databases` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_templates_creator`
    FOREIGN KEY (`created_by`) REFERENCES `users` (`id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
  COMMENT='Mẫu công việc có sẵn thuộc tính & checklist nội dung (US-05.1)';

CREATE TABLE `recurring_schedules` (
  `id`             CHAR(36)          NOT NULL,
  `database_id`    CHAR(36)          NOT NULL,
  `template_id`    CHAR(36)          NOT NULL,
  `frequency`      ENUM('daily', 'weekly', 'monthly', 'yearly') NOT NULL,
  `interval_value` SMALLINT UNSIGNED NOT NULL DEFAULT 1,
  `days_of_week`   JSON              NULL COMMENT 'VD: ["MON"] hoặc ["MON","WED","FRI"] khi frequency = weekly',
  `day_of_month`   TINYINT UNSIGNED  NULL COMMENT '1..31 khi frequency = monthly/yearly',
  `month_of_year`  TINYINT UNSIGNED  NULL COMMENT '1..12 khi frequency = yearly',
  `run_time`       TIME              NOT NULL DEFAULT '08:30:00',
  `timezone`       VARCHAR(64)       NOT NULL DEFAULT 'Asia/Ho_Chi_Minh',
  `is_active`      TINYINT           NOT NULL DEFAULT 1,
  `next_run_at`    DATETIME(3)       NOT NULL COMMENT 'Thời điểm chạy tiếp theo để Cron Worker TV-05 quét',
  `last_run_at`    DATETIME(3)       NULL,
  `created_by`     CHAR(36)          NOT NULL,
  `created_at`     DATETIME(3)       NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at`     DATETIME(3)       NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  KEY `idx_recurring_worker_due` (`is_active`, `next_run_at`),
  KEY `idx_recurring_db` (`database_id`),
  KEY `idx_recurring_template` (`template_id`),
  CONSTRAINT `fk_recurring_database`
    FOREIGN KEY (`database_id`) REFERENCES `databases` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_recurring_template`
    FOREIGN KEY (`template_id`) REFERENCES `database_templates` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_recurring_creator`
    FOREIGN KEY (`created_by`) REFERENCES `users` (`id`)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `chk_recurring_interval`
    CHECK (`interval_value` >= 1),
  CONSTRAINT `chk_recurring_dom`
    CHECK (`day_of_month` IS NULL OR (`day_of_month` BETWEEN 1 AND 31)),
  CONSTRAINT `chk_recurring_moy`
    CHECK (`month_of_year` IS NULL OR (`month_of_year` BETWEEN 1 AND 12))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
  COMMENT='Lịch trình tự động sinh Task định kỳ từ Template (US-05.1, UC-05.1)';

CREATE TABLE `database_automations` (
  `id`                  CHAR(36)         NOT NULL,
  `database_id`         CHAR(36)         NOT NULL,
  `name`                VARCHAR(200)     NOT NULL,
  `description`         VARCHAR(500)     NULL,
  `is_active`           TINYINT          NOT NULL DEFAULT 1,
  `trigger_type`        ENUM('page_added', 'property_edited') NOT NULL,
  `trigger_config`      JSON             NOT NULL COMMENT 'Điều kiện kích hoạt: property_id, operator, target value',
  `actions_config`      JSON             NOT NULL COMMENT 'Danh sách hành động: edit_property, add_page_to, edit_pages_in',
  `max_recursion_depth` TINYINT UNSIGNED NOT NULL DEFAULT 3 COMMENT 'UC-05.2 E1: Giới hạn độ sâu chống lặp vô tận',
  `execution_count`     INT UNSIGNED     NOT NULL DEFAULT 0,
  `last_triggered_at`   DATETIME(3)      NULL,
  `created_by`          CHAR(36)         NOT NULL,
  `created_at`          DATETIME(3)      NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at`          DATETIME(3)      NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  KEY `idx_auto_db_active_trigger` (`database_id`, `is_active`, `trigger_type`),
  CONSTRAINT `fk_auto_database`
    FOREIGN KEY (`database_id`) REFERENCES `databases` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_auto_creator`
    FOREIGN KEY (`created_by`) REFERENCES `users` (`id`)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `chk_auto_recursion`
    CHECK (`max_recursion_depth` BETWEEN 1 AND 10)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
  COMMENT='Quy tắc tự động hóa Trigger -> Action trên Database (US-05.2)';

CREATE TABLE `automation_execution_logs` (
  `id`              BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT,
  `automation_id`   CHAR(36)         NOT NULL,
  `trigger_page_id` CHAR(36)         NULL,
  `correlation_id`  CHAR(36)         NOT NULL COMMENT 'Mã định danh chuỗi sự kiện để theo dõi độ sâu đệ quy',
  `recursion_depth` TINYINT UNSIGNED NOT NULL DEFAULT 1,
  `status`          ENUM('success', 'skipped_loop_limit', 'failed') NOT NULL,
  `error_message`   TEXT             NULL,
  `executed_at`     DATETIME(3)      NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  KEY `idx_auto_logs_corr` (`correlation_id`, `recursion_depth`),
  KEY `idx_auto_logs_auto_time` (`automation_id`, `executed_at`),
  KEY `idx_auto_logs_page` (`trigger_page_id`),
  CONSTRAINT `fk_auto_logs_automation`
    FOREIGN KEY (`automation_id`) REFERENCES `database_automations` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_auto_logs_page`
    FOREIGN KEY (`trigger_page_id`) REFERENCES `pages` (`id`)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
  COMMENT='Nhật ký thực thi & kiểm soát ngắt mạch chống lặp vô tận (UC-05.2 E1)';

-- 5. TRIGGERS: TỰ ĐỘNG SINH MÃ TASK ID & CHẶN TỰ THAM CHIẾU (MySQL 8.0+)
-- (Thay thế CHECK trên cột FK để tránh lỗi MySQL Error 3823)

DELIMITER $$

DROP TRIGGER IF EXISTS `trg_pages_before_insert`$$
CREATE TRIGGER `trg_pages_before_insert`
BEFORE INSERT ON `pages`
FOR EACH ROW
BEGIN
  DECLARE v_prefix VARCHAR(20);
  DECLARE v_next_seq INT UNSIGNED;

  IF NEW.`parent_page_id` IS NOT NULL AND NEW.`parent_page_id` = NEW.`id` THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'A page cannot reference itself as parent_page_id';
  END IF;

  IF NEW.`page_kind` = 'record' AND NEW.`database_id` IS NOT NULL AND (NEW.`task_code` IS NULL OR NEW.`task_code` = '') THEN
    UPDATE `databases`
       SET `id_sequence` = `id_sequence` + 1
     WHERE `id` = NEW.`database_id`;

    SELECT `id_prefix`, `id_sequence`
      INTO v_prefix, v_next_seq
      FROM `databases`
     WHERE `id` = NEW.`database_id`;

    SET NEW.`task_seq`  = v_next_seq;
    SET NEW.`task_code` = CONCAT(v_prefix, '-', v_next_seq);
  END IF;
END$$

DROP TRIGGER IF EXISTS `trg_pages_before_update`$$
CREATE TRIGGER `trg_pages_before_update`
BEFORE UPDATE ON `pages`
FOR EACH ROW
BEGIN
  IF NEW.`parent_page_id` IS NOT NULL AND NEW.`parent_page_id` = NEW.`id` THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'A page cannot reference itself as parent_page_id';
  END IF;
END$$

DROP TRIGGER IF EXISTS `trg_page_blocks_before_insert`$$
CREATE TRIGGER `trg_page_blocks_before_insert`
BEFORE INSERT ON `page_blocks`
FOR EACH ROW
BEGIN
  IF NEW.`parent_block_id` IS NOT NULL AND NEW.`parent_block_id` = NEW.`id` THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'A block cannot reference itself as parent_block_id';
  END IF;
END$$

DROP TRIGGER IF EXISTS `trg_page_blocks_before_update`$$
CREATE TRIGGER `trg_page_blocks_before_update`
BEFORE UPDATE ON `page_blocks`
FOR EACH ROW
BEGIN
  IF NEW.`parent_block_id` IS NOT NULL AND NEW.`parent_block_id` = NEW.`id` THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'A block cannot reference itself as parent_block_id';
  END IF;
END$$

DROP TRIGGER IF EXISTS `trg_page_relations_before_insert`$$
CREATE TRIGGER `trg_page_relations_before_insert`
BEFORE INSERT ON `page_relations`
FOR EACH ROW
BEGIN
  IF NEW.`source_page_id` = NEW.`target_page_id` THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'source_page_id and target_page_id cannot be the same page';
  END IF;
END$$

DROP TRIGGER IF EXISTS `trg_page_relations_before_update`$$
CREATE TRIGGER `trg_page_relations_before_update`
BEFORE UPDATE ON `page_relations`
FOR EACH ROW
BEGIN
  IF NEW.`source_page_id` = NEW.`target_page_id` THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'source_page_id and target_page_id cannot be the same page';
  END IF;
END$$

DROP TRIGGER IF EXISTS `trg_task_dependencies_before_insert`$$
CREATE TRIGGER `trg_task_dependencies_before_insert`
BEFORE INSERT ON `task_dependencies`
FOR EACH ROW
BEGIN
  IF NEW.`blocking_page_id` = NEW.`blocked_page_id` THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'A task cannot block itself';
  END IF;
END$$

DROP TRIGGER IF EXISTS `trg_task_dependencies_before_update`$$
CREATE TRIGGER `trg_task_dependencies_before_update`
BEFORE UPDATE ON `task_dependencies`
FOR EACH ROW
BEGIN
  IF NEW.`blocking_page_id` = NEW.`blocked_page_id` THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'A task cannot block itself';
  END IF;
END$$

DELIMITER ;

SET FOREIGN_KEY_CHECKS = 1;
