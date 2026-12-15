-- ============================================================
-- 微信活动报名小程序 - 创建数据库
-- 文件: 00-create-database.sql
-- 说明:
--   1. 仅用于手动初始化/首次部署。
--   2. Flyway 部署不需要本文件，连接 URL 直接指定 labour_activities。
--   3. 生产环境请使用强密码，并配置最小权限账号。
-- ============================================================

CREATE DATABASE IF NOT EXISTS `labour_activities`
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;

USE `labour_activities`;
