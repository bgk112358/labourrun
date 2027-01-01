-- ============================================================
-- 接龙人数上限与候补功能
-- 文件: V24__relay_capacity_waitlist.sql
-- 说明:
--   1. relay_project 增加 capacity 预设接龙人数（0 表示不限）；
--   2. relay_entry 增加 status（confirmed 接龙 / waitlisted 候补接龙），
--      已有记录默认为 confirmed；
--   3. 增加项目+状态+顺序号索引，便于候补自动转正查询；
--   4. 可重复执行：ADD COLUMN IF NOT EXISTS / CREATE INDEX IF NOT EXISTS。
-- ============================================================

SET NAMES utf8mb4;
SET time_zone = '+08:00';
SET sql_mode = 'STRICT_TRANS_TABLES,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION,NO_ZERO_DATE,NO_ZERO_IN_DATE';

ALTER TABLE `relay_project`
  ADD COLUMN IF NOT EXISTS `capacity` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '预设接龙人数，0表示不限' AFTER `status`;

ALTER TABLE `relay_entry`
  ADD COLUMN IF NOT EXISTS `status` VARCHAR(20) NOT NULL DEFAULT 'confirmed' COMMENT 'confirmed接龙 waitlisted候补接龙' AFTER `seq`;

CREATE INDEX IF NOT EXISTS `idx_relay_entry_project_status` ON `relay_entry` (`project_id`, `status`, `seq`);
