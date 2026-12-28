-- 活动支持多个报名表单配置，场次可选择使用的报名表单
-- 适用于 MariaDB 10.11；已有数据库需要手动执行一次

SET NAMES utf8mb4;

ALTER TABLE `activity_session`
  ADD COLUMN `form_id` BIGINT UNSIGNED NULL COMMENT '报名表单ID，空则使用活动默认表单' AFTER `status`,
  ADD KEY `idx_session_form` (`form_id`);
