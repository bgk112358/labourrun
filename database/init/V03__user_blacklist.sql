-- 用户管理黑名单与权限
-- 适用于 MariaDB 10.11；可重复执行

SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS `blacklist` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `type` VARCHAR(20) NOT NULL COMMENT 'phone/name',
  `value` VARCHAR(100) NOT NULL COMMENT '去空格后的手机号或姓名',
  `reason` VARCHAR(500) NULL COMMENT '加入原因',
  `status` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '1有效 0停用',
  `created_by` BIGINT UNSIGNED NOT NULL COMMENT '操作管理员',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_blacklist_type_value` (`type`, `value`),
  KEY `idx_blacklist_status_type` (`status`, `type`),
  CONSTRAINT `fk_blacklist_admin` FOREIGN KEY (`created_by`) REFERENCES `admin_user` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `chk_blacklist_type` CHECK (`type` IN ('phone','name')),
  CONSTRAINT `chk_blacklist_status` CHECK (`status` IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='用户黑名单';

INSERT INTO `permission` (`id`, `code`, `name`, `module`) VALUES
(39, 'blacklist:manage', '黑名单管理', 'user')
ON DUPLICATE KEY UPDATE
  `name` = VALUES(`name`),
  `module` = VALUES(`module`);

-- 超级管理员
INSERT IGNORE INTO `role_permission` (`role_id`, `permission_id`)
SELECT 1, `id` FROM `permission` WHERE `code` = 'blacklist:manage';

-- 活动管理员：复用用户列表权限，并增加黑名单管理
INSERT IGNORE INTO `role_permission` (`role_id`, `permission_id`)
SELECT 2, `id` FROM `permission`
WHERE `code` IN ('user:list','user:view','blacklist:manage');
