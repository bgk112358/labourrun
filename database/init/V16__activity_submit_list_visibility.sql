-- 活动报名规则：已提交列表和数量可见范围
-- hidden / avatar_nickname / avatar / count
-- 适用于 MariaDB 10.11；已有数据库需要手动执行一次

SET NAMES utf8mb4;

ALTER TABLE `activity`
  ADD COLUMN `submit_list_visibility` VARCHAR(20) NOT NULL DEFAULT 'hidden'
    COMMENT '已提交列表和数量可见范围：hidden/avatar_nickname/avatar/count' AFTER `require_member_no`,
  ADD CONSTRAINT `chk_activity_submit_list_visibility`
    CHECK (`submit_list_visibility` IN ('hidden','avatar_nickname','avatar','count'));
