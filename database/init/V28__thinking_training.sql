-- ============================================================
-- 思维训练（公车板）训练时长记录
-- 文件: V28__thinking_training.sql
-- 说明:
--   1. 新增 thinking_training_record 表，仅记录用户、阶段、训练时长和记录时间，
--      不保存题目答案或得分明细；
--   2. 新增 thinking:manage 权限并授予超级管理员、内容管理员、项目管理员；
--   3. 可重复执行：CREATE TABLE IF NOT EXISTS / INSERT IGNORE。
-- ============================================================

SET NAMES utf8mb4;
SET time_zone = '+08:00';
SET sql_mode = 'STRICT_TRANS_TABLES,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION,NO_ZERO_DATE,NO_ZERO_IN_DATE';

CREATE TABLE IF NOT EXISTS `thinking_training_record` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '小程序用户ID',
  `level` VARCHAR(20) NOT NULL COMMENT '阶段 beginner/middle/advanced',
  `duration_seconds` INT UNSIGNED NOT NULL COMMENT '训练时长（秒）',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '记录时间',
  PRIMARY KEY (`id`),
  KEY `idx_thinking_record_user_time` (`user_id`, `created_at`),
  KEY `idx_thinking_record_time` (`created_at`),
  KEY `idx_thinking_record_level` (`level`, `created_at`),
  CONSTRAINT `fk_thinking_record_user` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE CASCADE,
  CONSTRAINT `chk_thinking_record_level` CHECK (`level` IN ('beginner','middle','advanced'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='思维训练时长记录';

INSERT INTO `permission` (`id`, `code`, `name`, `module`) VALUES
(47, 'thinking:manage', '思维训练管理', 'thinking')
ON DUPLICATE KEY UPDATE
  `name` = VALUES(`name`),
  `module` = VALUES(`module`);

INSERT IGNORE INTO `role_permission` (`role_id`, `permission_id`)
SELECT 1, `id` FROM `permission` WHERE `code` = 'thinking:manage';

INSERT IGNORE INTO `role_permission` (`role_id`, `permission_id`)
SELECT 6, `id` FROM `permission` WHERE `code` = 'thinking:manage';

INSERT IGNORE INTO `role_permission` (`role_id`, `permission_id`)
SELECT 7, `id` FROM `permission` WHERE `code` = 'thinking:manage';
