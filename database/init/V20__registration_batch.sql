-- 报名批次ID：同一次提交的多个报名人在后台报名列表中成组展示
-- 适用于 MariaDB 10.11；已有数据库需要手动执行一次

SET NAMES utf8mb4;

ALTER TABLE `registration`
  ADD COLUMN `batch_id` BIGINT UNSIGNED NULL COMMENT '同一次提交批次ID' AFTER `registration_no`,
  ADD KEY `idx_reg_batch` (`batch_id`);

-- 已有数据回填：同活动、同用户、同场次、同表单、同提交时间的记录归为一组
UPDATE `registration` r
JOIN (
  SELECT
    `id`,
    MIN(`id`) OVER (
      PARTITION BY `activity_id`, `user_id`, `session_id`, `submitted_at`, `form_id`
    ) AS `group_id`
  FROM `registration`
) g ON g.`id` = r.`id`
SET r.`batch_id` = g.`group_id`
WHERE r.`batch_id` IS NULL;
