-- ============================================================
-- 剧本线索图片支持（多人剧情线索 + 单人推理案情线索）
-- 文件: V09__script_clue_images.sql
-- 适用: MariaDB 10.11
-- 说明:
--   1. 每条线索增加 image_urls JSON 数组，最多保存 3 张图片地址。
--   2. 图片以后台本地上传为主，同时允许直接配置图片 URL（便于模板和种子数据使用）。
--   3. 可重复执行：使用 ADD COLUMN IF NOT EXISTS。
-- ============================================================

SET NAMES utf8mb4;
SET time_zone = '+08:00';
SET sql_mode = 'STRICT_TRANS_TABLES,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION,NO_ZERO_DATE,NO_ZERO_IN_DATE';

ALTER TABLE `script_clue`
  ADD COLUMN IF NOT EXISTS `image_urls` JSON NULL COMMENT '线索图片URL数组，最多3张' AFTER `content`;

ALTER TABLE `script_solo_clue`
  ADD COLUMN IF NOT EXISTS `image_urls` JSON NULL COMMENT '线索图片URL数组，最多3张' AFTER `content`;
