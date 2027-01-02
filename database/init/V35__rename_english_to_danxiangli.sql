-- ============================================================
-- “英语训练”更名为“单向历”：同步权限名称与数据表注释
-- 文件: V35__rename_english_to_danxiangli.sql
-- 说明:
--   1. 权限名称“英语训练管理”改为“单向历管理”；
--   2. 英语训练相关数据表注释同步为“单向历”；
--   3. 可重复执行。
-- ============================================================

SET NAMES utf8mb4;

UPDATE `permission`
SET `name` = '单向历管理'
WHERE `code` = 'english:manage';

ALTER TABLE `english_passage` COMMENT = '单向历文章';
ALTER TABLE `english_question` COMMENT = '单向历题目';
ALTER TABLE `english_vocab` COMMENT = '单向历 CEFR 词汇表';
