-- ============================================================
-- 快抢答（频道 / 成员 / 题目回合 / 参与状态 / 作答记录 / 销毁确认）
-- 文件: V36__buzzer.sql
-- 说明:
--   1. 新增快抢答频道、成员、回合、参与状态、作答记录、销毁确认表；
--   2. 新增 buzzer:manage 权限并授予超级管理员、内容管理员、项目管理员；
--   3. 可重复执行：CREATE TABLE IF NOT EXISTS / INSERT IGNORE。
-- ============================================================

SET NAMES utf8mb4;
SET time_zone = '+08:00';
SET sql_mode = 'STRICT_TRANS_TABLES,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION,NO_ZERO_DATE,NO_ZERO_IN_DATE';

CREATE TABLE IF NOT EXISTS `buzzer_channel` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '频道ID',
  `code` VARCHAR(10) NOT NULL COMMENT '6位频道号',
  `name` VARCHAR(50) NOT NULL COMMENT '频道名称',
  `owner_id` BIGINT UNSIGNED NOT NULL COMMENT '创建人用户ID',
  `initiator_id` BIGINT UNSIGNED NULL COMMENT '当前发起人用户ID',
  `status` VARCHAR(20) NOT NULL DEFAULT 'active' COMMENT 'active/pending_delete/deleted',
  `destroy_requested_at_ms` BIGINT NULL COMMENT '管理员发起销毁时间(毫秒)',
  `destroy_force_at_ms` BIGINT NULL COMMENT '强制销毁时间(毫秒)',
  `destroy_requested_by` VARCHAR(64) NULL COMMENT '发起销毁的管理员',
  `deleted_at_ms` BIGINT NULL COMMENT '销毁时间(毫秒)',
  `delete_reason` VARCHAR(30) NULL COMMENT 'owner/all_confirmed/force_timeout/admin_empty',
  `created_at_ms` BIGINT NOT NULL COMMENT '创建时间(毫秒)',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_buzzer_channel_code` (`code`),
  KEY `idx_buzzer_channel_status` (`status`, `created_at_ms`),
  CONSTRAINT `fk_buzzer_channel_owner` FOREIGN KEY (`owner_id`) REFERENCES `user` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='快抢答频道';

CREATE TABLE IF NOT EXISTS `buzzer_member` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '成员ID',
  `channel_id` BIGINT UNSIGNED NOT NULL COMMENT '频道ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '用户ID',
  `active` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '1在频道 0已退出',
  `joined_ms` BIGINT NOT NULL COMMENT '加入时间(毫秒)',
  `left_ms` BIGINT NULL COMMENT '退出时间(毫秒)',
  `score` INT NOT NULL DEFAULT 0 COMMENT '累计答对题数',
  `total_effective_ms` BIGINT NOT NULL DEFAULT 0 COMMENT '答对题目累计有效用时(毫秒)',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_buzzer_member_channel_user` (`channel_id`, `user_id`),
  KEY `idx_buzzer_member_user` (`user_id`, `active`),
  CONSTRAINT `fk_buzzer_member_channel` FOREIGN KEY (`channel_id`) REFERENCES `buzzer_channel` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_buzzer_member_user` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='快抢答频道成员';

CREATE TABLE IF NOT EXISTS `buzzer_round` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '回合ID',
  `channel_id` BIGINT UNSIGNED NOT NULL COMMENT '频道ID',
  `round_no` INT NOT NULL COMMENT '频道内题号',
  `type` VARCHAR(10) NOT NULL COMMENT 'text/choice',
  `question` VARCHAR(500) NOT NULL COMMENT '题目',
  `options_json` JSON NULL COMMENT '选择题选项数组',
  `correct_option` VARCHAR(2) NULL COMMENT '选择题正确选项 A-D',
  `duration_seconds` INT NOT NULL DEFAULT 60 COMMENT '答题时长(秒)',
  `status` VARCHAR(20) NOT NULL DEFAULT 'ready' COMMENT 'ready/running/judging/finished',
  `created_by` BIGINT UNSIGNED NOT NULL COMMENT '发起人用户ID',
  `created_at_ms` BIGINT NOT NULL COMMENT '发布时间(毫秒)',
  `start_at_ms` BIGINT NULL COMMENT '绿灯开始时间(毫秒)',
  `end_at_ms` BIGINT NULL COMMENT '截止时间(毫秒)',
  `revealed_at_ms` BIGINT NULL COMMENT '文字题揭晓时间(毫秒)',
  `finished_at_ms` BIGINT NULL COMMENT '结束时间(毫秒)',
  `finish_reason` VARCHAR(20) NULL COMMENT 'correct/timeout/judged/no_answer',
  `winner_user_id` BIGINT UNSIGNED NULL COMMENT '答对用户ID',
  `correct_answer_text` VARCHAR(500) NULL COMMENT '文字题正确答案',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_buzzer_round_channel` (`channel_id`, `round_no`),
  KEY `idx_buzzer_round_status_end` (`status`, `end_at_ms`),
  CONSTRAINT `fk_buzzer_round_channel` FOREIGN KEY (`channel_id`) REFERENCES `buzzer_channel` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='快抢答题目回合';

CREATE TABLE IF NOT EXISTS `buzzer_participation` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '参与状态ID',
  `round_id` BIGINT UNSIGNED NOT NULL COMMENT '回合ID',
  `channel_id` BIGINT UNSIGNED NOT NULL COMMENT '频道ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '用户ID',
  `early_penalty_ms` INT NOT NULL DEFAULT 0 COMMENT '抢跑罚时(毫秒)',
  `early_tapped_ms` BIGINT NULL COMMENT '红灯抢跑点击时间(毫秒)',
  `buzzed_ms` BIGINT NULL COMMENT '文字题抢答按钮点击时间(毫秒)',
  `locked_until_ms` BIGINT NULL COMMENT '选择题罚时锁定截止(毫秒)',
  `wrong_options` VARCHAR(20) NULL COMMENT '选择题已选错选项，如 A,C',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_buzzer_part_round_user` (`round_id`, `user_id`),
  KEY `idx_buzzer_part_channel` (`channel_id`, `user_id`),
  CONSTRAINT `fk_buzzer_part_round` FOREIGN KEY (`round_id`) REFERENCES `buzzer_round` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='快抢答参与状态';

CREATE TABLE IF NOT EXISTS `buzzer_answer` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '作答ID',
  `round_id` BIGINT UNSIGNED NOT NULL COMMENT '回合ID',
  `channel_id` BIGINT UNSIGNED NOT NULL COMMENT '频道ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '用户ID',
  `option` VARCHAR(2) NULL COMMENT '选择题选项 A-D',
  `answer_text` VARCHAR(300) NULL COMMENT '文字题答案',
  `is_correct` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '是否正确',
  `penalty_ms` INT NOT NULL DEFAULT 0 COMMENT '计入排名的抢跑罚时(毫秒)',
  `effective_ms` BIGINT NULL COMMENT '有效用时(毫秒)',
  `submitted_ms` BIGINT NOT NULL COMMENT '提交时间(毫秒)',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_buzzer_answer_round` (`round_id`, `effective_ms`),
  KEY `idx_buzzer_answer_user` (`user_id`),
  CONSTRAINT `fk_buzzer_answer_round` FOREIGN KEY (`round_id`) REFERENCES `buzzer_round` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='快抢答作答记录';

CREATE TABLE IF NOT EXISTS `buzzer_destroy_confirm` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '销毁确认ID',
  `channel_id` BIGINT UNSIGNED NOT NULL COMMENT '频道ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '确认用户ID',
  `confirmed_at_ms` BIGINT NOT NULL COMMENT '确认时间(毫秒)',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_buzzer_destroy_channel_user` (`channel_id`, `user_id`),
  CONSTRAINT `fk_buzzer_destroy_channel` FOREIGN KEY (`channel_id`) REFERENCES `buzzer_channel` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='快抢答频道销毁确认';

INSERT INTO `permission` (`id`, `code`, `name`, `module`) VALUES
(50, 'buzzer:manage', '快抢答管理', 'buzzer')
ON DUPLICATE KEY UPDATE
  `name` = VALUES(`name`),
  `module` = VALUES(`module`);

INSERT IGNORE INTO `role_permission` (`role_id`, `permission_id`)
SELECT 1, `id` FROM `permission` WHERE `code` = 'buzzer:manage';

INSERT IGNORE INTO `role_permission` (`role_id`, `permission_id`)
SELECT 6, `id` FROM `permission` WHERE `code` = 'buzzer:manage';

INSERT IGNORE INTO `role_permission` (`role_id`, `permission_id`)
SELECT 7, `id` FROM `permission` WHERE `code` = 'buzzer:manage';
