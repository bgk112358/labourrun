-- ============================================================
-- 微信活动报名小程序 - 初始化数据
-- 文件: V02__seed.sql
-- 说明:
--   1. 权限、角色、角色权限、分类、系统参数、订阅消息模板。
--   2. 管理员账号由应用启动脚本创建，不在此文件写默认密码。
--   3. 可重复执行：唯一键冲突时更新或忽略。
-- ============================================================

SET NAMES utf8mb4;
SET time_zone = '+08:00';
SET sql_mode = 'STRICT_TRANS_TABLES,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION,NO_ZERO_DATE,NO_ZERO_IN_DATE';

START TRANSACTION;

INSERT INTO `permission` (`id`, `code`, `name`, `module`) VALUES
(1,  'dashboard:view',       '查看工作台',   'dashboard'),
(2,  'activity:list',        '活动列表',     'activity'),
(3,  'activity:create',      '新建活动',     'activity'),
(4,  'activity:edit',        '编辑活动',     'activity'),
(5,  'activity:publish',     '发布/下架',    'activity'),
(6,  'activity:delete',      '删除活动',     'activity'),
(7,  'activity:copy',        '复制活动',     'activity'),
(8,  'session:manage',       '场次管理',     'session'),
(9,  'form:view',            '查看表单',     'form'),
(10, 'form:edit',            '编辑表单',     'form'),
(11, 'form:publish',         '发布表单',     'form'),
(12, 'registration:list',    '报名列表',     'registration'),
(13, 'registration:view',    '报名详情',     'registration'),
(14, 'registration:audit',   '审核报名',     'registration'),
(15, 'registration:cancel',  '取消报名',     'registration'),
(16, 'registration:promote', '候补转正',     'registration'),
(17, 'registration:export',  '导出报名',     'registration'),
(18, 'registration:sensitive','敏感字段查看', 'registration'),
(19, 'lottery:manage',       '抽签管理',     'lottery'),
(20, 'checkin:manage',       '签到管理',     'checkin'),
(21, 'checkin:scan',         '扫码核销',     'checkin'),
(22, 'checkin:export',       '导出签到',     'checkin'),
(23, 'order:list',           '订单列表',     'order'),
(24, 'order:view',           '订单详情',     'order'),
(25, 'order:refund',         '退款',         'order'),
(26, 'order:export',         '导出订单',     'order'),
(27, 'user:list',            '用户列表',     'user'),
(28, 'user:view',            '用户详情',     'user'),
(29, 'user:manage',          '用户管理',     'user'),
(30, 'content:manage',       '内容管理',     'content'),
(31, 'message:manage',       '消息管理',     'message'),
(32, 'stats:view',           '查看统计',     'stats'),
(33, 'stats:export',         '导出统计',     'stats'),
(34, 'system:admin',         '管理员管理',   'system'),
(35, 'system:role',          '角色权限',     'system'),
(36, 'system:log',           '操作日志',     'system'),
(37, 'system:config',        '系统参数',     'system'),
(38, 'file:upload',          '文件上传',     'file')
ON DUPLICATE KEY UPDATE
  `name` = VALUES(`name`),
  `module` = VALUES(`module`);

INSERT INTO `role` (`id`, `name`, `code`, `description`, `data_scope`) VALUES
(1, '超级管理员', 'super_admin',    '全部权限',             'all'),
(2, '活动管理员', 'activity_admin', '活动、表单、报名、签到', 'assigned'),
(3, '审核员',     'auditor',        '报名审核',             'assigned'),
(4, '签到员',     'checkin_staff',  '现场签到核销',         'assigned'),
(5, '财务',       'finance',        '订单、退款、统计',       'all'),
(6, '内容管理员', 'content_admin',  '内容与消息',           'all')
ON DUPLICATE KEY UPDATE
  `name` = VALUES(`name`),
  `description` = VALUES(`description`),
  `data_scope` = VALUES(`data_scope`);

-- 超级管理员：全部
INSERT IGNORE INTO `role_permission` (`role_id`, `permission_id`)
SELECT 1, `id` FROM `permission`;

-- 活动管理员
INSERT IGNORE INTO `role_permission` (`role_id`, `permission_id`)
SELECT 2, `id` FROM `permission`
WHERE `code` IN (
  'dashboard:view',
  'activity:list','activity:create','activity:edit','activity:publish','activity:copy',
  'session:manage',
  'form:view','form:edit','form:publish',
  'registration:list','registration:view','registration:audit','registration:cancel',
  'registration:promote','registration:export',
  'lottery:manage',
  'checkin:manage','checkin:scan','checkin:export',
  'stats:view',
  'file:upload'
);

-- 审核员
INSERT IGNORE INTO `role_permission` (`role_id`, `permission_id`)
SELECT 3, `id` FROM `permission`
WHERE `code` IN (
  'dashboard:view',
  'activity:list',
  'registration:list','registration:view','registration:audit',
  'stats:view'
);

-- 签到员
INSERT IGNORE INTO `role_permission` (`role_id`, `permission_id`)
SELECT 4, `id` FROM `permission`
WHERE `code` IN (
  'dashboard:view',
  'activity:list',
  'checkin:manage','checkin:scan','checkin:export'
);

-- 财务
INSERT IGNORE INTO `role_permission` (`role_id`, `permission_id`)
SELECT 5, `id` FROM `permission`
WHERE `code` IN (
  'dashboard:view',
  'activity:list',
  'order:list','order:view','order:refund','order:export',
  'stats:view','stats:export'
);

-- 内容管理员
INSERT IGNORE INTO `role_permission` (`role_id`, `permission_id`)
SELECT 6, `id` FROM `permission`
WHERE `code` IN (
  'dashboard:view',
  'activity:list',
  'content:manage',
  'message:manage',
  'stats:view'
);

INSERT INTO `category` (`id`, `name`, `sort`, `status`) VALUES
(1, '体育',     1, 1),
(2, '文娱',     2, 1),
(3, '培训',     3, 1),
(4, '志愿服务', 4, 1),
(5, '亲子',     5, 1),
(6, '其他',     6, 1)
ON DUPLICATE KEY UPDATE
  `sort` = VALUES(`sort`),
  `status` = VALUES(`status`);

INSERT INTO `system_config` (`id`, `config_key`, `config_value`, `description`) VALUES
(1,  'registration.rate_limit_per_minute', '10',    '报名接口每分钟限流'),
(2,  'checkin.location_tolerance_m',       '100',   '定位签到精度容差上限，米'),
(3,  'checkin.code_ttl_seconds',           '60',    '数字签到码有效期'),
(4,  'checkin.ticket_ttl_seconds',         '300',   '签到二维码ticket有效期'),
(5,  'export.max_rows',                    '10000', '单次导出最大行数'),
(6,  'notify.remind_default_minutes',      '1440',  '默认活动提醒提前分钟'),
(7,  'upload.max_size_mb',                 '10',    '上传文件大小上限'),
(8,  'activity.payment_timeout_minutes',   '15',    '默认支付超时分钟'),
(9,  'registration.form_data_max_kb',      '50',    '报名表单数据大小上限'),
(10, 'stats.default_range_days',           '30',    '统计默认时间范围')
ON DUPLICATE KEY UPDATE
  `config_value` = VALUES(`config_value`),
  `description` = VALUES(`description`);

INSERT INTO `message_template` (`id`, `code`, `name`, `template_id`, `title`, `content`, `enabled`) VALUES
(1, 'SIGNUP_SUCCESS',     '报名成功通知',       '', '报名成功', '您已成功报名「{activityName}」', 0),
(2, 'AUDIT_RESULT',       '审核结果通知',       '', '审核结果', '「{activityName}」审核结果：{result}', 0),
(3, 'WAITLIST_PROMOTED',  '候补转正通知',       '', '候补转正', '您已候补转正「{activityName}」，请尽快完成支付', 0),
(4, 'LOTTERY_RESULT',     '抽签结果通知',       '', '抽签结果', '「{activityName}」抽签结果：{result}', 0),
(5, 'PAYMENT_SUCCESS',    '支付成功通知',       '', '支付成功', '「{activityName}」支付成功，金额 {amount} 元', 0),
(6, 'EVENT_REMIND',       '活动开始提醒',       '', '活动提醒', '「{activityName}」将于 {startAt} 开始，地点：{location}', 0),
(7, 'ACTIVITY_CHANGED',   '活动变更/取消通知',  '', '活动变更', '「{activityName}」有变更：{changeSummary}', 0),
(8, 'REFUND_RESULT',      '退款结果通知',       '', '退款结果', '「{activityName}」退款 {amount} 元，结果：{result}', 0)
ON DUPLICATE KEY UPDATE
  `name` = VALUES(`name`),
  `title` = VALUES(`title`),
  `content` = VALUES(`content`);

COMMIT;
