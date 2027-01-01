-- ============================================================
-- 接龙功能
-- 文件: V23__relay.sql
-- 说明:
--   1. 新增 relay_project 接龙项目表、relay_entry 接龙记录表；
--   2. 接龙项目支持后台设置小程序可见、进行中/已结束；
--   3. 接龙记录 seq 由后端串行原子分配，按 seq 升序展示；
--   4. 新增 relay:manage 权限并授予超级管理员、内容管理员、项目管理员；
--   5. 可重复执行：使用 CREATE TABLE IF NOT EXISTS / INSERT IGNORE。
-- ============================================================

SET NAMES utf8mb4;
SET time_zone = '+08:00';
SET sql_mode = 'STRICT_TRANS_TABLES,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION,NO_ZERO_DATE,NO_ZERO_IN_DATE';

CREATE TABLE IF NOT EXISTS `relay_project` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `title` VARCHAR(100) NOT NULL COMMENT '接龙主题',
  `description` TEXT NULL COMMENT '接龙说明',
  `remark_example` VARCHAR(200) NULL COMMENT '报名模板示例',
  `visible` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '小程序可见 0否 1是',
  `status` VARCHAR(20) NOT NULL DEFAULT 'open' COMMENT 'open进行中 closed已结束',
  `last_seq` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '已分配最大顺序号',
  `sort` INT NOT NULL DEFAULT 0 COMMENT '排序，越大越靠前',
  `created_by` BIGINT UNSIGNED NULL COMMENT '创建管理员',
  `updated_by` BIGINT UNSIGNED NULL COMMENT '最后编辑管理员',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_relay_project_visible` (`visible`, `sort`, `created_at`),
  CONSTRAINT `fk_relay_project_created_by` FOREIGN KEY (`created_by`) REFERENCES `admin_user` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_relay_project_updated_by` FOREIGN KEY (`updated_by`) REFERENCES `admin_user` (`id`) ON DELETE SET NULL,
  CONSTRAINT `chk_relay_project_visible` CHECK (`visible` IN (0,1)),
  CONSTRAINT `chk_relay_project_status` CHECK (`status` IN ('open','closed'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='接龙项目';

CREATE TABLE IF NOT EXISTS `relay_entry` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `project_id` BIGINT UNSIGNED NOT NULL COMMENT '接龙项目ID',
  `user_id` BIGINT UNSIGNED NULL COMMENT '用户ID',
  `seq` INT UNSIGNED NOT NULL COMMENT '接龙顺序号',
  `remark` VARCHAR(200) NOT NULL COMMENT '备注',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_relay_entry_seq` (`project_id`, `seq`),
  KEY `idx_relay_entry_user` (`user_id`),
  CONSTRAINT `fk_relay_entry_project` FOREIGN KEY (`project_id`) REFERENCES `relay_project` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_relay_entry_user` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='接龙记录';

INSERT INTO `permission` (`id`, `code`, `name`, `module`) VALUES
(45, 'relay:manage', '接龙管理', 'relay')
ON DUPLICATE KEY UPDATE
  `name` = VALUES(`name`),
  `module` = VALUES(`module`);

-- 超级管理员
INSERT IGNORE INTO `role_permission` (`role_id`, `permission_id`)
SELECT 1, `id` FROM `permission` WHERE `code` = 'relay:manage';

-- 内容管理员
INSERT IGNORE INTO `role_permission` (`role_id`, `permission_id`)
SELECT 6, `id` FROM `permission` WHERE `code` = 'relay:manage';

-- 项目管理员
INSERT IGNORE INTO `role_permission` (`role_id`, `permission_id`)
SELECT 7, `id` FROM `permission` WHERE `code` = 'relay:manage';
