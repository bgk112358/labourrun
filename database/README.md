# 数据库部署与运维（MariaDB 10.11）

本目录提供后端 API 使用的 MariaDB 初始化 SQL、数据库专用 Compose 和运维说明。

## 0. 先理解部署关系

```text
微信小程序  ──HTTPS /api/v1──▶  后端 FastAPI  ──3306──▶  MariaDB
```

- 小程序 **不直接连接数据库**，也不持有数据库账号密码。
- 数据库只需要对后端所在机器开放，不需要对小程序用户或公网开放。
- 后端和数据库可以同机部署，也可以把数据库单独放到另一台机器。
- `python:3.12-slim` 是 [backend/Dockerfile](../backend/Dockerfile) 的基础镜像，数据库机器不需要它。

## 1. 目录结构

```text
database/
├── docker-compose.db.yml       # 仅启动 MariaDB 的 Compose
├── .env.example                # DB-only 环境变量模板
├── init/
│   ├── 00-create-database.sql  # 创建 labour_activities
│   ├── V01__schema.sql          # 29 张基础表、索引、约束
│   ├── V02__seed.sql            # 权限、角色、分类、参数、模板
│   ├── V03__user_blacklist.sql  # 用户黑名单表与权限
│   ├── V04__activity_frozen_status.sql  # 活动冻结状态
│   ├── V05__project_admin_role.sql      # 项目管理员角色
│   ├── V06__admin_must_change_password.sql  # 管理员首次登录改密
│   ├── V07__script_game.sql     # 剧本杀/单人推理表结构与权限
│   ├── V08__script_templates.sql  # 8 个原创示例模板（入库即发布）
│   ├── V09__script_clue_images.sql  # 线索图片字段（script_clue/script_solo_clue 增加 image_urls）
│   ├── V10__script_image_template.sql  # 第 9 个示例模板：7009 图片线索 4 人本《静海博物馆的失窃夜》
│   ├── V11__script_room_public.sql  # 公开房间：is_public 字段、索引与公开房间总开关
│   ├── V12__operation_log_user_operator.sql  # 操作日志允许 user 操作类型（房主移出成员）
│   └── V13__survey.sql  # 问卷模块：问卷、题目、回答记录、回答明细及权限
└── README.md
```

## 2. 给 Docker 授权

以下命令假设当前用户是 `ubuntu`，并且该用户有 sudo 权限。只需要做一次：

```bash
sudo usermod -aG docker "$USER"
newgrp docker
```

验证：

```bash
docker version
docker compose version
docker run --rm hello-world
```

说明：

- `newgrp docker` 只对当前终端生效；退出重新登录后永久生效。
- 如果 `newgrp` 不方便，执行完 `usermod` 后直接重新登录服务器。
- **docker 组等价于 root 权限**，只把可信用户加入该组。
- 如果没有 sudo 权限，让管理员执行 `usermod`，或者临时使用 `sudo docker ...`。
- 之后的命令都不需要再写 `sudo`。

如果报错：

```text
permission denied while trying to connect to the Docker daemon socket
```

说明当前 shell 还没拿到 docker 组权限，重新登录或执行 `newgrp docker`。

## 3. 准备镜像

数据库只需要 MariaDB 镜像：

```bash
docker image inspect mariadb:10.11 >/dev/null 2>&1 || docker pull mariadb:10.11
```

当前机器已有 `mariadb:10.11` 时不需要重新拉取。生产环境建议固定小版本，例如 `mariadb:10.11.20`，升级前先在预发验证。

如果新机器不能访问 Docker Hub，在旧机器导出镜像：

```bash
docker save mariadb:10.11 | gzip > mariadb-10.11.tar.gz
```

复制到新机器后导入：

```bash
gunzip -c mariadb-10.11.tar.gz | docker load
```

`python:3.12-slim` 不需要放到数据库机器。

## 4. 部署方式一：数据库和后端同一台机器

直接使用项目根目录的 Compose，不需要 `database/docker-compose.db.yml`：

```bash
cd /home/ubuntu/labour/activities
docker compose up -d db
docker compose ps db
docker compose logs -f db
```

生产/预发编排同理：

```bash
docker compose -f docker-compose.prod.yml up -d db
```

同机部署时：

- 后端容器通过内部网络访问 `db:3306`。
- 后端容器不要用 `127.0.0.1:3306`，容器里的 `127.0.0.1` 是它自己。
- 根目录 `.env` 提供 `MARIADB_*` 变量。
- `database/init/` 只读挂载到 `/docker-entrypoint-initdb.d`。
- 首次空数据卷会执行 `00-create-database.sql`、`V01__schema.sql`、`V02__seed.sql`、`V03__user_blacklist.sql`、`V04__activity_frozen_status.sql`、`V05__project_admin_role.sql`、`V06__admin_must_change_password.sql`、`V07__script_game.sql`、`V08__script_templates.sql`、`V09__script_clue_images.sql`、`V10__script_image_template.sql`、`V11__script_room_public.sql`、`V12__operation_log_user_operator.sql`、`V13__survey.sql`。
- **已有数据卷不会自动执行 V03/V04/V05/V06/V07/V08/V09/V10/V11/V12/V13**；已有数据库需要手动执行缺失的迁移。剧本杀模块需依次执行 `V07`、`V08`，线索图片功能执行 `V09`，图片线索示例模板执行 `V10`，公开房间功能执行 `V11`，移出成员操作日志支持执行 `V12__operation_log_user_operator.sql`、`V13__survey.sql`。
- 不要同时再启动 `database/docker-compose.db.yml`，否则会争用 `3306` 或数据卷。

## 5. 部署方式二：数据库独立机器

### 5.1 复制目录

把整个 `database/` 目录复制到 DB 机器，例如：

```bash
# 在项目机器执行
ssh ubuntu@192.168.100.50 'mkdir -p /home/ubuntu/labour-activities-db'
tar -C database --exclude='.env' -czf - . \
  | ssh ubuntu@192.168.100.50 'tar -C /home/ubuntu/labour-activities-db -xzf -'
```

上面的命令不会把本机的 `database/.env` 带到 DB 机；DB 机的密码应单独生成。

DB 机器上目录结构应包含：

```text
/home/ubuntu/labour-activities-db/
├── docker-compose.db.yml
├── .env.example
├── init/
└── README.md
```

### 5.2 配置环境变量

```bash
cd /home/ubuntu/labour-activities-db
cp .env.example .env
chmod 600 .env
```

编辑 `.env`：

```bash
MARIADB_ROOT_PASSWORD=换成长随机密码
MARIADB_DATABASE=labour_activities
MARIADB_USER=app
MARIADB_PASSWORD=换成应用专用强密码

# DB 机的私网 IP；不要写公网 IP
DB_BIND_IP=192.168.100.50
```

要点：

- `DB_BIND_IP` 默认是 `127.0.0.1`，只允许本机访问；独立 DB 机必须改成该机器实际拥有的私网 IP（用 `ip addr` 确认）。
- 不要把 `DB_BIND_IP` 设成 `0.0.0.0` 再暴露公网。
- root 密码只保留在 DB 机；应用机只保留 `MARIADB_USER` 的密码。
- 密码建议只用字母数字，避免连接串 URL 转义问题。
- 以下命令都在 `database/`（DB 机上是 `/home/ubuntu/labour-activities-db/`）目录执行，Compose 会自动读取同目录的 `.env`。不要从项目根目录用 `-f database/docker-compose.db.yml`，否则可能读到根目录的 `.env`。

### 5.3 启动

```bash
cd /home/ubuntu/labour-activities-db

docker compose -f docker-compose.db.yml config --quiet
docker compose -f docker-compose.db.yml up -d
docker compose -f docker-compose.db.yml ps
docker compose -f docker-compose.db.yml logs -f db
```

首次启动会：

1. 创建 `mariadb_data` 数据卷。
2. 根据 `MARIADB_*` 创建数据库和 `app` 用户。
3. 数据卷为空时执行 `init/` 下的 `00`、`V01`、`V02`。
4. 启动 MariaDB，监听容器内 `3306`。

`MARIADB_*` 和初始化 SQL **只在数据卷第一次为空时生效**。已有数据卷不会重新执行。

### 5.4 验证

```bash
docker compose -f docker-compose.db.yml exec -T db sh -c \
  'exec mariadb -uroot -p"$MARIADB_ROOT_PASSWORD" labour_activities -e "
   SHOW TABLES;
   SELECT COUNT(*) AS permissions FROM permission;
   SELECT COUNT(*) AS roles FROM role;
  "'
```

预期：

- 46 张表（V01 的 29 张 + V03 的 blacklist + V07 的 16 张剧本杀/单人推理/房间表）。
- `permission` 42 条。
- `role` 7 条。
- `script` 9 条已发布的原创示例模板（4 人本 3 个（含图片线索示例 7009）+ 6 人本 2 个 + 8 人本 2 个 + 单人推理 2 个），其中 7009 带 10 张线索图片。

管理员账号不由 SQL 创建，而是后端首次启动时根据 `ADMIN_INIT_*` 创建。数据库先启动、后端后启动即可。

### 5.5 后端连接

在应用机的 `.env` 中设置：

```bash
DB_HOST=192.168.100.50
DB_PORT=3306
MARIADB_DATABASE=labour_activities
MARIADB_USER=app
MARIADB_PASSWORD=应用专用密码
```

后端 `DATABASE_URL` 使用：

```text
mysql+aiomysql://app:密码@192.168.100.50:3306/labour_activities?charset=utf8mb4
```

如果应用机不再运行 `db` 服务，需要从应用 compose 中删除 `db` 服务以及 `api.depends_on.db`，并把 compose 里仍写死的 `@db:3306` 改成 `@${DB_HOST}:${DB_PORT}`。否则应用容器里的 `db` 主机名不存在，会连接失败。

从应用机测试连通性：

```bash
nc -vz 192.168.100.50 3306

docker run --rm mariadb:10.11 \
  mariadb -h 192.168.100.50 -uapp -p labour_activities -e 'SELECT 1'
```

第二条命令会提示输入 `MARIADB_PASSWORD`。

## 6. 已有数据迁移

如果旧库已经有数据，不要只复制镜像或直接复制 `/var/lib/mysql`。使用逻辑备份：

### 6.1 停止写入

在旧机器执行，保留旧 db 容器运行：

```bash
cd /home/ubuntu/labour/activities
docker compose -f docker-compose.prod.yml stop api web
```

如果旧环境使用 `docker-compose.yml`，把文件名换成 `docker-compose.yml`，同时服务名是 `app` 而不是 `api`：

```bash
docker compose stop app
```

不要执行 `down`，否则 db 也会被停掉。

### 6.2 导出

```bash
mkdir -p backups

docker compose -f docker-compose.prod.yml exec -T db sh -c \
  'exec mariadb-dump -uroot -p"$MARIADB_ROOT_PASSWORD" \
   --single-transaction --quick --routines --triggers --events \
   --hex-blob --default-character-set=utf8mb4 \
   --databases labour_activities' \
  > "backups/labour_activities_$(date +%F_%H%M).sql"
```

检查文件：

```bash
ls -lh backups/labour_activities_*.sql
grep -c 'CREATE TABLE' backups/labour_activities_*.sql
```

### 6.3 复制到 DB 机

```bash
scp backups/labour_activities_*.sql ubuntu@192.168.100.50:/tmp/
```

### 6.4 导入新库

恢复已有数据时，先编辑新机器的 `docker-compose.db.yml`，注释掉初始化挂载：

```yaml
# - ./init:/docker-entrypoint-initdb.d:ro
```

然后启动空库并导入：

```bash
cd /home/ubuntu/labour-activities-db
docker compose -f docker-compose.db.yml up -d
docker compose -f docker-compose.db.yml ps

docker compose -f docker-compose.db.yml exec -T db sh -c \
  'exec mariadb -uroot -p"$MARIADB_ROOT_PASSWORD"' \
  < /tmp/labour_activities_20261211_1200.sql
```

导入完成后可以恢复 `init/` 挂载；数据卷已经非空，初始化 SQL 不会再次执行。

### 6.5 核对

```bash
docker compose -f docker-compose.db.yml exec -T db sh -c \
  'exec mariadb -uroot -p"$MARIADB_ROOT_PASSWORD" labour_activities -e "
   SELECT COUNT(*) FROM activity;
   SELECT COUNT(*) FROM registration;
   SELECT COUNT(*) FROM admin_user;
  "'
```

与旧库对比数量。旧数据卷至少保留 24–48 小时，确认新库正常后再清理。

## 7. 备份与恢复

### 7.1 备份

```bash
cd /home/ubuntu/labour-activities-db
mkdir -p /backup

docker compose -f docker-compose.db.yml exec -T db sh -c \
  'exec mariadb-dump -uroot -p"$MARIADB_ROOT_PASSWORD" \
   --single-transaction --quick --routines --triggers --events \
   --hex-blob --default-character-set=utf8mb4 \
   --databases labour_activities' \
  | gzip > "/backup/labour_activities_$(date +%F_%H%M).sql.gz"
```

建议加入 crontab，每日执行，并把备份复制到另一台机器或对象存储。不要只留在 DB 机同一块磁盘。

### 7.2 恢复

先停止后端写入：

```bash
# 应用机
docker compose -f docker-compose.prod.yml stop api web
```

恢复：

```bash
# DB 机
gunzip -c /backup/labour_activities_20261211_0300.sql.gz \
  | docker compose -f docker-compose.db.yml exec -T db sh -c \
      'exec mariadb -uroot -p"$MARIADB_ROOT_PASSWORD"'
```

然后启动后端：

```bash
# 应用机
docker compose -f docker-compose.prod.yml start api web
```

恢复后做一次登录、活动列表、报名查询验证。

## 8. 网络与安全

### 8.1 只允许后端访问

- `DB_BIND_IP` 使用私网 IP，不要绑定公网 IP。
- 云安全组/网络 ACL 只放行应用机私网 IP 到 3306。
- 同机部署使用 Compose 内部网络即可；开发 compose 的 `127.0.0.1:3306` 只给本机客户端使用，生产不需要发布到公网。
- 小程序永远不直接访问数据库。

### 8.2 Docker 和 UFW

Docker 发布端口可能绕过 UFW 的普通规则。不要只依赖：

```bash
sudo ufw allow 3306
```

更稳的做法：

1. 端口只绑定私网 IP。
2. 云安全组限制来源。
3. 必要时在 `DOCKER-USER` 链做来源限制。

验证公网不可达：

```bash
nc -vz <DB机公网IP> 3306
# 应该失败
```

### 8.3 账号

- `MARIADB_ROOT_PASSWORD` 只在 DB 机保存。
- 应用使用 `MARIADB_USER`，不要使用 root。
- 如果安全要求更高，可把应用账号限制到应用机来源 IP，并只授予 `SELECT/INSERT/UPDATE/DELETE`；DDL 使用独立迁移账号。
- 修改 `.env` 密码后，已有数据卷不会自动修改数据库密码，需要进入数据库执行 `ALTER USER` 或重建账号。

### 8.4 跨不可信网络

优先使用 WireGuard / Tailscale，让 3306 只监听 VPN 地址。若必须直接跨公网，需要给 MariaDB 配置 TLS；注意这与 Web 的 `certs/labourrun.cn*` 证书不是同一套证书。

### 8.5 时间和磁盘

```bash
sudo timedatectl set-ntp true
timedatectl
df -h
```

数据库机器要保证时间同步、磁盘空间和 IOPS。不要把数据库数据目录放在 NFS 等网络文件系统上。

## 9. 手工初始化与 Flyway

如果不用容器的 `docker-entrypoint-initdb.d`，可以手动执行：

```bash
mariadb -h 127.0.0.1 -u root -p < database/init/00-create-database.sql
mariadb -h 127.0.0.1 -u root -p labour_activities < database/init/V01__schema.sql
mariadb -h 127.0.0.1 -u root -p labour_activities < database/init/V02__seed.sql
mariadb -h 127.0.0.1 -u root -p labour_activities < database/init/V03__user_blacklist.sql
mariadb -h 127.0.0.1 -u root -p labour_activities < database/init/V04__activity_frozen_status.sql
mariadb -h 127.0.0.1 -u root -p labour_activities < database/init/V05__project_admin_role.sql
mariadb -h 127.0.0.1 -u root -p labour_activities < database/init/V06__admin_must_change_password.sql
mariadb -h 127.0.0.1 -u root -p labour_activities < database/init/V07__script_game.sql
mariadb -h 127.0.0.1 -u root -p labour_activities < database/init/V08__script_templates.sql
mariadb -h 127.0.0.1 -u root -p labour_activities < database/init/V09__script_clue_images.sql
mariadb -h 127.0.0.1 -u root -p labour_activities < database/init/V10__script_image_template.sql
mariadb -h 127.0.0.1 -u root -p labour_activities < database/init/V11__script_room_public.sql
mariadb -h 127.0.0.1 -u root -p labour_activities < database/init/V12__operation_log_user_operator.sql
mariadb -h 127.0.0.1 -u root -p labour_activities < database/init/V13__survey.sql
```

Flyway 在项目根目录执行时，migration location 用：

```properties
flyway.url=jdbc:mariadb://127.0.0.1:3306/labour_activities
flyway.user=migrator
flyway.password=<strong-password>
flyway.locations=filesystem:./database/init
```

`00-create-database.sql` 不匹配 `V*` 命名，Flyway 会忽略；先手工创建数据库，再由 Flyway 执行 `V01/V02/V03/V04/V05/V06/V07/V08/V09/V10/V11/V12`。

本地临时验证：

```bash
docker run --rm --name mariadb-test \
  -e MARIADB_ROOT_PASSWORD=test-root-pass \
  -e MARIADB_DATABASE=labour_activities \
  -p 3307:3306 \
  -d mariadb:10.11

# 等待就绪后
mariadb -h 127.0.0.1 -P 3307 -u root -ptest-root-pass labour_activities < database/init/V01__schema.sql
mariadb -h 127.0.0.1 -P 3307 -u root -ptest-root-pass labour_activities < database/init/V02__seed.sql
mariadb -h 127.0.0.1 -P 3307 -u root -ptest-root-pass labour_activities < database/init/V03__user_blacklist.sql
mariadb -h 127.0.0.1 -P 3307 -u root -ptest-root-pass labour_activities < database/init/V04__activity_frozen_status.sql
mariadb -h 127.0.0.1 -P 3307 -u root -ptest-root-pass labour_activities < database/init/V05__project_admin_role.sql
mariadb -h 127.0.0.1 -P 3307 -u root -ptest-root-pass labour_activities < database/init/V06__admin_must_change_password.sql
mariadb -h 127.0.0.1 -P 3307 -u root -ptest-root-pass labour_activities < database/init/V07__script_game.sql
mariadb -h 127.0.0.1 -P 3307 -u root -ptest-root-pass labour_activities < database/init/V08__script_templates.sql
mariadb -h 127.0.0.1 -P 3307 -u root -ptest-root-pass labour_activities < database/init/V09__script_clue_images.sql
mariadb -h 127.0.0.1 -P 3307 -u root -ptest-root-pass labour_activities < database/init/V10__script_image_template.sql
mariadb -h 127.0.0.1 -P 3307 -u root -ptest-root-pass labour_activities < database/init/V11__script_room_public.sql
mariadb -h 127.0.0.1 -P 3307 -u root -ptest-root-pass labour_activities < database/init/V12__operation_log_user_operator.sql
mariadb -h 127.0.0.1 -P 3307 -u root -ptest-root-pass labour_activities < database/init/V13__survey.sql
```

验证：

```sql
SHOW TABLES;                       -- 46 张表
SELECT COUNT(*) FROM permission;   -- 42
SELECT COUNT(*) FROM role;         -- 7
SELECT COUNT(*) FROM category;     -- 6
SELECT COUNT(*) FROM script WHERE status = 'published'; -- 9 个示例模板
SHOW COLUMNS FROM script_clue LIKE 'image_urls';       -- 线索图片字段（V09）
SHOW COLUMNS FROM script_solo_clue LIKE 'image_urls';  -- 单人线索图片字段（V09）
SHOW COLUMNS FROM script_room LIKE 'is_public';         -- 公开房间字段（V11）
SELECT * FROM system_config WHERE config_key='script.public_room_enabled'; -- 公开房间总开关（V11）
SHOW CREATE TABLE registration;    -- active_reg_key 生成列
SHOW CREATE TABLE lottery_draw;    -- session_key 生成列
```

## 10. 常见问题

| 现象 | 处理 |
|---|---|
| `permission denied ... docker.sock` | 重新登录或 `newgrp docker`；确认 `id` 里有 docker 组 |
| `MARIADB_*` 改了没生效 | 环境变量只在空数据卷首次初始化时生效；已有卷需手动改库或重建卷 |
| `init/` 下 SQL 没执行 | 数据卷非空；首次初始化必须用空卷，并确认挂载路径是 `./init` |
| 应用连不上 | 检查 `DB_BIND_IP`、安全组/防火墙、`app` 用户 host、密码 URL 编码 |
| 3306 被占用 | 修改 Compose 端口映射，例如 `13306:3306`，应用侧同步 `DB_PORT=13306` |
| 时间差 8 小时 | 检查 `TZ=Asia/Shanghai`、`--default-time-zone=+08:00`、宿主机时间同步 |
| 公网能连 3306 | 立即改为私网绑定并收紧安全组；不要暴露数据库 |
| 想重置开发库 | 仅开发环境可 `docker compose down -v`，会删除全部数据 |

## 11. 最小检查清单

- [ ] `ubuntu` 已加入 docker 组，`docker run --rm hello-world` 成功
- [ ] `mariadb:10.11` 镜像存在
- [ ] `database/.env` 已创建并 `chmod 600`
- [ ] `DB_BIND_IP` 是私网 IP；只有本机客户端调试才用 `127.0.0.1`
- [ ] `database/init/` 已挂载或已有 dump 可恢复
- [ ] `docker compose -f docker-compose.db.yml ps` 显示 healthy
- [ ] 46 张表、42 条权限、7 个角色，`script` 中有 9 个已发布示例模板（含图片线索模板 7009）
- [ ] 后端 `DATABASE_URL` 指向正确地址
- [ ] 安全组只允许应用机访问 3306
- [ ] 每日备份和恢复演练已安排
