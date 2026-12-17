-- ============================================================
-- 剧本杀公开房间功能
-- 文件: V11__script_room_public.sql
-- 适用: MariaDB 10.11
-- 说明:
--   1. script_room 增加 is_public 字段（默认 0 私密），房主可在大厅主动公开。
--   2. 增加公开房间列表索引。
--   3. system_config 增加剧本杀公开房间功能总开关（默认开启）。
--   4. 可重复执行：ADD COLUMN IF NOT EXISTS / INSERT IGNORE。
-- ============================================================

SET NAMES utf8mb4;
SET time_zone = '+08:00';
SET sql_mode = 'STRICT_TRANS_TABLES,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION,NO_ZERO_DATE,NO_ZERO_IN_DATE';

ALTER TABLE `script_room`
  ADD COLUMN IF NOT EXISTS `is_public` TINYINT NOT NULL DEFAULT 0 COMMENT '是否公开到公开房间列表：1是 0否' AFTER `version`;

ALTER TABLE `script_room`
  ADD INDEX IF NOT EXISTS `idx_script_room_public` (`status`, `is_public`, `created_at`);

INSERT IGNORE INTO `system_config` (`id`, `config_key`, `config_value`, `description`) VALUES
(11, 'script.public_room_enabled', '1', '剧本杀公开房间功能总开关：1开启 0关闭');
