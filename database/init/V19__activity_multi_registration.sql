-- 同一微信号在同一个活动允许报名多人（默认 1 人，范围 1~10）
-- 需要放开原 registration 表“同一活动同一用户只能一条有效报名”的唯一约束
-- 适用于 MariaDB 10.11；已有数据库需要手动执行一次

SET NAMES utf8mb4;

ALTER TABLE `activity`
  ADD COLUMN `max_registrations_per_user` TINYINT UNSIGNED NOT NULL DEFAULT 1
    COMMENT '同一微信号本活动最多有效报名人数（1~10）' AFTER `registration_notice`,
  ADD CONSTRAINT `chk_activity_max_reg_per_user`
    CHECK (`max_registrations_per_user` BETWEEN 1 AND 10);

ALTER TABLE `registration`
  DROP INDEX `uk_registration_active`;
