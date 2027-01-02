-- ============================================================
-- “占卜士”更名为“算什么”：同步权限名称、数据表注释与文化对照文案
-- 文件: V33__rename_divination_to_suan_shenme.sql
-- 说明:
--   1. 权限名称“占卜士管理”改为“算什么管理”；
--   2. 数据表注释同步为“算什么”；
--   3. 已入库的文化对照文案中的“占卜士”统一替换为“算什么”；
--   4. 可重复执行。
-- ============================================================

SET NAMES utf8mb4;

UPDATE `permission`
SET `name` = '算什么管理'
WHERE `code` = 'divination:manage';

ALTER TABLE `divination_record` COMMENT = '算什么使用记录';
ALTER TABLE `divination_culture` COMMENT = '算什么文化对照内容';

UPDATE `divination_culture`
SET `title` = REPLACE(`title`, '占卜士', '算什么'),
    `subtitle` = REPLACE(`subtitle`, '占卜士', '算什么'),
    `content` = REPLACE(`content`, '占卜士', '算什么')
WHERE `title` LIKE '%占卜士%'
   OR `subtitle` LIKE '%占卜士%'
   OR `content` LIKE '%占卜士%';
