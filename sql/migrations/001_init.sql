-- Migration 001 — schema khởi tạo (bản nháp v0 do khung xương cung cấp).
-- Người phụ trách hoàn thiện: TV-01 (nhiệm vụ DB-01). Mọi thay đổi schema sau này
-- phải thêm file migration mới (002_..., 003_...), KHÔNG sửa file đã merge.
-- Yêu cầu: MySQL 8.0.17+.

CREATE TABLE users (
  id                     BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  username               VARCHAR(50)     NOT NULL,
  email                  VARCHAR(255)    NOT NULL,
  password_hash          VARCHAR(255)    NOT NULL COMMENT 'pbkdf2_sha256$iterations$salt_b64$hash_b64',
  display_name           VARCHAR(100)        NULL,
  failed_login_attempts  SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  locked_until           DATETIME            NULL,
  last_login_at          DATETIME            NULL,
  created_at             DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at             DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_users_username (username),
  UNIQUE KEY uq_users_email (email)
) ENGINE=InnoDB;

CREATE TABLE notebooks (
  id          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id     BIGINT UNSIGNED NOT NULL,
  name        VARCHAR(100)    NOT NULL,
  color       CHAR(7)             NULL COMMENT '#RRGGBB',
  sort_order  INT             NOT NULL DEFAULT 0,
  created_at  DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at  DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_notebooks_user_name (user_id, name),
  CONSTRAINT fk_notebooks_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE notes (
  id           BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id      BIGINT UNSIGNED NOT NULL,
  notebook_id  BIGINT UNSIGNED     NULL COMMENT 'NULL = chưa phân loại (Inbox)',
  title        VARCHAR(255)    NOT NULL DEFAULT '',
  content      MEDIUMTEXT      NOT NULL COMMENT 'Văn bản thuần/Markdown; repo luôn insert ''''',
  color        CHAR(7)             NULL COMMENT '#RRGGBB màu thẻ ghi chú',
  is_pinned    TINYINT(1)      NOT NULL DEFAULT 0,
  is_archived  TINYINT(1)      NOT NULL DEFAULT 0,
  deleted_at   DATETIME            NULL COMMENT 'NOT NULL = đang ở Thùng rác (soft delete)',
  created_at   DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at   DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_notes_list (user_id, deleted_at, is_archived, is_pinned, updated_at),
  KEY idx_notes_notebook (notebook_id),
  FULLTEXT KEY ft_notes_title_content (title, content),
  CONSTRAINT fk_notes_user     FOREIGN KEY (user_id)     REFERENCES users (id)     ON DELETE CASCADE,
  CONSTRAINT fk_notes_notebook FOREIGN KEY (notebook_id) REFERENCES notebooks (id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE tags (
  id          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id     BIGINT UNSIGNED NOT NULL,
  name        VARCHAR(50)     NOT NULL,
  color       CHAR(7)             NULL,
  created_at  DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_tags_user_name (user_id, name),
  CONSTRAINT fk_tags_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE note_tags (
  note_id  BIGINT UNSIGNED NOT NULL,
  tag_id   BIGINT UNSIGNED NOT NULL,
  PRIMARY KEY (note_id, tag_id),
  KEY idx_note_tags_tag (tag_id),
  CONSTRAINT fk_note_tags_note FOREIGN KEY (note_id) REFERENCES notes (id) ON DELETE CASCADE,
  CONSTRAINT fk_note_tags_tag  FOREIGN KEY (tag_id)  REFERENCES tags (id)  ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE note_versions (
  id          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  note_id     BIGINT UNSIGNED NOT NULL,
  version_no  INT UNSIGNED    NOT NULL,
  title       VARCHAR(255)    NOT NULL,
  content     MEDIUMTEXT      NOT NULL,
  created_at  DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_note_versions (note_id, version_no),
  CONSTRAINT fk_note_versions_note FOREIGN KEY (note_id) REFERENCES notes (id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE user_settings (
  user_id        BIGINT UNSIGNED NOT NULL,
  setting_key    VARCHAR(64)     NOT NULL,
  setting_value  JSON            NOT NULL,
  updated_at     DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (user_id, setting_key),
  CONSTRAINT fk_user_settings_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB;
