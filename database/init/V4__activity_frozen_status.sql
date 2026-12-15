-- 活动增加 frozen（已冻结）状态
-- 适用于 MariaDB 10.11；已有数据库需要手动执行

SET NAMES utf8mb4;

ALTER TABLE `activity`
  DROP CONSTRAINT `chk_activity_status`;

ALTER TABLE `activity`
  ADD CONSTRAINT `chk_activity_status`
  CHECK (`status` IN ('draft','published','offline','cancelled','frozen'));
