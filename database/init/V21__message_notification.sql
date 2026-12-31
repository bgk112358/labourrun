-- 活动开始自动提醒 + 后台手动消息推送
-- 适用于 MariaDB 10.11；已有数据库需要手动执行一次

SET NAMES utf8mb4;

ALTER TABLE `activity`
  MODIFY COLUMN `remind_before_minutes` INT UNSIGNED NOT NULL DEFAULT 120
    COMMENT '活动提醒提前分钟',
  ADD COLUMN `remind_enabled` TINYINT UNSIGNED NOT NULL DEFAULT 1
    COMMENT '是否启用活动开始前自动提醒' AFTER `remind_before_minutes`,
  ADD CONSTRAINT `chk_activity_remind_enabled`
    CHECK (`remind_enabled` IN (0, 1));

UPDATE `activity`
SET `remind_before_minutes` = 120
WHERE `remind_before_minutes` = 1440;

ALTER TABLE `message_template`
  ADD COLUMN `field_config` JSON NULL COMMENT '订阅消息模板字段映射' AFTER `content`;

UPDATE `message_template`
SET `name` = '活动通知', `title` = '活动通知'
WHERE `code` = 'ACTIVITY_CHANGED';

CREATE TABLE IF NOT EXISTS `message_subscription` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '用户ID',
  `activity_id` BIGINT UNSIGNED NOT NULL COMMENT '活动ID',
  `template_code` VARCHAR(50) NOT NULL COMMENT '模板编码',
  `accepted_count` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '累计授权次数',
  `used_count` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '已使用次数',
  `last_accepted_at` DATETIME NOT NULL COMMENT '最近授权时间',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_msg_sub_user_activity_template` (`user_id`, `activity_id`, `template_code`),
  KEY `idx_msg_sub_activity` (`activity_id`, `template_code`),
  CONSTRAINT `fk_msg_sub_user` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_msg_sub_activity` FOREIGN KEY (`activity_id`) REFERENCES `activity` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='订阅消息授权记录';

ALTER TABLE `subscribe_message`
  ADD COLUMN `activity_id` BIGINT UNSIGNED NULL COMMENT '活动ID' AFTER `template_id`,
  ADD COLUMN `session_id` BIGINT UNSIGNED NULL COMMENT '场次ID' AFTER `activity_id`,
  ADD COLUMN `message_type` VARCHAR(20) NOT NULL DEFAULT 'manual_notice'
    COMMENT 'auto_remind/manual_notice' AFTER `session_id`,
  ADD COLUMN `batch_id` BIGINT UNSIGNED NULL COMMENT '手动推送批次ID' AFTER `message_type`,
  ADD COLUMN `dedupe_key` VARCHAR(255) NULL COMMENT '自动提醒去重键' AFTER `batch_id`,
  ADD COLUMN `created_by` BIGINT UNSIGNED NULL COMMENT '操作管理员ID' AFTER `error_msg`,
  ADD UNIQUE KEY `uk_submsg_dedupe` (`dedupe_key`),
  ADD KEY `idx_submsg_activity` (`activity_id`, `message_type`),
  ADD KEY `idx_submsg_batch` (`batch_id`);

CREATE TABLE IF NOT EXISTS `message_batch` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '批次ID',
  `activity_id` BIGINT UNSIGNED NOT NULL COMMENT '活动ID',
  `session_id` BIGINT UNSIGNED NULL COMMENT '场次ID',
  `target_statuses` VARCHAR(200) NULL COMMENT '目标报名状态',
  `content` VARCHAR(500) NOT NULL COMMENT '通知内容',
  `total_users` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '目标微信用户数',
  `success_count` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '成功数',
  `failed_count` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '失败数',
  `created_by` BIGINT UNSIGNED NOT NULL COMMENT '操作管理员ID',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_msg_batch_activity` (`activity_id`, `created_at`),
  KEY `idx_msg_batch_created` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='手动消息推送批次';
