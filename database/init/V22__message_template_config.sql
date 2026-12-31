-- 配置微信订阅消息模板 ID 与字段关键词映射
-- 适用于 MariaDB 10.11；已有数据库需要手动执行一次

SET NAMES utf8mb4;

UPDATE `message_template`
SET
  `template_id` = '7gyVdzznh_Zvdh_n8fWBkbb_ZGyfLjCU1uwzA_3xYrk',
  `enabled` = 1,
  `field_config` = '{"activity": "thing4", "time": "date5", "organizer": "thing11", "participation": "thing12"}'
WHERE `code` = 'EVENT_REMIND';

UPDATE `message_template`
SET
  `template_id` = '7gyVdzznh_Zvdh_n8fWBkaiQv79HvYuk25G00JnKBQ4',
  `enabled` = 1,
  `field_config` = '{"activity": "thing4", "time": "date3", "location": "thing6", "tip": "thing7"}'
WHERE `code` = 'ACTIVITY_CHANGED';
