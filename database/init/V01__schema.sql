-- ============================================================
-- 微信活动报名小程序 - 数据库 Schema
-- 文件: V01__schema.sql
-- 数据库: MariaDB 10.11 LTS（兼容 10.6+）
-- 字符集: utf8mb4 / utf8mb4_unicode_ci
-- 说明:
--   1. 由 docs/04-数据库设计.md 提取。
--   2. 不包含 CREATE DATABASE / USE，便于 Flyway 在已连接的
--      labour_activities 库上执行。
--   3. 手动初始化请先执行 00-create-database.sql。
-- ============================================================

SET NAMES utf8mb4;
SET time_zone = '+08:00';
SET sql_mode = 'STRICT_TRANS_TABLES,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION,NO_ZERO_DATE,NO_ZERO_IN_DATE';

-- 管理员
CREATE TABLE IF NOT EXISTS `admin_user` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `username` VARCHAR(50) NOT NULL COMMENT '登录账号',
  `password_hash` VARCHAR(255) NOT NULL COMMENT 'bcrypt/argon2 哈希',
  `real_name` VARCHAR(50) NULL COMMENT '姓名',
  `phone` VARCHAR(20) NULL COMMENT '手机号',
  `status` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '1正常 0禁用',
  `token_version` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT 'token版本，改密/禁用时递增',
  `failed_login_count` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '连续登录失败次数',
  `locked_until` DATETIME NULL COMMENT '锁定截止时间',
  `last_login_at` DATETIME NULL COMMENT '最近登录时间',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_admin_username` (`username`),
  KEY `idx_admin_status` (`status`),
  CONSTRAINT `chk_admin_status` CHECK (`status` IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='管理员';

-- 角色
CREATE TABLE IF NOT EXISTS `role` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '角色ID',
  `name` VARCHAR(50) NOT NULL COMMENT '角色名',
  `code` VARCHAR(50) NOT NULL COMMENT '角色编码',
  `description` VARCHAR(200) NULL COMMENT '描述',
  `data_scope` VARCHAR(20) NOT NULL DEFAULT 'assigned' COMMENT 'all/assigned',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_role_code` (`code`),
  CONSTRAINT `chk_role_scope` CHECK (`data_scope` IN ('all','assigned'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='角色';

-- 权限
CREATE TABLE IF NOT EXISTS `permission` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '权限ID',
  `code` VARCHAR(100) NOT NULL COMMENT '权限编码',
  `name` VARCHAR(100) NOT NULL COMMENT '权限名',
  `module` VARCHAR(50) NOT NULL COMMENT '所属模块',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_permission_code` (`code`),
  KEY `idx_permission_module` (`module`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='权限';

-- 管理员-角色
CREATE TABLE IF NOT EXISTS `admin_role` (
  `admin_id` BIGINT UNSIGNED NOT NULL,
  `role_id` BIGINT UNSIGNED NOT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`admin_id`, `role_id`),
  KEY `idx_admin_role_role` (`role_id`),
  CONSTRAINT `fk_admin_role_admin` FOREIGN KEY (`admin_id`) REFERENCES `admin_user` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_admin_role_role` FOREIGN KEY (`role_id`) REFERENCES `role` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='管理员角色关联';

-- 角色-权限
CREATE TABLE IF NOT EXISTS `role_permission` (
  `role_id` BIGINT UNSIGNED NOT NULL,
  `permission_id` BIGINT UNSIGNED NOT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`role_id`, `permission_id`),
  KEY `idx_role_perm_permission` (`permission_id`),
  CONSTRAINT `fk_role_perm_role` FOREIGN KEY (`role_id`) REFERENCES `role` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_role_perm_permission` FOREIGN KEY (`permission_id`) REFERENCES `permission` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='角色权限关联';

-- 小程序用户
CREATE TABLE IF NOT EXISTS `user` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `openid` VARCHAR(64) NOT NULL COMMENT '微信openid',
  `unionid` VARCHAR(64) NULL COMMENT '微信unionid',
  `nickname` VARCHAR(64) NULL COMMENT '昵称',
  `avatar_url` VARCHAR(500) NULL COMMENT '头像',
  `phone` VARCHAR(20) NULL COMMENT '手机号',
  `real_name` VARCHAR(50) NULL COMMENT '真实姓名',
  `member_no` VARCHAR(50) NULL COMMENT '工会会员号，仅收集不校验',
  `status` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '1正常 0禁用',
  `last_login_at` DATETIME NULL COMMENT '最近登录',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_user_openid` (`openid`),
  KEY `idx_user_unionid` (`unionid`),
  KEY `idx_user_phone` (`phone`),
  KEY `idx_user_member_no` (`member_no`),
  KEY `idx_user_nickname` (`nickname`),
  KEY `idx_user_status_created` (`status`, `created_at`),
  CONSTRAINT `chk_user_status` CHECK (`status` IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='小程序用户';

-- 分类
CREATE TABLE IF NOT EXISTS `category` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '分类ID',
  `name` VARCHAR(50) NOT NULL COMMENT '分类名',
  `icon_url` VARCHAR(500) NULL COMMENT '图标',
  `sort` INT NOT NULL DEFAULT 0 COMMENT '排序',
  `status` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '1启用 0停用',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_category_name` (`name`),
  KEY `idx_category_status_sort` (`status`, `sort`),
  CONSTRAINT `chk_category_status` CHECK (`status` IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='活动分类';

-- 活动
CREATE TABLE IF NOT EXISTS `activity` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `title` VARCHAR(100) NOT NULL COMMENT '标题',
  `subtitle` VARCHAR(200) NULL COMMENT '副标题',
  `cover_url` VARCHAR(500) NOT NULL COMMENT '封面图',
  `image_urls` JSON NULL COMMENT '图集URL数组',
  `category_id` BIGINT UNSIGNED NOT NULL COMMENT '分类ID',
  `summary` VARCHAR(500) NULL COMMENT '列表简介',
  `content` LONGTEXT NULL COMMENT '富文本详情',
  `organizer` VARCHAR(100) NULL COMMENT '主办方',
  `contact_name` VARCHAR(50) NULL COMMENT '联系人',
  `contact_phone` VARCHAR(20) NULL COMMENT '联系电话',
  `signup_start_at` DATETIME NOT NULL COMMENT '报名开始',
  `signup_end_at` DATETIME NOT NULL COMMENT '报名截止',
  `start_at` DATETIME NOT NULL COMMENT '活动开始',
  `end_at` DATETIME NOT NULL COMMENT '活动结束',
  `location_name` VARCHAR(200) NOT NULL COMMENT '地点名称',
  `address` VARCHAR(500) NULL COMMENT '详细地址',
  `latitude` DECIMAL(10,7) NULL COMMENT 'GCJ-02 纬度',
  `longitude` DECIMAL(10,7) NULL COMMENT 'GCJ-02 经度',
  `quota` INT UNSIGNED NULL COMMENT '总名额；有场次时为总上限',
  `registration_mode` VARCHAR(20) NOT NULL COMMENT 'fcfs/audit/lottery',
  `waitlist_enabled` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '满额可否候补',
  `pending_occupies_quota` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '待审核是否占名额',
  `require_member_no` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '是否要求会员号',
  `fee` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '报名费，分',
  `payment_timeout_minutes` INT UNSIGNED NOT NULL DEFAULT 15 COMMENT '支付超时分钟',
  `refund_policy` JSON NULL COMMENT '退款规则',
  `checkin_enabled` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '是否开启签到',
  `checkin_methods` JSON NULL COMMENT '签到方式数组',
  `checkin_radius` INT UNSIGNED NULL COMMENT '定位签到半径，米',
  `checkin_before_minutes` INT UNSIGNED NOT NULL DEFAULT 30 COMMENT '开始前多少分钟可签到',
  `checkin_after_minutes` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '结束后多少分钟可签到',
  `remind_before_minutes` INT UNSIGNED NOT NULL DEFAULT 1440 COMMENT '活动提醒提前分钟',
  `share_title` VARCHAR(100) NULL COMMENT '分享标题',
  `share_image_url` VARCHAR(500) NULL COMMENT '分享图',
  `status` VARCHAR(20) NOT NULL DEFAULT 'draft' COMMENT 'draft/published/offline/cancelled',
  `sort` INT NOT NULL DEFAULT 0 COMMENT '列表排序',
  `view_count` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '浏览量',
  `form_id` BIGINT UNSIGNED NULL COMMENT '当前发布表单ID，逻辑外键',
  `created_by` BIGINT UNSIGNED NOT NULL COMMENT '创建管理员',
  `published_at` DATETIME NULL COMMENT '发布时间',
  `deleted_at` DATETIME NULL COMMENT '软删除时间',
  `version` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '乐观锁版本',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_activity_category_status` (`category_id`, `status`),
  KEY `idx_activity_status_sort` (`status`, `sort`),
  KEY `idx_activity_start_at` (`start_at`),
  KEY `idx_activity_published_at` (`published_at`),
  KEY `idx_activity_deleted_at` (`deleted_at`),
  KEY `idx_activity_form_id` (`form_id`),
  KEY `idx_activity_created_by` (`created_by`),
  CONSTRAINT `fk_activity_category` FOREIGN KEY (`category_id`) REFERENCES `category` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_activity_created_by` FOREIGN KEY (`created_by`) REFERENCES `admin_user` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `chk_activity_status` CHECK (`status` IN ('draft','published','offline','cancelled')),
  CONSTRAINT `chk_activity_mode` CHECK (`registration_mode` IN ('fcfs','audit','lottery')),
  CONSTRAINT `chk_activity_time` CHECK (`signup_start_at` < `signup_end_at` AND `signup_end_at` <= `start_at` AND `start_at` < `end_at`),
  CONSTRAINT `chk_activity_flags` CHECK (`waitlist_enabled` IN (0,1) AND `pending_occupies_quota` IN (0,1) AND `require_member_no` IN (0,1) AND `checkin_enabled` IN (0,1)),
  CONSTRAINT `chk_activity_quota` CHECK (`quota` IS NULL OR `quota` > 0),
  CONSTRAINT `chk_activity_radius` CHECK (`checkin_radius` IS NULL OR `checkin_radius` > 0),
  CONSTRAINT `chk_activity_timeout` CHECK (`payment_timeout_minutes` > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='活动';

-- 活动场次
CREATE TABLE IF NOT EXISTS `activity_session` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `activity_id` BIGINT UNSIGNED NOT NULL COMMENT '活动ID',
  `name` VARCHAR(100) NOT NULL COMMENT '场次名',
  `start_at` DATETIME NOT NULL COMMENT '开始',
  `end_at` DATETIME NOT NULL COMMENT '结束',
  `location_name` VARCHAR(200) NULL COMMENT '地点，空则继承活动',
  `address` VARCHAR(500) NULL COMMENT '地址',
  `latitude` DECIMAL(10,7) NULL COMMENT '纬度',
  `longitude` DECIMAL(10,7) NULL COMMENT '经度',
  `quota` INT UNSIGNED NOT NULL COMMENT '名额',
  `sort` INT NOT NULL DEFAULT 0 COMMENT '排序',
  `status` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '1启用 0停用',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_session_activity_sort` (`activity_id`, `sort`),
  KEY `idx_session_status` (`status`),
  CONSTRAINT `fk_session_activity` FOREIGN KEY (`activity_id`) REFERENCES `activity` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `chk_session_status` CHECK (`status` IN (0,1)),
  CONSTRAINT `chk_session_quota` CHECK (`quota` > 0),
  CONSTRAINT `chk_session_time` CHECK (`start_at` < `end_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='活动场次';

-- 活动工作人员
CREATE TABLE IF NOT EXISTS `activity_staff` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `activity_id` BIGINT UNSIGNED NOT NULL COMMENT '活动ID',
  `admin_id` BIGINT UNSIGNED NOT NULL COMMENT '管理员ID',
  `staff_role` VARCHAR(20) NOT NULL COMMENT 'manager/checkin',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_staff_activity_admin` (`activity_id`, `admin_id`),
  KEY `idx_staff_admin` (`admin_id`),
  CONSTRAINT `fk_staff_activity` FOREIGN KEY (`activity_id`) REFERENCES `activity` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_staff_admin` FOREIGN KEY (`admin_id`) REFERENCES `admin_user` (`id`) ON DELETE CASCADE,
  CONSTRAINT `chk_staff_role` CHECK (`staff_role` IN ('manager','checkin'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='活动工作人员';

-- 报名表单（每个版本一条）
CREATE TABLE IF NOT EXISTS `form` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `activity_id` BIGINT UNSIGNED NOT NULL COMMENT '活动ID',
  `title` VARCHAR(100) NOT NULL COMMENT '表单标题',
  `description` VARCHAR(500) NULL COMMENT '表单说明',
  `version` INT UNSIGNED NOT NULL DEFAULT 1 COMMENT '版本号',
  `status` VARCHAR(20) NOT NULL DEFAULT 'draft' COMMENT 'draft/published',
  `created_by` BIGINT UNSIGNED NOT NULL COMMENT '创建管理员',
  `published_at` DATETIME NULL COMMENT '发布时间',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_form_activity_version` (`activity_id`, `version`),
  KEY `idx_form_activity_status` (`activity_id`, `status`),
  KEY `idx_form_created_by` (`created_by`),
  CONSTRAINT `fk_form_activity` FOREIGN KEY (`activity_id`) REFERENCES `activity` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_form_created_by` FOREIGN KEY (`created_by`) REFERENCES `admin_user` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `chk_form_status` CHECK (`status` IN ('draft','published')),
  CONSTRAINT `chk_form_version` CHECK (`version` > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='报名表单版本';

-- 表单字段
CREATE TABLE IF NOT EXISTS `form_field` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `form_id` BIGINT UNSIGNED NOT NULL COMMENT '表单ID',
  `field_key` VARCHAR(50) NOT NULL COMMENT '字段key',
  `type` VARCHAR(20) NOT NULL COMMENT '字段类型',
  `label` VARCHAR(100) NOT NULL COMMENT '标签',
  `placeholder` VARCHAR(200) NULL COMMENT '占位提示',
  `required` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '是否必填',
  `options` JSON NULL COMMENT '选项数组',
  `default_value` VARCHAR(500) NULL COMMENT '默认值',
  `validation` JSON NULL COMMENT '校验规则',
  `help_text` VARCHAR(200) NULL COMMENT '帮助说明',
  `sort` INT NOT NULL DEFAULT 0 COMMENT '排序',
  `conditional` JSON NULL COMMENT '条件显隐',
  `status` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '1启用 0停用',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_field_form_key` (`form_id`, `field_key`),
  KEY `idx_field_form_sort` (`form_id`, `sort`),
  CONSTRAINT `fk_field_form` FOREIGN KEY (`form_id`) REFERENCES `form` (`id`) ON DELETE CASCADE,
  CONSTRAINT `chk_field_required` CHECK (`required` IN (0,1)),
  CONSTRAINT `chk_field_status` CHECK (`status` IN (0,1)),
  CONSTRAINT `chk_field_type` CHECK (`type` IN ('text','textarea','number','phone','idcard','date','datetime','radio','checkbox','select','image','file','region','description','agreement'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='表单字段';

-- 报名记录
CREATE TABLE IF NOT EXISTS `registration` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `registration_no` VARCHAR(32) NOT NULL COMMENT '报名编号',
  `activity_id` BIGINT UNSIGNED NOT NULL COMMENT '活动ID',
  `session_id` BIGINT UNSIGNED NULL COMMENT '场次ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '用户ID',
  `form_id` BIGINT UNSIGNED NOT NULL COMMENT '提交时表单ID',
  `form_snapshot` JSON NOT NULL COMMENT '提交时表单结构快照',
  `form_data` JSON NOT NULL COMMENT '用户填写内容',
  `member_no_snapshot` VARCHAR(50) NULL COMMENT '会员号快照',
  `display_name` VARCHAR(100) NULL COMMENT '展示姓名，冗余',
  `display_phone` VARCHAR(20) NULL COMMENT '展示手机号，冗余',
  `status` VARCHAR(20) NOT NULL COMMENT '报名状态',
  `waitlist_no` INT UNSIGNED NULL COMMENT '候补序号',
  `lottery_result` VARCHAR(20) NOT NULL DEFAULT 'none' COMMENT 'none/won/lost',
  `audit_remark` VARCHAR(500) NULL COMMENT '审核备注',
  `audited_by` BIGINT UNSIGNED NULL COMMENT '审核管理员',
  `audited_at` DATETIME NULL COMMENT '审核时间',
  `source` VARCHAR(20) NOT NULL DEFAULT 'self' COMMENT 'self/admin/import',
  `submit_ip` VARCHAR(45) NULL COMMENT '提交IP',
  `submitted_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '提交时间',
  `cancelled_at` DATETIME NULL COMMENT '取消时间',
  `cancel_reason` VARCHAR(500) NULL COMMENT '取消原因',
  `active_reg_key` VARCHAR(64) GENERATED ALWAYS AS (
    IF(`status` IN ('pending','entered','waitlisted','pending_payment','approved','checked_in'),
       CONCAT(`activity_id`, ':', `user_id`),
       NULL)
  ) STORED COMMENT '有效报名唯一键',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_registration_no` (`registration_no`),
  UNIQUE KEY `uk_registration_active` (`active_reg_key`),
  KEY `idx_reg_activity_status` (`activity_id`, `status`),
  KEY `idx_reg_session_status` (`session_id`, `status`),
  KEY `idx_reg_user_status` (`user_id`, `status`),
  KEY `idx_reg_form` (`form_id`),
  KEY `idx_reg_submitted_at` (`submitted_at`),
  KEY `idx_reg_display_name` (`display_name`),
  KEY `idx_reg_display_phone` (`display_phone`),
  CONSTRAINT `fk_reg_activity` FOREIGN KEY (`activity_id`) REFERENCES `activity` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_reg_session` FOREIGN KEY (`session_id`) REFERENCES `activity_session` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_reg_user` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_reg_form` FOREIGN KEY (`form_id`) REFERENCES `form` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_reg_audited_by` FOREIGN KEY (`audited_by`) REFERENCES `admin_user` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `chk_reg_status` CHECK (`status` IN ('pending','entered','waitlisted','pending_payment','approved','rejected','lost','cancelled','checked_in')),
  CONSTRAINT `chk_reg_lottery` CHECK (`lottery_result` IN ('none','won','lost')),
  CONSTRAINT `chk_reg_source` CHECK (`source` IN ('self','admin','import'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='报名记录';

-- 报名答案明细（推荐启用，用于后台按任意表单字段筛选/导出）
CREATE TABLE IF NOT EXISTS `registration_answer` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `registration_id` BIGINT UNSIGNED NOT NULL COMMENT '报名ID',
  `activity_id` BIGINT UNSIGNED NOT NULL COMMENT '活动ID，冗余用于活动内搜索',
  `form_id` BIGINT UNSIGNED NOT NULL COMMENT '表单ID',
  `field_id` BIGINT UNSIGNED NULL COMMENT '字段ID，可为空',
  `field_key` VARCHAR(50) NOT NULL COMMENT '字段key',
  `field_type` VARCHAR(20) NOT NULL COMMENT '字段类型',
  `value_text` TEXT NULL COMMENT '文本值/脱敏值，用于搜索',
  `value_json` JSON NULL COMMENT '结构化值，如多选/图片数组',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_answer_reg_field` (`registration_id`, `field_key`),
  KEY `idx_answer_activity_field_value` (`activity_id`, `field_key`, `value_text`(191)),
  KEY `idx_answer_form_field_value` (`form_id`, `field_key`, `value_text`(191)),
  CONSTRAINT `fk_answer_registration` FOREIGN KEY (`registration_id`) REFERENCES `registration` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_answer_activity` FOREIGN KEY (`activity_id`) REFERENCES `activity` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_answer_form` FOREIGN KEY (`form_id`) REFERENCES `form` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='报名答案明细';

-- 审核记录
CREATE TABLE IF NOT EXISTS `audit_record` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `registration_id` BIGINT UNSIGNED NOT NULL COMMENT '报名ID',
  `action` VARCHAR(20) NOT NULL COMMENT 'approve/reject/restore',
  `operator_id` BIGINT UNSIGNED NOT NULL COMMENT '管理员ID',
  `remark` VARCHAR(500) NULL COMMENT '备注',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_audit_registration` (`registration_id`, `created_at`),
  KEY `idx_audit_operator` (`operator_id`),
  CONSTRAINT `fk_audit_registration` FOREIGN KEY (`registration_id`) REFERENCES `registration` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_audit_operator` FOREIGN KEY (`operator_id`) REFERENCES `admin_user` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `chk_audit_action` CHECK (`action` IN ('approve','reject','restore'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='报名审核记录';

-- 抽签批次
CREATE TABLE IF NOT EXISTS `lottery_draw` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `activity_id` BIGINT UNSIGNED NOT NULL COMMENT '活动ID',
  `session_id` BIGINT UNSIGNED NULL COMMENT '场次ID',
  `session_key` BIGINT UNSIGNED GENERATED ALWAYS AS (IFNULL(`session_id`, 0)) STORED COMMENT '场次唯一键，无场次为0',
  `draw_no` INT UNSIGNED NOT NULL COMMENT '第几次抽签',
  `quota` INT UNSIGNED NOT NULL COMMENT '本次名额',
  `participant_count` INT UNSIGNED NOT NULL COMMENT '参与人数',
  `winner_count` INT UNSIGNED NOT NULL COMMENT '中签人数',
  `random_seed_hash` VARCHAR(64) NULL COMMENT '随机种子哈希，审计复现',
  `status` VARCHAR(20) NOT NULL DEFAULT 'finished' COMMENT 'finished',
  `drawn_by` BIGINT UNSIGNED NOT NULL COMMENT '操作管理员',
  `drawn_at` DATETIME NOT NULL COMMENT '抽签时间',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_draw_activity_session_no` (`activity_id`, `session_key`, `draw_no`),
  KEY `idx_draw_activity` (`activity_id`, `drawn_at`),
  KEY `idx_draw_session` (`session_id`),
  CONSTRAINT `fk_draw_activity` FOREIGN KEY (`activity_id`) REFERENCES `activity` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_draw_session` FOREIGN KEY (`session_id`) REFERENCES `activity_session` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_draw_admin` FOREIGN KEY (`drawn_by`) REFERENCES `admin_user` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `chk_draw_status` CHECK (`status` IN ('finished'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='抽签批次';

-- 签到记录
CREATE TABLE IF NOT EXISTS `check_in` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `activity_id` BIGINT UNSIGNED NOT NULL COMMENT '活动ID',
  `session_id` BIGINT UNSIGNED NULL COMMENT '场次ID',
  `registration_id` BIGINT UNSIGNED NOT NULL COMMENT '报名ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '用户ID',
  `method` VARCHAR(20) NOT NULL COMMENT 'qrcode/location/code/manual',
  `checked_in_at` DATETIME NOT NULL COMMENT '签到时间',
  `latitude` DECIMAL(10,7) NULL COMMENT '签到纬度',
  `longitude` DECIMAL(10,7) NULL COMMENT '签到经度',
  `distance_m` INT UNSIGNED NULL COMMENT '距活动地点米数',
  `operator_id` BIGINT UNSIGNED NULL COMMENT '手动签到操作人',
  `device_info` VARCHAR(200) NULL COMMENT '设备信息',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_checkin_registration` (`registration_id`),
  KEY `idx_checkin_activity_time` (`activity_id`, `checked_in_at`),
  KEY `idx_checkin_session` (`session_id`),
  KEY `idx_checkin_user` (`user_id`),
  CONSTRAINT `fk_checkin_activity` FOREIGN KEY (`activity_id`) REFERENCES `activity` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_checkin_session` FOREIGN KEY (`session_id`) REFERENCES `activity_session` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_checkin_registration` FOREIGN KEY (`registration_id`) REFERENCES `registration` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_checkin_user` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_checkin_operator` FOREIGN KEY (`operator_id`) REFERENCES `admin_user` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `chk_checkin_method` CHECK (`method` IN ('qrcode','location','code','manual'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='签到记录';

-- 支付订单
CREATE TABLE IF NOT EXISTS `payment_order` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `order_no` VARCHAR(32) NOT NULL COMMENT '订单号',
  `activity_id` BIGINT UNSIGNED NOT NULL COMMENT '活动ID',
  `registration_id` BIGINT UNSIGNED NOT NULL COMMENT '报名ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '用户ID',
  `amount` INT UNSIGNED NOT NULL COMMENT '金额，分',
  `status` VARCHAR(20) NOT NULL COMMENT 'unpaid/paid/closed/refunding/refunded',
  `description` VARCHAR(200) NULL COMMENT '订单描述',
  `prepay_id` VARCHAR(100) NULL COMMENT '微信预支付ID',
  `transaction_id` VARCHAR(100) NULL COMMENT '微信支付单号',
  `expire_at` DATETIME NOT NULL COMMENT '支付截止',
  `paid_at` DATETIME NULL COMMENT '支付时间',
  `refunded_amount` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '已退款金额，分',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_order_no` (`order_no`),
  UNIQUE KEY `uk_order_transaction` (`transaction_id`),
  KEY `idx_order_registration` (`registration_id`),
  KEY `idx_order_activity` (`activity_id`),
  KEY `idx_order_user` (`user_id`),
  KEY `idx_order_status` (`status`),
  KEY `idx_order_created` (`created_at`),
  KEY `idx_order_paid` (`paid_at`),
  CONSTRAINT `fk_order_activity` FOREIGN KEY (`activity_id`) REFERENCES `activity` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_order_registration` FOREIGN KEY (`registration_id`) REFERENCES `registration` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_order_user` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `chk_order_status` CHECK (`status` IN ('unpaid','paid','closed','refunding','refunded')),
  CONSTRAINT `chk_order_refunded` CHECK (`refunded_amount` <= `amount`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='支付订单';

-- 退款单
CREATE TABLE IF NOT EXISTS `refund_order` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `refund_no` VARCHAR(32) NOT NULL COMMENT '退款单号',
  `order_id` BIGINT UNSIGNED NOT NULL COMMENT '支付订单ID',
  `registration_id` BIGINT UNSIGNED NOT NULL COMMENT '报名ID',
  `amount` INT UNSIGNED NOT NULL COMMENT '退款金额，分',
  `reason` VARCHAR(200) NULL COMMENT '退款原因',
  `status` VARCHAR(20) NOT NULL COMMENT 'processing/success/failed',
  `wx_refund_id` VARCHAR(100) NULL COMMENT '微信退款单号',
  `fail_reason` VARCHAR(500) NULL COMMENT '失败原因',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `success_at` DATETIME NULL COMMENT '退款成功时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_refund_no` (`refund_no`),
  UNIQUE KEY `uk_refund_wx` (`wx_refund_id`),
  KEY `idx_refund_order` (`order_id`),
  KEY `idx_refund_registration` (`registration_id`),
  KEY `idx_refund_status` (`status`),
  KEY `idx_refund_created` (`created_at`),
  CONSTRAINT `fk_refund_order` FOREIGN KEY (`order_id`) REFERENCES `payment_order` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_refund_registration` FOREIGN KEY (`registration_id`) REFERENCES `registration` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `chk_refund_status` CHECK (`status` IN ('processing','success','failed')),
  CONSTRAINT `chk_refund_amount` CHECK (`amount` > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='退款单';

-- 订阅消息模板
CREATE TABLE IF NOT EXISTS `message_template` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '模板ID',
  `code` VARCHAR(50) NOT NULL COMMENT '模板编码',
  `name` VARCHAR(100) NOT NULL COMMENT '模板名称',
  `template_id` VARCHAR(100) NOT NULL DEFAULT '' COMMENT '微信模板ID',
  `title` VARCHAR(100) NULL COMMENT '站内标题模板',
  `content` VARCHAR(500) NULL COMMENT '站内内容模板',
  `enabled` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '是否启用',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_template_code` (`code`),
  CONSTRAINT `chk_template_enabled` CHECK (`enabled` IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='订阅消息模板';

-- 订阅授权余额
CREATE TABLE IF NOT EXISTS `subscribe_grant` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '用户ID',
  `template_code` VARCHAR(50) NOT NULL COMMENT '模板编码',
  `remaining_count` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '剩余可发送次数',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_grant_user_template` (`user_id`, `template_code`),
  KEY `idx_grant_template` (`template_code`),
  CONSTRAINT `fk_grant_user` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE CASCADE,
  CONSTRAINT `chk_grant_count` CHECK (`remaining_count` BETWEEN 0 AND 3)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='订阅授权余额';

-- 订阅消息发送记录
CREATE TABLE IF NOT EXISTS `subscribe_message` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '用户ID',
  `openid` VARCHAR(64) NOT NULL COMMENT '接收人openid',
  `template_code` VARCHAR(50) NOT NULL COMMENT '模板编码',
  `template_id` VARCHAR(100) NOT NULL COMMENT '微信模板ID',
  `page` VARCHAR(200) NULL COMMENT '跳转页面',
  `data` JSON NOT NULL COMMENT '模板数据',
  `status` VARCHAR(20) NOT NULL COMMENT 'pending/success/failed',
  `error_code` VARCHAR(50) NULL COMMENT '微信错误码',
  `error_msg` VARCHAR(500) NULL COMMENT '错误信息',
  `sent_at` DATETIME NULL COMMENT '发送时间',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_submsg_user` (`user_id`, `created_at`),
  KEY `idx_submsg_status` (`status`),
  KEY `idx_submsg_sent` (`sent_at`),
  CONSTRAINT `fk_submsg_user` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE CASCADE,
  CONSTRAINT `chk_submsg_status` CHECK (`status` IN ('pending','success','failed'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='订阅消息发送记录';

-- 站内消息
CREATE TABLE IF NOT EXISTS `notification` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '用户ID',
  `type` VARCHAR(30) NOT NULL COMMENT '消息类型',
  `title` VARCHAR(100) NOT NULL COMMENT '标题',
  `content` VARCHAR(500) NOT NULL COMMENT '内容',
  `related_type` VARCHAR(30) NULL COMMENT 'activity/registration/order',
  `related_id` BIGINT UNSIGNED NULL COMMENT '关联ID',
  `is_read` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '是否已读',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `read_at` DATETIME NULL COMMENT '阅读时间',
  PRIMARY KEY (`id`),
  KEY `idx_notification_user_read_time` (`user_id`, `is_read`, `created_at`),
  KEY `idx_notification_related` (`related_type`, `related_id`),
  CONSTRAINT `fk_notification_user` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE CASCADE,
  CONSTRAINT `chk_notification_read` CHECK (`is_read` IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='站内消息';

-- 分享记录
CREATE TABLE IF NOT EXISTS `share_record` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '分享人',
  `activity_id` BIGINT UNSIGNED NOT NULL COMMENT '活动ID',
  `channel` VARCHAR(20) NOT NULL COMMENT 'friend/group/timeline/poster',
  `inviter_id` BIGINT UNSIGNED NULL COMMENT '邀请人',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_share_activity` (`activity_id`, `created_at`),
  KEY `idx_share_user` (`user_id`),
  KEY `idx_share_inviter` (`inviter_id`),
  CONSTRAINT `fk_share_user` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_share_activity` FOREIGN KEY (`activity_id`) REFERENCES `activity` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_share_inviter` FOREIGN KEY (`inviter_id`) REFERENCES `user` (`id`) ON DELETE SET NULL,
  CONSTRAINT `chk_share_channel` CHECK (`channel` IN ('friend','group','timeline','poster'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='分享记录';

-- 轮播图
CREATE TABLE IF NOT EXISTS `banner` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `image_url` VARCHAR(500) NOT NULL COMMENT '图片',
  `link_type` VARCHAR(20) NOT NULL COMMENT 'activity/url/none',
  `link_value` VARCHAR(500) NULL COMMENT '活动ID或链接',
  `sort` INT NOT NULL DEFAULT 0 COMMENT '排序',
  `status` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '1启用 0停用',
  `start_at` DATETIME NULL COMMENT '生效开始',
  `end_at` DATETIME NULL COMMENT '生效结束',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_banner_status_sort` (`status`, `sort`),
  KEY `idx_banner_time` (`start_at`, `end_at`),
  CONSTRAINT `chk_banner_link` CHECK (`link_type` IN ('activity','url','none')),
  CONSTRAINT `chk_banner_status` CHECK (`status` IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='轮播图';

-- 公告
CREATE TABLE IF NOT EXISTS `notice` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `title` VARCHAR(100) NOT NULL COMMENT '标题',
  `content` TEXT NOT NULL COMMENT '内容',
  `type` VARCHAR(20) NOT NULL COMMENT 'popup/scroll',
  `sort` INT NOT NULL DEFAULT 0 COMMENT '排序',
  `status` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '1启用 0停用',
  `published_at` DATETIME NULL COMMENT '发布时间',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_announcement_status_sort` (`status`, `sort`),
  CONSTRAINT `chk_announcement_type` CHECK (`type` IN ('popup','scroll')),
  CONSTRAINT `chk_announcement_status` CHECK (`status` IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='公告';

-- 文件
CREATE TABLE IF NOT EXISTS `file` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `url` VARCHAR(500) NOT NULL COMMENT '访问地址',
  `name` VARCHAR(200) NOT NULL COMMENT '文件名',
  `size` INT UNSIGNED NOT NULL COMMENT '大小，字节',
  `mime_type` VARCHAR(100) NOT NULL COMMENT 'MIME类型',
  `biz_type` VARCHAR(30) NOT NULL COMMENT 'activity/avatar/form/notice/banner',
  `uploader_type` VARCHAR(20) NOT NULL COMMENT 'user/admin',
  `uploader_id` BIGINT UNSIGNED NULL COMMENT '上传人ID',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_file_uploader` (`uploader_type`, `uploader_id`),
  KEY `idx_file_biz` (`biz_type`),
  KEY `idx_file_created` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='文件';

-- 操作日志
CREATE TABLE IF NOT EXISTS `operation_log` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `operator_type` VARCHAR(20) NOT NULL COMMENT 'admin/system',
  `operator_id` BIGINT UNSIGNED NULL COMMENT '操作人ID',
  `action` VARCHAR(100) NOT NULL COMMENT '动作编码',
  `target_type` VARCHAR(30) NULL COMMENT '目标类型',
  `target_id` BIGINT UNSIGNED NULL COMMENT '目标ID',
  `detail` JSON NULL COMMENT '变更详情',
  `ip` VARCHAR(45) NULL COMMENT 'IP',
  `user_agent` VARCHAR(500) NULL COMMENT 'UA',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_op_operator` (`operator_type`, `operator_id`, `created_at`),
  KEY `idx_op_action` (`action`, `created_at`),
  KEY `idx_op_target` (`target_type`, `target_id`),
  KEY `idx_op_created` (`created_at`),
  CONSTRAINT `chk_op_type` CHECK (`operator_type` IN ('admin','system'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='操作日志';

-- 系统参数
CREATE TABLE IF NOT EXISTS `system_config` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID',
  `config_key` VARCHAR(100) NOT NULL COMMENT '参数键',
  `config_value` TEXT NULL COMMENT '参数值',
  `description` VARCHAR(500) NULL COMMENT '说明',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_config_key` (`config_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='系统参数';
