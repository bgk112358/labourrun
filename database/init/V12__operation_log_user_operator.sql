-- ============================================================
-- 操作日志允许用户操作类型（用于记录房主在大厅移出成员等用户动作）
-- 文件: V12__operation_log_user_operator.sql
-- 适用: MariaDB 10.11
-- 说明: 扩展 operation_log.operator_type 约束为 admin/system/user；可重复执行。
-- ============================================================

SET NAMES utf8mb4;
SET time_zone = '+08:00';

ALTER TABLE `operation_log` DROP CONSTRAINT IF EXISTS `chk_op_type`;

ALTER TABLE `operation_log`
  ADD CONSTRAINT `chk_op_type` CHECK (`operator_type` IN ('admin','system','user'));
