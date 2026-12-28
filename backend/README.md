# Labour Activities API

微信活动报名小程序后端，Python 3.12 + FastAPI + SQLAlchemy 2 + MariaDB。

## 当前实现

- FastAPI 应用骨架、OpenAPI 文档
- 统一响应 `{code, message, data, traceId}`
- 全局异常处理：业务异常、参数校验、HTTP 异常、未捕获异常
- `X-Request-Id` / `traceId` 中间件
- 异步 SQLAlchemy Engine / Session
- JWT 签发与解析、密码哈希工具
- Snowflake ID 生成器
- 健康检查：`/health`、`/api/v1/health`、`/api/v1/health/db`
- 管理端核心闭环：登录/RBAC、活动/场次、动态表单、报名审核、签到名单/统计/手动签到
- 管理端首次启动自动创建超级管理员（`ADMIN_INIT_*`）
- 小程序端核心闭环：微信登录/开发兜底、用户资料、首页、活动列表/详情、报名表单、提交报名、我的报名/详情/取消
- 小程序端暂未实现：支付/退款、抽签、签到、消息/订阅、分享、文件上传
- 管理后台网页：`admin-web/`（Vue 3 + Element Plus）

## 目录

```text
app/
├── api/
│   ├── deps.py                 # 数据库、JWT 依赖
│   ├── v1/
│   │   ├── router.py
│   │   └── endpoints/          # 小程序端接口
│   └── admin/
│       ├── router.py
│       └── endpoints/          # 管理端接口
├── core/
│   ├── config.py               # 环境变量
│   ├── context.py              # traceId ContextVar
│   ├── exceptions.py           # 业务异常与全局处理
│   ├── logging.py
│   ├── middleware.py           # traceId 中间件
│   └── security.py             # JWT / 密码哈希
├── db/
│   ├── base.py                 # DeclarativeBase
│   └── session.py              # async engine / session
├── models/
│   ├── admin.py                # 管理员/角色/权限
│   ├── activity.py             # 活动/场次/工作人员
│   ├── form.py                 # 表单/字段
│   ├── registration.py         # 报名/审核/签到
│   ├── payment.py              # 支付订单
│   └── user.py                 # 小程序用户
├── schemas/
│   └── common.py               # ApiResponse / Page
├── utils/
│   ├── response.py
│   └── snowflake.py
└── main.py
tests/
```

## 启动

容器方式见项目根目录 [docker-compose.yml](../docker-compose.yml) 和 [docs/05-开发环境.md](../docs/05-开发环境.md)。

```bash
cd /home/ubuntu/labour/activities
docker compose up -d --pull never
docker compose logs -f app
curl http://127.0.0.1:8000/health
```

本地方式：

```bash
cd backend
python3.12 -m venv .venv-local
source .venv-local/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

> 容器内已经创建了 `/workspace/.venv`，它是给容器 Python 3.12 用的；宿主机本地开发建议另用 `.venv-local`，避免解释器路径不一致。

> 容器内 API 固定监听 `3307`；开发环境宿主机映射为 `8000 → 3307`，所以上面的 `curl 127.0.0.1:8000` 仍然有效。

## C 端接口

核心闭环已实现，统一前缀 `/api/v1`：

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/auth/login` | 微信 `wx.login` code 换 openid；开发环境可用 `dev:demo` |
| POST | `/auth/phone` | 微信手机号授权；仅非个人主体可用，开发环境可用 `dev:phone:手机号` |
| GET/PUT | `/users/me` | 我的资料；支持手动填写手机号（不做短信验证） |
| GET | `/home` | Banner、公告、分类 |
| GET | `/activities` | 已发布活动列表 |
| GET | `/activities/{id}` | 活动详情、场次、我的报名 |
| GET | `/activities/{id}/form` | 当前报名表单 |
| POST | `/activities/{id}/registrations` | 提交报名 |
| POST | `/files/avatar` | 上传用户头像（1:1，512×512） |
| GET | `/registrations` | 我的报名列表 |
| GET | `/registrations/{id}` | 报名详情 |
| POST | `/registrations/{id}/cancel` | 取消报名 |

当前报名规则支持：

- 先到先得、审核制
- 活动/场次名额控制
- 候补队列及取消/审核拒绝后的候补转正
- 表单版本、必填、类型、选项、正则/长度、条件显隐校验
- 全局黑名单：手机号或真实姓名命中时返回 `42012 请联系工作人员报名`
- 免费活动；收费活动会返回“支付功能待接入”

暂不支持：抽签、支付/退款、签到、消息/订阅、分享、文件上传。

个人主体小程序无法使用微信“手机号快速验证组件”。当前实现支持：

- 报名表单中的 `phone` 字段作为联系手机号
- 通过 `PUT /users/me` 的 `phone` 字段手动填写手机号
- 不做短信验证；手机号仅做格式校验

### 微信登录配置

```bash
WECHAT_APPID=真实小程序AppID
WECHAT_SECRET=真实小程序AppSecret
```

- 生产环境必须配置真实凭据，调用微信 `jscode2session` 换 openid。
- openid 是 C 端用户唯一标识；头像、昵称只做展示资料。
- `APP_ENV=dev/test` 时支持开发兜底：
  - `POST /auth/login` 的 code 使用 `dev:demo`
  - `POST /auth/phone` 的 code 使用 `dev:phone:13800000000`
- 开发兜底只用于本地联调，生产环境不会生效。

### 演示数据

```bash
# 在项目根目录执行
docker compose exec -T app bash -lc \
  'cd /workspace && PYTHONPATH=/workspace .venv/bin/python scripts/seed_demo.py'
```

脚本幂等，会补充：

- `dev:demo` 演示用户（已绑定手机号、会员号）
- 3 个免费活动：先到先得、审核制、多场次
- 对应场次、已发布表单和字段

### 本地验证

```bash
# 开发登录
curl -X POST http://127.0.0.1:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"code":"dev:demo"}'

# 首页/活动
curl http://127.0.0.1:8000/api/v1/home
curl 'http://127.0.0.1:8000/api/v1/activities?page=1&pageSize=10'
```

## 独立镜像 `labour-api`

`labour-api` 只包含后端 API，不包含数据库、初始化 SQL、管理页面和 Nginx。数据库由 [database/](../database/) 独立提供，管理页面由 `labour-web` 或 host Nginx 提供。

### 镜像边界

| 项目 | 内容 |
|---|---|
| 镜像名 | `labour-api:${APP_VERSION}` |
| 构建上下文 | `backend/` |
| 运行时 | Python 3.12 + FastAPI + uvicorn |
| 容器内端口 | `3307` |
| 持久化 | 业务数据在 MariaDB；活动封面在 `/app/uploads` 数据卷 |
| 数据库 | 外部 MariaDB，通过 `DATABASE_URL` 连接 |
| 初始化 | 不建表；表结构由 `database/init/` 或已有备份提供 |
| 管理员 | 首次启动时由 API 根据 `ADMIN_INIT_*` 创建 |
| 健康检查 | 镜像内 `http://127.0.0.1:3307/health` |
| 数据库健康检查 | `GET /api/v1/health/db` |

### 构建镜像

以下命令假设当前用户已加入 docker 组，`docker run --rm hello-world` 能成功。

```bash
cd /home/ubuntu/labour/activities
docker build -t labour-api:0.1.0 -f backend/Dockerfile backend
```

也可以只用项目 Compose 构建 API：

```bash
docker compose -f docker-compose.prod.yml build api
```

检查：

```bash
docker image inspect labour-api:0.1.0 \
  --format '{{json .Config.ExposedPorts}}'
# {"3307/tcp":{}}
```

### 导出、导入和推送

目标机器不能访问镜像仓库时，用离线包：

```bash
# 构建机
docker save labour-api:0.1.0 | gzip > labour-api-0.1.0.tar.gz
scp labour-api-0.1.0.tar.gz ubuntu@目标机器:/tmp/

# 目标机器
gunzip -c /tmp/labour-api-0.1.0.tar.gz | docker load
docker image inspect labour-api:0.1.0 >/dev/null
```

有镜像仓库时：

```bash
docker tag labour-api:0.1.0 registry.example.com/labour/labour-api:0.1.0
docker push registry.example.com/labour/labour-api:0.1.0
```

### 新机器部署

#### 1. Docker 权限

```bash
sudo usermod -aG docker "$USER"
newgrp docker
docker run --rm hello-world
docker compose version
```

#### 2. 准备数据库

API 不负责建表。目标数据库必须已经是可用的 `labour_activities`：

- MariaDB 10.11。
- 已执行 [database/init/](../database/init/) 下的 `00`、`V01`、`V02`，或已导入旧库 dump。
- 应用账号 `app` 对 `labour_activities` 有读写权限。
- 数据库只允许 API 所在机器访问 3306。
- 数据库字符集 `utf8mb4`，排序规则 `utf8mb4_unicode_ci`，时区 `+08:00`。

数据库的独立部署、备份和迁移见 [database/README.md](../database/README.md)。

如果 API 和 DB 在同一台机器、但不是同一个 Docker Compose 网络：

- DB 不能只绑定 `127.0.0.1`，否则 API 容器访问不到。
- 把 DB 的 `DB_BIND_IP` 设为宿主机实际私网 IP，并用防火墙只允许本机/应用机访问；API 的 `DATABASE_URL` 使用这个私网 IP。
- 或者直接使用根目录 `docker-compose.prod.yml`，让 `db` 和 `api` 共享内部网络，走 `db:3306`。

#### 3. 配置 API

```bash
cd /home/ubuntu/labour/activities/backend
cp .env.api.example .env
chmod 600 .env
```

至少修改：

```bash
APP_VERSION=0.1.0
API_BIND_IP=127.0.0.1
DATABASE_URL=mysql+aiomysql://app:数据库密码@数据库私网IP:3306/labour_activities?charset=utf8mb4
JWT_SECRET=换成足够长的随机字符串
ADMIN_INIT_USERNAME=admin
ADMIN_INIT_PASSWORD=首次管理员密码
CORS_ORIGINS=["https://admin.example.com"]
```

说明：

- `API_BIND_IP=127.0.0.1` 时只允许本机 host Nginx 访问 API。
- 独立 web 机器需要访问时，改成 API 机器的私网 IP，并限制安全组/防火墙。
- `JWT_SECRET` 重部署后必须保持不变，否则旧 token 全部失效。
- `ADMIN_INIT_PASSWORD` 只在数据库中没有管理员时使用；已有管理员时不会覆盖。
- 首次登录后立即修改管理员密码，并从 `.env` 中移除 `ADMIN_INIT_PASSWORD`。
- 不要把 `MARIADB_ROOT_PASSWORD` 放进本文件。

#### 4. 启动

```bash
cd /home/ubuntu/labour/activities/backend

docker compose -f docker-compose.api.yml up -d
docker compose -f docker-compose.api.yml ps
docker compose -f docker-compose.api.yml logs -f api
```

容器内监听 `3307`，默认映射为宿主机 `127.0.0.1:3307`。API 不发布到公网。

如果启动时数据库尚未就绪，API 仍可能启动，但管理员初始化会失败；数据库就绪后重启一次 API：

```bash
docker compose -f docker-compose.api.yml restart api
```

#### 5. 验证

```bash
curl http://127.0.0.1:3307/health
# {"code":0,...,"data":{"status":"ok",...}}

curl http://127.0.0.1:3307/api/v1/health/db
# {"code":0,...,"data":{"status":"ok","database":"ok"}}

curl -X POST http://127.0.0.1:3307/admin/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"首次管理员密码"}'
```

`docker compose ps` 中 `api` 应为 `healthy`。如果 `/health` 正常但 `/api/v1/health/db` 失败，优先检查 `DATABASE_URL`、数据库端口、防火墙和 `app` 账号权限。

#### 6. 接入 host Nginx 或 web 容器

**host Nginx 直接反代 API**：

```nginx
location /admin/v1/ {
    proxy_pass http://127.0.0.1:3307;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}

location /api/v1/ {
    proxy_pass http://127.0.0.1:3307;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

**`labour-web` 容器在同一 Docker 网络**：

- `backend/docker-compose.api.yml` 的网络名是 `labour-api-net`。
- web 容器加入该网络后，继续使用 `api:3307` 即可。
- 如果 web 在另一台机器，需把 `admin-web/nginx.conf` 的 upstream 改成 API 私网 IP/域名，并放行防火墙；不能直接解析 `api`。

#### 7. 升级与回滚

```bash
# 构建机
cd /home/ubuntu/labour/activities
docker build -t labour-api:0.1.1 -f backend/Dockerfile backend
docker save labour-api:0.1.1 | gzip > labour-api-0.1.1.tar.gz

# 目标机器：导入镜像后，把 backend/.env 的 APP_VERSION 改为 0.1.1
cd /home/ubuntu/labour/activities/backend
docker compose -f docker-compose.api.yml up -d
```

回滚时把 `APP_VERSION` 改回上一版并重新 `up -d`。API 镜像无状态，回滚不涉及数据卷；数据库结构变更前必须先备份，并确认新旧 API 版本兼容。

如果启动多个 API 实例，每个实例的 `SNOWFLAKE_WORKER_ID` 必须不同；当前镜像使用 `--workers 1`，不要在相同 worker ID 下直接多实例扩展。

## 环境变量

| 变量 | 说明 |
|---|---|
| `DATABASE_URL` | SQLAlchemy 异步连接串，默认 `mysql+aiomysql://app:app@127.0.0.1:3306/labour_activities?charset=utf8mb4` |
| `JWT_SECRET` | JWT 密钥，生产必须改 |
| `APP_ENV` | `dev/test/prod` |
| `SNOWFLAKE_WORKER_ID` | 雪花 ID 机器号，0–1023；多实例/多 worker 必须不同 |
| `WECHAT_APPID` | 微信小程序 AppID；生产必填 |
| `WECHAT_SECRET` | 微信小程序 AppSecret；生产必填，不能下发到小程序 |
| `CORS_ORIGINS` | JSON 数组，如 `["https://admin.example.com"]` |
| `LOG_LEVEL` | 日志级别，默认 `INFO` |
| `ADMIN_INIT_USERNAME` | 首次启动创建的管理员账号 |
| `ADMIN_INIT_PASSWORD` | 首次启动创建的管理员密码；创建后请修改 |

`APP_VERSION`、`API_BIND_IP` 只由独立部署的 [docker-compose.api.yml](docker-compose.api.yml) 读取，应用本身不使用。

开发/生产全量 Compose 使用项目根目录 `.env`；独立 API 部署使用 [backend/.env.api.example](.env.api.example) 复制出的 `backend/.env`。

## 测试

```bash
cd backend
source .venv-local/bin/activate
pytest -q
ruff check .
```

## 管理后台网页

```bash
cd ../admin-web
npm install --registry=https://registry.npmmirror.com
npm run dev
```

说明见 [admin-web/README.md](../admin-web/README.md) 和 [docs/07-管理后台前端.md](../docs/07-管理后台前端.md)。

## 下一步

1. 配置真实微信 AppID/AppSecret，替换开发登录兜底
2. 小程序端支付、抽签、签到、消息/订阅
3. 支付、退款、抽签、订阅消息
4. 管理端报名导出、订单/退款、用户/内容/消息/统计/系统管理
5. 管理端修改密码、图片上传
6. 接入 Alembic 迁移

## 注意

- `app/models` 目前映射了用户、管理员/角色/权限、活动/场次、表单、报名/审核/签到、支付订单等核心表，未覆盖全部 30 张表。**在模型补齐之前，不要直接运行 `alembic revision --autogenerate`**，否则可能生成删除其他表的迁移。
- 数据库结构当前由 `database/init/V01__schema.sql`、`V02__seed.sql` 初始化；生产变更再引入 Alembic。
