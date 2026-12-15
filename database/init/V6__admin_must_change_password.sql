-- 新建管理员首次登录强制修改密码
-- MariaDB 10.11

SET NAMES utf8mb4;

ALTER TABLE `admin_user`
  ADD COLUMN IF NOT EXISTS `must_change_password` TINYINT UNSIGNED NOT NULL DEFAULT 0
  COMMENT '1=首次登录必须修改密码' AFTER `status`;
