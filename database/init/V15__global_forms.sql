-- 报名表单改为全局共享：表单不再归属于单个活动
-- 适用于 MariaDB 10.11；已有数据库需要手动执行一次

SET NAMES utf8mb4;

ALTER TABLE `form`
  MODIFY COLUMN `activity_id` BIGINT UNSIGNED NULL COMMENT '原所属活动ID，全局共享表单为空';
