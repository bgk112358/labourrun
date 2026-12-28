-- ============================================================
-- 剧本杀游戏模块（多人剧本 + 单人推理）
-- 文件: V07__script_game.sql
-- 适用: MariaDB 10.11
-- 说明:
--   1. 新增剧本、角色、分幕、线索、任务、投票、结局、单人推理题目/尝试、
--      游戏房间及房间内进度相关表。
--   2. 新增剧本模块权限并授权给超级管理员、项目管理员。
--   3. 可重复执行：使用 CREATE TABLE IF NOT EXISTS / INSERT IGNORE。
-- ============================================================

SET NAMES utf8mb4;
SET time_zone = '+08:00';
SET sql_mode = 'STRICT_TRANS_TABLES,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION,NO_ZERO_DATE,NO_ZERO_IN_DATE';

-- ---------- 剧本 ----------
CREATE TABLE IF NOT EXISTS `script` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '雪花ID；示例模板使用固定ID',
  `game_mode` VARCHAR(20) NOT NULL DEFAULT 'multi' COMMENT 'multi多人剧本 solo单人推理',
  `title` VARCHAR(100) NOT NULL COMMENT '剧本名称',
  `subtitle` VARCHAR(200) NULL COMMENT '副标题',
  `cover_url` VARCHAR(500) NULL COMMENT '封面URL，16:9',
  `author` VARCHAR(100) NULL COMMENT '作者',
  `difficulty` VARCHAR(20) NOT NULL DEFAULT 'medium' COMMENT 'easy/medium/hard',
  `duration_minutes` INT UNSIGNED NOT NULL DEFAULT 180 COMMENT '预计时长（分钟）',
  `min_players` SMALLINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '最少人数；单人本为1',
  `max_players` SMALLINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '最多人数；单人本为1',
  `tags` JSON NULL COMMENT '标签数组',
  `summary` VARCHAR(500) NOT NULL COMMENT '简介（不剧透）',
  `background` MEDIUMTEXT NULL COMMENT '故事背景/案情介绍（不剧透）',
  `notice` TEXT NULL COMMENT '玩家须知',
  `search_points_per_act` SMALLINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '多人本每幕每人搜证次数；单人本忽略',
  `truth_content` MEDIUMTEXT NULL COMMENT '完整真相复盘（单人本为结案解析）',
  `host_guide` MEDIUMTEXT NULL COMMENT '房主主持提示',
  `status` VARCHAR(20) NOT NULL DEFAULT 'draft' COMMENT 'draft/published/offline',
  `sort_order` INT NOT NULL DEFAULT 0 COMMENT '排序权重',
  `created_by` BIGINT UNSIGNED NULL COMMENT '创建管理员；系统模板为NULL',
  `updated_by` BIGINT UNSIGNED NULL COMMENT '最后修改管理员',
  `published_at` DATETIME NULL COMMENT '发布时间',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_script_status` (`game_mode`, `status`, `sort_order`, `updated_at`),
  KEY `idx_script_title` (`title`),
  CONSTRAINT `chk_script_mode` CHECK (`game_mode` IN ('multi','solo')),
  CONSTRAINT `chk_script_difficulty` CHECK (`difficulty` IN ('easy','medium','hard')),
  CONSTRAINT `chk_script_status` CHECK (`status` IN ('draft','published','offline')),
  CONSTRAINT `chk_script_players` CHECK (
    `min_players` BETWEEN 1 AND 12
    AND `max_players` BETWEEN 1 AND 12
    AND `min_players` <= `max_players`
  ),
  CONSTRAINT `chk_script_search_points` CHECK (`search_points_per_act` BETWEEN 0 AND 5),
  CONSTRAINT `fk_script_created_by` FOREIGN KEY (`created_by`) REFERENCES `admin_user` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_script_updated_by` FOREIGN KEY (`updated_by`) REFERENCES `admin_user` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='剧本/单人推理';

-- ---------- 多人剧本：角色 ----------
CREATE TABLE IF NOT EXISTS `script_character` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '角色ID',
  `script_id` BIGINT UNSIGNED NOT NULL COMMENT '剧本ID',
  `name` VARCHAR(50) NOT NULL COMMENT '角色名称',
  `emoji` VARCHAR(20) NULL COMMENT '角色图标',
  `avatar_url` VARCHAR(500) NULL COMMENT '角色头像',
  `public_profile` VARCHAR(500) NOT NULL COMMENT '公开简介（不剧透）',
  `is_answer` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '1=答案角色，揭晓前不得下发',
  `sort_order` INT NOT NULL DEFAULT 0 COMMENT '排序',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_script_character_name` (`script_id`, `name`),
  KEY `idx_script_character_sort` (`script_id`, `sort_order`),
  CONSTRAINT `chk_script_character_answer` CHECK (`is_answer` IN (0,1)),
  CONSTRAINT `fk_script_character_script` FOREIGN KEY (`script_id`) REFERENCES `script` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='剧本角色';

-- ---------- 多人剧本：分幕 ----------
CREATE TABLE IF NOT EXISTS `script_act` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '幕ID',
  `script_id` BIGINT UNSIGNED NOT NULL COMMENT '剧本ID',
  `act_no` SMALLINT UNSIGNED NOT NULL COMMENT '幕序号，从1开始',
  `title` VARCHAR(100) NOT NULL COMMENT '幕标题',
  `public_content` MEDIUMTEXT NOT NULL COMMENT '本幕公共剧情',
  `host_tips` TEXT NULL COMMENT '仅房主可见提示',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_script_act_no` (`script_id`, `act_no`),
  CONSTRAINT `chk_script_act_no` CHECK (`act_no` BETWEEN 1 AND 20),
  CONSTRAINT `fk_script_act_script` FOREIGN KEY (`script_id`) REFERENCES `script` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='剧本分幕';

-- ---------- 多人剧本：角色分幕内容 ----------
CREATE TABLE IF NOT EXISTS `script_character_act` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '主键',
  `script_id` BIGINT UNSIGNED NOT NULL COMMENT '剧本ID',
  `character_id` BIGINT UNSIGNED NOT NULL COMMENT '角色ID',
  `act_no` SMALLINT UNSIGNED NOT NULL COMMENT '幕序号',
  `content` MEDIUMTEXT NULL COMMENT '该角色在该幕的剧本内容',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_character_act` (`character_id`, `act_no`),
  KEY `idx_character_act_script` (`script_id`, `act_no`),
  CONSTRAINT `fk_character_act_script` FOREIGN KEY (`script_id`) REFERENCES `script` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_character_act_character` FOREIGN KEY (`character_id`) REFERENCES `script_character` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='角色分幕剧本内容';

-- ---------- 多人剧本：线索 ----------
CREATE TABLE IF NOT EXISTS `script_clue` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '线索ID',
  `script_id` BIGINT UNSIGNED NOT NULL COMMENT '剧本ID',
  `act_no` SMALLINT UNSIGNED NOT NULL COMMENT '所属幕',
  `clue_type` VARCHAR(20) NOT NULL COMMENT 'public/searchable/private',
  `character_id` BIGINT UNSIGNED NULL COMMENT 'private线索所属角色',
  `title` VARCHAR(100) NOT NULL COMMENT '线索标题',
  `content` TEXT NOT NULL COMMENT '线索内容',
  `search_target` VARCHAR(100) NULL COMMENT '可搜证线索的搜查对象',
  `search_limit` SMALLINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '搜查对象可搜出上限',
  `sort_order` INT NOT NULL DEFAULT 0 COMMENT '排序',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_clue_script_act` (`script_id`, `act_no`, `clue_type`),
  KEY `idx_clue_target` (`script_id`, `act_no`, `search_target`),
  CONSTRAINT `chk_clue_type` CHECK (`clue_type` IN ('public','searchable','private')),
  CONSTRAINT `chk_clue_search_limit` CHECK (`search_limit` BETWEEN 1 AND 20),
  CONSTRAINT `fk_clue_script` FOREIGN KEY (`script_id`) REFERENCES `script` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_clue_character` FOREIGN KEY (`character_id`) REFERENCES `script_character` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='剧本线索';

-- ---------- 多人剧本：角色任务 ----------
CREATE TABLE IF NOT EXISTS `script_task` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '任务ID',
  `script_id` BIGINT UNSIGNED NOT NULL COMMENT '剧本ID',
  `act_no` SMALLINT UNSIGNED NOT NULL COMMENT '所属幕',
  `character_id` BIGINT UNSIGNED NOT NULL COMMENT '所属角色',
  `title` VARCHAR(100) NOT NULL COMMENT '任务标题',
  `description` TEXT NULL COMMENT '任务说明',
  `sort_order` INT NOT NULL DEFAULT 0 COMMENT '排序',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_task_script_act` (`script_id`, `act_no`, `character_id`),
  CONSTRAINT `fk_task_script` FOREIGN KEY (`script_id`) REFERENCES `script` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_task_character` FOREIGN KEY (`character_id`) REFERENCES `script_character` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='剧本角色任务';

-- ---------- 多人剧本：投票题 ----------
CREATE TABLE IF NOT EXISTS `script_vote` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '投票题ID',
  `script_id` BIGINT UNSIGNED NOT NULL COMMENT '剧本ID',
  `act_no` SMALLINT UNSIGNED NOT NULL COMMENT '所属幕',
  `title` VARCHAR(100) NOT NULL COMMENT '投票题标题',
  `description` TEXT NULL COMMENT '投票说明',
  `allow_abstain` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '1允许弃权 0不允许',
  `is_culprit_vote` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '1指认凶手题，仅最后一幕一道',
  `sort_order` INT NOT NULL DEFAULT 0 COMMENT '排序',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_vote_script_act` (`script_id`, `act_no`, `sort_order`),
  CONSTRAINT `chk_vote_abstain` CHECK (`allow_abstain` IN (0,1)),
  CONSTRAINT `chk_vote_culprit` CHECK (`is_culprit_vote` IN (0,1)),
  CONSTRAINT `fk_vote_script` FOREIGN KEY (`script_id`) REFERENCES `script` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='剧本投票题';

-- ---------- 多人剧本：结局 ----------
CREATE TABLE IF NOT EXISTS `script_ending` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '结局ID',
  `script_id` BIGINT UNSIGNED NOT NULL COMMENT '剧本ID',
  `ending_type` VARCHAR(20) NOT NULL COMMENT 'correct/wrong',
  `title` VARCHAR(100) NOT NULL COMMENT '结局标题',
  `content` MEDIUMTEXT NOT NULL COMMENT '结局内容',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_ending_script_type` (`script_id`, `ending_type`),
  CONSTRAINT `chk_ending_type` CHECK (`ending_type` IN ('correct','wrong')),
  CONSTRAINT `fk_ending_script` FOREIGN KEY (`script_id`) REFERENCES `script` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='剧本结局';

-- ---------- 单人推理：案情线索 ----------
CREATE TABLE IF NOT EXISTS `script_solo_clue` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '线索ID',
  `script_id` BIGINT UNSIGNED NOT NULL COMMENT '单人推理剧本ID',
  `title` VARCHAR(100) NOT NULL COMMENT '线索标题',
  `content` TEXT NOT NULL COMMENT '线索内容',
  `sort_order` INT NOT NULL DEFAULT 0 COMMENT '排序',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_solo_clue_script` (`script_id`, `sort_order`),
  CONSTRAINT `fk_solo_clue_script` FOREIGN KEY (`script_id`) REFERENCES `script` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='单人推理案情线索';

-- ---------- 单人推理：题目 ----------
CREATE TABLE IF NOT EXISTS `script_solo_question` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '题目ID',
  `script_id` BIGINT UNSIGNED NOT NULL COMMENT '单人推理剧本ID',
  `question_type` VARCHAR(20) NOT NULL COMMENT 'single/multiple/judge',
  `prompt` TEXT NOT NULL COMMENT '题干',
  `options` JSON NULL COMMENT '选项数组 [{key,text}]；判断题可为空',
  `correct_answer` JSON NOT NULL COMMENT '正确答案：单选/判断字符串，多选字符串数组',
  `explanation` TEXT NULL COMMENT '答案解析',
  `score` SMALLINT UNSIGNED NOT NULL DEFAULT 10 COMMENT '分值',
  `sort_order` INT NOT NULL DEFAULT 0 COMMENT '排序',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_solo_question_script` (`script_id`, `sort_order`),
  CONSTRAINT `chk_solo_question_type` CHECK (`question_type` IN ('single','multiple','judge')),
  CONSTRAINT `chk_solo_question_score` CHECK (`score` BETWEEN 1 AND 100),
  CONSTRAINT `fk_solo_question_script` FOREIGN KEY (`script_id`) REFERENCES `script` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='单人推理题目';

-- ---------- 单人推理：作答记录 ----------
CREATE TABLE IF NOT EXISTS `script_solo_attempt` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '尝试ID',
  `script_id` BIGINT UNSIGNED NOT NULL COMMENT '单人推理剧本ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '用户ID',
  `answers` JSON NOT NULL COMMENT '提交答案快照',
  `score` SMALLINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '得分',
  `total_score` SMALLINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '总分',
  `correct_count` SMALLINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '答对题数',
  `question_count` SMALLINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '题目数',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_solo_attempt_user` (`user_id`, `created_at`),
  KEY `idx_solo_attempt_script_user` (`script_id`, `user_id`, `created_at`),
  CONSTRAINT `fk_solo_attempt_script` FOREIGN KEY (`script_id`) REFERENCES `script` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_solo_attempt_user` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='单人推理作答记录';

-- ---------- 多人游戏房间 ----------
CREATE TABLE IF NOT EXISTS `script_room` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '房间ID（雪花ID）',
  `room_code` VARCHAR(10) NOT NULL COMMENT '6位房间码，全局唯一',
  `script_id` BIGINT UNSIGNED NOT NULL COMMENT '来源剧本ID',
  `script_snapshot` LONGTEXT NOT NULL COMMENT '创建房间时固化的剧本快照JSON',
  `host_user_id` BIGINT UNSIGNED NOT NULL COMMENT '房主用户ID',
  `status` VARCHAR(20) NOT NULL DEFAULT 'waiting' COMMENT 'waiting/playing/finished/dissolved',
  `phase` VARCHAR(20) NOT NULL DEFAULT 'lobby' COMMENT 'lobby/reading/search/discussion/voting/reveal',
  `current_act_no` SMALLINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '当前幕，0表示大厅',
  `version` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '状态版本号，每次变化递增',
  `started_at` DATETIME NULL COMMENT '开始时间',
  `finished_at` DATETIME NULL COMMENT '结束时间',
  `last_active_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '最近活动时间',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_script_room_code` (`room_code`),
  KEY `idx_script_room_status` (`status`, `last_active_at`),
  KEY `idx_script_room_host` (`host_user_id`, `created_at`),
  KEY `idx_script_room_script` (`script_id`),
  CONSTRAINT `chk_script_room_status` CHECK (`status` IN ('waiting','playing','finished','dissolved')),
  CONSTRAINT `chk_script_room_phase` CHECK (`phase` IN ('lobby','reading','search','discussion','voting','reveal')),
  CONSTRAINT `fk_script_room_script` FOREIGN KEY (`script_id`) REFERENCES `script` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_script_room_host` FOREIGN KEY (`host_user_id`) REFERENCES `user` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='剧本杀游戏房间';

CREATE TABLE IF NOT EXISTS `script_room_player` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '主键（雪花ID）',
  `room_id` BIGINT UNSIGNED NOT NULL COMMENT '房间ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '用户ID',
  `character_id` BIGINT UNSIGNED NULL COMMENT '分配的角色ID（快照角色ID）',
  `is_host` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '是否房主',
  `status` VARCHAR(20) NOT NULL DEFAULT 'active' COMMENT 'active/left/removed',
  `joined_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '加入时间',
  `left_at` DATETIME NULL COMMENT '离开时间',
  `last_seen_at` DATETIME NULL COMMENT '最近活动时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_room_player_user` (`room_id`, `user_id`),
  UNIQUE KEY `uk_room_player_character` (`room_id`, `character_id`),
  KEY `idx_room_player_user` (`user_id`, `status`),
  CONSTRAINT `chk_room_player_host` CHECK (`is_host` IN (0,1)),
  CONSTRAINT `chk_room_player_status` CHECK (`status` IN ('active','left','removed')),
  CONSTRAINT `fk_room_player_room` FOREIGN KEY (`room_id`) REFERENCES `script_room` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_room_player_user` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='剧本杀房间成员';

CREATE TABLE IF NOT EXISTS `script_room_search` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '主键（雪花ID）',
  `room_id` BIGINT UNSIGNED NOT NULL COMMENT '房间ID',
  `act_no` SMALLINT UNSIGNED NOT NULL COMMENT '幕序号',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '搜证玩家',
  `clue_id` BIGINT UNSIGNED NOT NULL COMMENT '线索ID（快照ID）',
  `search_target` VARCHAR(100) NOT NULL COMMENT '搜查对象',
  `is_shared` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '是否已公开到房间',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_room_search_clue` (`room_id`, `clue_id`),
  KEY `idx_room_search_user` (`room_id`, `act_no`, `user_id`),
  KEY `idx_room_search_target` (`room_id`, `act_no`, `search_target`),
  CONSTRAINT `chk_room_search_shared` CHECK (`is_shared` IN (0,1)),
  CONSTRAINT `fk_room_search_room` FOREIGN KEY (`room_id`) REFERENCES `script_room` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_room_search_user` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='剧本杀搜证记录';

CREATE TABLE IF NOT EXISTS `script_room_task` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '主键（雪花ID）',
  `room_id` BIGINT UNSIGNED NOT NULL COMMENT '房间ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '玩家',
  `task_id` BIGINT UNSIGNED NOT NULL COMMENT '任务ID（快照ID）',
  `completed` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '是否自评完成',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_room_task` (`room_id`, `user_id`, `task_id`),
  CONSTRAINT `chk_room_task_completed` CHECK (`completed` IN (0,1)),
  CONSTRAINT `fk_room_task_room` FOREIGN KEY (`room_id`) REFERENCES `script_room` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_room_task_user` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='剧本杀任务完成状态';

CREATE TABLE IF NOT EXISTS `script_room_vote` (
  `id` BIGINT UNSIGNED NOT NULL COMMENT '主键（雪花ID）',
  `room_id` BIGINT UNSIGNED NOT NULL COMMENT '房间ID',
  `vote_id` BIGINT UNSIGNED NOT NULL COMMENT '投票题ID（快照ID）',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '投票玩家',
  `target_character_id` BIGINT UNSIGNED NULL COMMENT '投给的角色ID；NULL表示弃权',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_room_vote` (`room_id`, `vote_id`, `user_id`),
  KEY `idx_room_vote_stat` (`room_id`, `vote_id`, `target_character_id`),
  CONSTRAINT `fk_room_vote_room` FOREIGN KEY (`room_id`) REFERENCES `script_room` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_room_vote_user` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC COMMENT='剧本杀投票记录';

-- ---------- 权限初始化 ----------
INSERT INTO `permission` (`id`, `code`, `name`, `module`) VALUES
(40, 'script:list',      '剧本列表', 'script'),
(41, 'script:manage',    '剧本管理', 'script'),
(42, 'script:room:list', '游戏记录', 'script')
ON DUPLICATE KEY UPDATE
  `name` = VALUES(`name`),
  `module` = VALUES(`module`);

-- 超级管理员：全部剧本权限
INSERT IGNORE INTO `role_permission` (`role_id`, `permission_id`)
SELECT 1, `id` FROM `permission`
WHERE `code` IN ('script:list', 'script:manage', 'script:room:list');

-- 项目管理员：默认拥有剧本权限
INSERT IGNORE INTO `role_permission` (`role_id`, `permission_id`)
SELECT 7, `id` FROM `permission`
WHERE `code` IN ('script:list', 'script:manage', 'script:room:list');
