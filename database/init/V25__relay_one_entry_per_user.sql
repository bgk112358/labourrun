-- ============================================================
-- 接龙每个微信号每个项目仅允许一条记录
-- 文件: V25__relay_one_entry_per_user.sql
-- 说明:
--   1. 清理历史重复记录：同一接龙项目同一用户保留最早提交的一条，
--      删除后续重复记录（取消接龙为物理删除，因此存量重复均为旧规则产生）；
--   2. 新增 (project_id, user_id) 唯一索引，从数据库层面防止重复提交；
--   3. 可重复执行：CREATE UNIQUE INDEX IF NOT EXISTS。
-- ============================================================

SET NAMES utf8mb4;
SET time_zone = '+08:00';

DELETE e
FROM `relay_entry` e
JOIN `relay_entry` keep_row
  ON keep_row.`project_id` = e.`project_id`
  AND keep_row.`user_id` = e.`user_id`
  AND (
    keep_row.`seq` < e.`seq`
    OR (keep_row.`seq` = e.`seq` AND keep_row.`id` < e.`id`)
  );

CREATE UNIQUE INDEX IF NOT EXISTS `uk_relay_entry_project_user` ON `relay_entry` (`project_id`, `user_id`);
