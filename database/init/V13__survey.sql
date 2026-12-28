-- ============================================================
-- 问卷功能（独立问卷模块）
-- 文件: V13__survey.sql
-- 说明:
--   1. 新增 survey / survey_question / survey_response / survey_answer 表；
--   2. 支持单选、多选、单行填空、多行文本四种基础题型；
--   3. 支持匿名/需登录填写、每人限填 1 次、起止时间和结果统计导出；
--   4. 可重复执行：使用 CREATE TABLE IF NOT EXISTS / INSERT IGNORE。
-- ============================================================

SET NAMES utf8mb4;
SET time_zone = '+08:00';
SET sql_mode = 'STRICT_TRANS_TABLES,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION,NO_ZERO_DATE,NO_ZERO_IN_DATE';

CREATE TABLE IF NOT EXISTS `survey` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `title` VARCHAR(100) NOT NULL COMMENT '问卷标题',
  `description` VARCHAR(1000) NULL COMMENT '问卷说明',
  `status` VARCHAR(20) NOT NULL DEFAULT 'draft' COMMENT 'draft/published/closed',
  `require_login` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '0匿名可填 1需登录填写',
  `limit_one_per_user` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '0不限次数 1每个用户限填1次',
  `start_at` DATETIME NULL COMMENT '开始时间',
  `end_at` DATETIME NULL COMMENT '结束时间',
  `created_by` BIGINT UNSIGNED NULL COMMENT '创建管理员',
  `updated_by` BIGINT UNSIGNED NULL COMMENT '最后编辑管理员',
  `published_at` DATETIME NULL COMMENT '首次发布时间',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_survey_status_created` (`status`, `created_at`),
  KEY `idx_survey_created_by` (`created_by`),
  CONSTRAINT `fk_survey_created_by` FOREIGN KEY (`created_by`) REFERENCES `admin_user` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_survey_updated_by` FOREIGN KEY (`updated_by`) REFERENCES `admin_user` (`id`) ON DELETE SET NULL,
  CONSTRAINT `chk_survey_status` CHECK (`status` IN ('draft','published','closed')),
  CONSTRAINT `chk_survey_flags` CHECK (`require_login` IN (0,1) AND `limit_one_per_user` IN (0,1)),
  CONSTRAINT `chk_survey_time` CHECK (`start_at` IS NULL OR `end_at` IS NULL OR `start_at` < `end_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='问卷';

CREATE TABLE IF NOT EXISTS `survey_question` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `survey_id` BIGINT UNSIGNED NOT NULL COMMENT '问卷ID',
  `question_type` VARCHAR(20) NOT NULL COMMENT 'single/multiple/text/textarea',
  `title` VARCHAR(500) NOT NULL COMMENT '题目',
  `description` VARCHAR(500) NULL COMMENT '题目说明',
  `required` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '是否必填',
  `options` JSON NULL COMMENT '选项数组 [{"key":"A","label":"..."}]',
  `sort_order` INT NOT NULL DEFAULT 0 COMMENT '题目顺序',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_survey_question_survey` (`survey_id`, `sort_order`),
  CONSTRAINT `fk_survey_question_survey` FOREIGN KEY (`survey_id`) REFERENCES `survey` (`id`) ON DELETE CASCADE,
  CONSTRAINT `chk_survey_question_type` CHECK (`question_type` IN ('single','multiple','text','textarea')),
  CONSTRAINT `chk_survey_question_required` CHECK (`required` IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='问卷题目';

CREATE TABLE IF NOT EXISTS `survey_response` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `survey_id` BIGINT UNSIGNED NOT NULL COMMENT '问卷ID',
  `user_id` BIGINT UNSIGNED NULL COMMENT '填写用户，匿名时为空',
  `respondent_key` VARCHAR(100) NOT NULL COMMENT '填写人唯一键：u:{userId} 或 r:{随机值}',
  `submitted_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '提交时间',
  `ip` VARCHAR(45) NULL COMMENT '提交IP',
  `user_agent` VARCHAR(500) NULL COMMENT '客户端标识',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_survey_response_respondent` (`survey_id`, `respondent_key`),
  KEY `idx_survey_response_survey_time` (`survey_id`, `submitted_at`),
  KEY `idx_survey_response_user` (`user_id`),
  CONSTRAINT `fk_survey_response_survey` FOREIGN KEY (`survey_id`) REFERENCES `survey` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_survey_response_user` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='问卷回答记录';

CREATE TABLE IF NOT EXISTS `survey_answer` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `response_id` BIGINT UNSIGNED NOT NULL COMMENT '回答记录ID',
  `question_id` BIGINT UNSIGNED NOT NULL COMMENT '题目ID',
  `selected_keys` JSON NULL COMMENT '选择题选中的选项key数组',
  `answer_text` TEXT NULL COMMENT '填空题/文本题回答',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_survey_answer_response` (`response_id`),
  KEY `idx_survey_answer_question` (`question_id`),
  CONSTRAINT `fk_survey_answer_response` FOREIGN KEY (`response_id`) REFERENCES `survey_response` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_survey_answer_question` FOREIGN KEY (`question_id`) REFERENCES `survey_question` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='问卷回答明细';

INSERT INTO `permission` (`id`, `code`, `name`, `module`) VALUES
(43, 'survey:list',   '问卷列表与结果', 'survey'),
(44, 'survey:manage', '问卷管理',       'survey')
ON DUPLICATE KEY UPDATE
  `name` = VALUES(`name`),
  `module` = VALUES(`module`);

-- 超级管理员
INSERT IGNORE INTO `role_permission` (`role_id`, `permission_id`)
SELECT 1, `id` FROM `permission` WHERE `code` IN ('survey:list', 'survey:manage');

-- 内容管理员
INSERT IGNORE INTO `role_permission` (`role_id`, `permission_id`)
SELECT 6, `id` FROM `permission` WHERE `code` IN ('survey:list', 'survey:manage');

-- 项目管理员
INSERT IGNORE INTO `role_permission` (`role_id`, `permission_id`)
SELECT 7, `id` FROM `permission` WHERE `code` IN ('survey:list', 'survey:manage');
