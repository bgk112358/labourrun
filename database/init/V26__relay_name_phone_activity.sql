-- ============================================================
-- 接龙：名字/手机号与活动时间
-- 文件: V26__relay_name_phone_activity.sql
-- 说明:
--   1. relay_project 增加 phone_required（是否要求填写手机号）、activity_time（活动时间，后台填写）；
--   2. relay_entry 增加 phone（手机号，仅后台可见）；
--   3. 原 remark 字段继续保存报名人名字，前端展示统一改为“名字”；
--   4. 可重复执行：ADD COLUMN IF NOT EXISTS。
-- ============================================================

SET NAMES utf8mb4;
SET time_zone = '+08:00';
SET sql_mode = 'STRICT_TRANS_TABLES,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION,NO_ZERO_DATE,NO_ZERO_IN_DATE';

ALTER TABLE `relay_project`
  ADD COLUMN IF NOT EXISTS `phone_required` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '是否需要填写手机号 0否 1是' AFTER `capacity`,
  ADD COLUMN IF NOT EXISTS `activity_time` VARCHAR(100) NULL COMMENT '活动时间（后台填写）' AFTER `phone_required`;

ALTER TABLE `relay_entry`
  ADD COLUMN IF NOT EXISTS `phone` VARCHAR(20) NULL COMMENT '手机号，仅后台可见' AFTER `remark`;
