-- 新增项目管理员角色，并调整活动管理员数据范围
-- 活动管理员：所有非冻结活动
-- 项目管理员：所有活动（含冻结）

SET NAMES utf8mb4;

INSERT INTO `role` (`id`, `name`, `code`, `description`, `data_scope`) VALUES
(7, '项目管理员', 'project_admin', '所有活动（含冻结）', 'all')
ON DUPLICATE KEY UPDATE
  `name` = VALUES(`name`),
  `description` = VALUES(`description`),
  `data_scope` = VALUES(`data_scope`);

-- 活动管理员不再受 activity_staff 分配限制，由业务层过滤冻结活动
UPDATE `role`
SET `data_scope` = 'all'
WHERE `code` = 'activity_admin';

-- 项目管理员复用活动管理员的权限集
INSERT IGNORE INTO `role_permission` (`role_id`, `permission_id`)
SELECT 7, `permission_id`
FROM `role_permission`
WHERE `role_id` = 2;
