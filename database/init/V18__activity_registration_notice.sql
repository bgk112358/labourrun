-- 活动报名须知（后台可编辑，小程序报名页点击《活动报名须知》查看）
-- 适用于 MariaDB 10.11；已有数据库需要手动执行一次

SET NAMES utf8mb4;

ALTER TABLE `activity`
  ADD COLUMN `registration_notice` TEXT NULL COMMENT '活动报名须知' AFTER `submit_display_images`;

UPDATE `activity`
SET `registration_notice` = '1. 报名成功后请按时参加活动，无故缺席将影响后续活动报名。\n2. 活动名额有限，先到先得；开启候补的活动可按顺序候补。\n3. 请如实填写报名信息，信息仅用于活动组织。'
WHERE `registration_notice` IS NULL;
