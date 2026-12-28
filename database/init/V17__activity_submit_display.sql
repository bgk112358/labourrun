-- 活动提交后展示：提交后/报名成功后向获得资格的用户展示图文说明
-- 适用于 MariaDB 10.11；已有数据库需要手动执行一次

SET NAMES utf8mb4;

ALTER TABLE `activity`
  ADD COLUMN `submit_display_timing` VARCHAR(20) NOT NULL DEFAULT 'after_submit'
    COMMENT '展示时机：after_submit提交后展示/after_approved报名成功后展示' AFTER `submit_list_visibility`,
  ADD COLUMN `submit_display_content` LONGTEXT NULL COMMENT '展示图文说明（支持 HTML）' AFTER `submit_display_timing`,
  ADD COLUMN `submit_display_images` JSON NULL COMMENT '展示图片URL数组' AFTER `submit_display_content`,
  ADD CONSTRAINT `chk_activity_submit_display_timing`
    CHECK (`submit_display_timing` IN ('after_submit','after_approved'));
