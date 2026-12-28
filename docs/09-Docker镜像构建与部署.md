# 09 Docker 镜像构建与部署（3 容器方案）

| 项目 | 内容 |
|---|---|
| 文档编号 | 09 |
| 版本 | v0.1 |
| 日期 | 2026-12-11 |
| 状态 | 已实施（host Nginx 边缘，待构建验证） |
| 方案 | 3 容器：MariaDB + FastAPI + Nginx |
| 域名 | `labourrun.cn` / `www.labourrun.cn`；管理页 `/`，管理 API `/admin/v1`，小程序 API `/api/v1` |
| 数据库 | 容器 MariaDB 10.11 + 数据卷 |
| HTTPS | host Nginx 终止 TLS，反代到 web 容器 3308 |
| 镜像分发 | 本机 build + compose |

> 本文原文按“web 容器直接绑 80/443”设计；2026-12-11 实施时根据宿主机现状调整为 **保留 host Nginx 做 443 边缘**。实际文件以仓库中的 Dockerfile / nginx.conf / docker-compose.prod.yml / deploy 为准。

## 0. 最终实施调整（2026-12-11）

| 项 | 最终结果 |
|---|---|
| 域名 | `labourrun.cn` / `www.labourrun.cn` |
| 证书 | `certs/labourrun.cn_bundle.pem`、`certs/labourrun.cn.key` |
| 443 入口 | 保留 host Nginx（原 code-server 入口不动），新增 `labourrun.cn` server 块 |
| TLS 终止 | host Nginx |
| web 容器 | 只监听 HTTP 3308，默认映射 `${WEB_BIND_IP:-0.0.0.0}:3308:3308`（局域网可直连；仅本机反代时设 `WEB_BIND_IP=127.0.0.1`） |
| host Nginx 反代 | `https://labourrun.cn/` → `http://127.0.0.1:3308` |
| web 内部路由 | 静态文件、`/admin/v1`、`/api/v1` 由 web 容器 Nginx 处理 |
| 数据库 | 容器 MariaDB，独立 `labour-activities_mariadb_data` 卷 |

新增/修改文件：

- `backend/Dockerfile`、`backend/.dockerignore`
- `database/docker-compose.db.yml`、`database/.env.example`（独立数据库机器部署）
- `admin-web/Dockerfile`、`admin-web/nginx.conf`（HTTP-only）、`admin-web/.dockerignore`
- `docker-compose.prod.yml`
- `certs/README.md`
- `.env.example` / `.env` 增加 `APP_VERSION`

> 2026-12-11 目录整理：`activities/` → `backend/`，`sql/` → `database/init/`；compose 构建上下文、数据库初始化挂载路径、文档和 README 已同步。

原第 6 节“web 容器直接绑 80/443 + 证书”作为备选方案保留，当前未采用。

> **DNS 注意**：从本机解析 `labourrun.cn` / `www.labourrun.cn` 为 `111.230.16.196`，本机公网出口为 `183.23.74.52`。如果该 DNS 不指向本机入口或前置负载均衡，外部无法访问本方案。上公网前必须确认 DNS/端口转发。

### 0.1 实施状态（2026-12-11）

| 项 | 状态 |
|---|---|
| Dockerfile / .dockerignore / compose prod | 已创建 |
| admin-web HTTP Nginx 配置 | 已创建并通过 `nginx -t`（高端口） |
| host Nginx 配置 | 已创建，待 `sudo` 安装/重载 |
| `docker compose config` | 通过 |
| 镜像构建 | 未执行（当前 shell 无 docker socket 权限） |
| 容器启动 | 未执行 |
| 证书 | `labourrun.cn` 有效至 2027-03-09 |
| DNS | 待确认：`labourrun.cn` 当前解析到 `111.230.16.196` |

---

## 1. 总体架构

```text
浏览器 / 小程序
      │ HTTPS 443
      ▼
┌─────────────────────────────────────────────┐
│ host Nginx（保留 code-server 入口）           │
│  labourrun.cn     → 127.0.0.1:3308           │
│  192.168.100.87   → 127.0.0.1:8080（原有）    │
└──────────────────┬──────────────────────────┘
                   │ HTTP 3308
                   ▼
┌─────────────────────────────────────────────┐
│ web 容器 (Nginx HTTP 3308)                   │
│  /                → admin-web/dist          │
│  /admin/v1/*      → api:3307               │
│  /api/v1/*        → api:3307（小程序同域）   │
│  /health          → api:3307/health         │
└──────────────────┬──────────────────────────┘
                   │ 内部网络 labour-net
                   ▼
┌─────────────────────────────────────────────┐
│ api (FastAPI + uvicorn)                     │
│  /admin/v1/**  管理端                       │
│  /api/v1/**    小程序端（待实现）            │
└──────────────────┬──────────────────────────┘
                   │ db:3306
                   ▼
┌─────────────────────────────────────────────┐
│ db (MariaDB 10.11) + mariadb_data volume    │
└─────────────────────────────────────────────┘
```

三个容器：

| 容器 | 镜像 | 职责 | 暴露 |
|---|---|---|---|
| `db` | `mariadb:10.11` | 数据库、首次初始化、数据持久化 | 仅内部 `3306` |
| `api` | 自建 `labour-api` | 业务 API、微信回调、管理员初始化、封面存储 | 仅内部 `3307` |
| `web` | 自建 `labour-web` | 静态管理页、反向代理 API | host Nginx 反代到 `127.0.0.1:3308` |

小程序不是容器，它通过 HTTPS 调 host Nginx 的 `/api/v1`（host Nginx 再转到 web 容器）。

---

## 2. 前后依赖关系

### 2.1 构建依赖

```text
api 镜像
  ├── python:3.12-slim
  ├── backend/requirements.txt
  └── backend/app/

web 镜像
  ├── node:22-alpine
  ├── admin-web/package.json / package-lock.json
  ├── admin-web/src/
  └── nginx:1.27-alpine

db 镜像
  └── mariadb:10.11（官方镜像）
```

关键结论：

- `api` 构建不依赖数据库，也不依赖 `web`。
- `web` 构建不依赖 `api`。admin-web 的接口路径是相对路径 `/admin/v1`，运行时由 Nginx 反代。
- `api` 和 `web` 可以并行构建。
- `db` 不需要构建，只拉取官方镜像。
- 数据库初始化 SQL 在容器首次创建数据卷时执行，不参与镜像构建。

### 2.2 运行时依赖

```text
db 健康
  └──▶ api 启动（连接 db、创建管理员）
          └──▶ web 启动（Nginx 反代 api）
                  └──▶ 浏览器访问
```

| 组件 | 依赖 | 说明 |
|---|---|---|
| `db` | 无 | 首次执行 `database/init/00` 及 `V01`～`V12` |
| `api` | `db` 健康 | `depends_on: condition: service_healthy` |
| `web` | `api` 健康 | Nginx 启动后反代 `/admin/v1`、`/api/v1` |
| 浏览器 | `web` | 只访问 80/443 |
| 小程序 | `web`/API 域名 | 走 HTTPS `/api/v1` |

### 2.3 启动顺序

1. `db` 启动，初始化数据卷，健康检查通过。
2. `api` 启动，连接数据库；`bootstrap_admin` 按 `ADMIN_INIT_*` 创建管理员。
3. `web` 启动，Nginx 解析 `api` 主机名并开始反代。
4. 浏览器/小程序访问。

### 2.4 故障影响

| 故障 | 影响 |
|---|---|
| `db` 未就绪 | `api` 不启动；web 页面可打开但接口 502 |
| `api` 未就绪 | `/admin/v1` 返回 502；静态页面仍可打开 |
| `web` 未启动 | 外部完全不可访问 |
| 证书缺失/错误 | Nginx 启动失败，外部 443 不可用 |

### 2.5 多 worker 初始化注意（未来扩展）

当前 API 镜像使用 `--workers 1`，不会触发。未来扩到多 worker 时，每个 worker 都会执行 FastAPI `lifespan`，`bootstrap_admin` 可能同时创建同一个管理员，产生唯一键冲突。

实施时必须处理其中一种：

1. `bootstrap_admin` 捕获 `IntegrityError` 后回滚并忽略（推荐，保持幂等）。
2. 首次启动临时使用 `--workers 1`，创建管理员后再扩到多 worker（需先解决雪花 worker ID）。
3. 拆一个一次性 init 容器/命令执行管理员初始化，API 启动不再创建。

本文默认按第 1 种实现；如果当前 `bootstrap_admin` 还没做冲突处理，实施时补上。

---

## 3. 已创建/待实施文件

```text
backend/
├── Dockerfile                 # 后端镜像（已创建）
└── .dockerignore              # 已创建

database/
├── docker-compose.db.yml      # DB-only 部署（独立数据库机器）
├── init/                      # 容器首次初始化 SQL
└── README.md

admin-web/
├── Dockerfile                 # 前端构建 + Nginx（已创建）
├── nginx.conf                 # HTTP-only，反代 API（已创建）
├── docker-compose.web.yml     # 管理页面独立部署
├── .env.web.example           # 独立部署环境变量模板
└── .dockerignore              # 已创建

docker-compose.prod.yml        # 3 容器编排（已创建）

deploy/
├── host-nginx-labourrun.conf  # host Nginx TLS/反代（已创建，待安装）
├── install-host-nginx.sh      # 一键安装/重载（需 sudo）
└── README.md                  # 安装说明

certs/
├── labourrun.cn_bundle.pem    # 已有证书链
├── labourrun.cn.key           # 已有私钥
└── README.md

.env.example / .env            # 已增加 APP_VERSION
```

开发环境继续使用现有 `docker-compose.yml`（bind mount + `--reload` + Vite），生产/预发使用 `docker-compose.prod.yml`。

---

## 4. 后端镜像 `backend/Dockerfile`

```dockerfile
# ---------- build ----------
FROM python:3.12-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .
RUN pip install -r requirements.txt

# ---------- runtime ----------
FROM python:3.12-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/opt/venv/bin:$PATH" \
    TZ=Asia/Shanghai

RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
RUN useradd --create-home --uid 10001 appuser

COPY --from=builder /opt/venv /opt/venv
COPY app ./app

USER appuser
EXPOSE 3307

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:3307/health', timeout=3)" || exit 1

CMD ["uvicorn", "app.main:app", \
     "--host", "0.0.0.0", \
     "--port", "3307", \
     "--workers", "1", \
     "--proxy-headers", \
     "--forwarded-allow-ips=*"]
```

要点：

- 依赖在 build 阶段安装，容器启动不再 `pip install`。
- 不使用 `--reload`，不挂载源码。
- 非 root 用户 `appuser`。
- `tzdata` 保证 `datetime.now()` 使用 `Asia/Shanghai`。
- `--forwarded-allow-ips=*` 仅因 API 只在内部网络、由 Nginx 反代；不要对公网暴露 API 端口。
- 当前使用 1 个 worker，避免多进程共享同一个 `SNOWFLAKE_WORKER_ID` 导致 ID 冲突。
- 后续如扩到多 worker/多容器，必须为每个进程分配不同的 `SNOWFLAKE_WORKER_ID`（当前实现未自动分配），并相应调整数据库连接池。

### 4.1 `backend/.dockerignore`

```text
.venv/
__pycache__/
*.py[cod]
.pytest_cache/
.ruff_cache/
tests/
requirements-dev.txt
.env
.git/
.gitignore
README.md
scripts/
```

---

## 5. 前端镜像 `admin-web/Dockerfile`

```dockerfile
# ---------- build ----------
FROM node:22-alpine AS build

ARG NPM_REGISTRY=https://registry.npmmirror.com
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --registry=$NPM_REGISTRY

COPY . .
RUN npm run build

# ---------- runtime ----------
FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 3308

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD wget -qO- http://127.0.0.1:3308/healthz || exit 1
```

### 5.1 `admin-web/.dockerignore`

```text
node_modules/
dist/
.git/
.env
.env.*
*.log
```

---

## 6. Nginx 配置 `admin-web/nginx.conf`（当前为 HTTP-only）

> 当前实施采用 host Nginx 终止 TLS，`admin-web/nginx.conf` 只监听 3308。下面的 TLS 版本是“web 容器直接绑 80/443”的备选方案，未采用；备选块中的 80/443 不适用于当前 3308 监听。

同域方案：

- `/` → admin-web 静态文件
- `/admin/v1/` → `api:3307`
- `/api/v1/` → `api:3307`（小程序同域）
- `/health` → `api:3307/health`
- `/healthz` → Nginx 自身健康检查

```nginx
resolver 127.0.0.11 valid=10s ipv6=off;

# HTTP：健康检查 + 跳转 HTTPS
server {
    listen 80;
    server_name _;

    location = /healthz {
        access_log off;
        return 200 'ok';
    }

    location / {
        return 301 https://$host$request_uri;
    }
}

# HTTPS
server {
    listen 443 ssl;
    http2 on;
    server_name _;

    ssl_certificate     /etc/nginx/certs/fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 10m;

    root /usr/share/nginx/html;
    index index.html;
    client_max_body_size 20m;

    gzip on;
    gzip_types text/plain text/css application/json application/javascript application/xml image/svg+xml;

    location = /healthz {
        access_log off;
        return 200 'ok';
    }

    # 管理端 API
    location /admin/v1/ {
        resolver 127.0.0.11 valid=10s ipv6=off;
        set $api http://api:3307;
        proxy_pass $api$request_uri;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Connection "";
        proxy_read_timeout 60s;
    }

    # 小程序 API（同域）
    location /api/v1/ {
        resolver 127.0.0.11 valid=10s ipv6=off;
        set $api http://api:3307;
        proxy_pass $api$request_uri;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Connection "";
        proxy_read_timeout 60s;
    }

    # 健康检查透传
    location = /health {
        resolver 127.0.0.11 valid=10s ipv6=off;
        set $api http://api:3307;
        proxy_pass $api$request_uri;
        proxy_set_header Host $host;
    }

    # 带 hash 的静态资源
    location /assets/ {
        expires 30d;
        add_header Cache-Control "public, max-age=2592000, immutable";
        try_files $uri =404;
    }

    # SPA 路由回退
    location / {
        try_files $uri $uri/ /index.html;
    }

    location = /index.html {
        add_header Cache-Control "no-store";
    }
}
```

说明：

- `resolver 127.0.0.11` 是 Docker 内置 DNS。`set $api` + `proxy_pass $api;` 让 Nginx 在请求时解析 `api`，API 容器重建换 IP 后不需要重启 web。
- `proxy_pass $api$request_uri;` 显式保留原始路径和查询参数。
- 同域下不需要 CORS。
- 证书文件不打包进镜像，运行时挂载到 `/etc/nginx/certs`。
- 如果暂时没有证书，可另写一份 `nginx.local.conf`（仅 `listen 3308`，不跳转 HTTPS）用于本地验证；不要长期把 HTTP 暴露公网。
- 如果使用独立 API 域名，把 `/admin/v1`、`/api/v1` 的 proxy 去掉，改为对应域名；小程序 request 合法域名也要改。

---

## 7. 生产编排 `docker-compose.prod.yml`（当前已按 host Nginx 调整）

> 实际文件 `docker-compose.prod.yml` 中 web 默认映射为 `${WEB_BIND_IP:-0.0.0.0}:3308:3308`（可在 `.env` 设置 `WEB_BIND_IP=127.0.0.1` 限制为本机）、不挂载证书；下面代码块是直连 80/443 的备选形态。

```yaml
name: labour-activities

services:
  db:
    image: mariadb:10.11
    restart: unless-stopped
    environment:
      MARIADB_ROOT_PASSWORD: ${MARIADB_ROOT_PASSWORD}
      MARIADB_DATABASE: ${MARIADB_DATABASE}
      MARIADB_USER: ${MARIADB_USER}
      MARIADB_PASSWORD: ${MARIADB_PASSWORD}
      TZ: Asia/Shanghai
    command:
      - --character-set-server=utf8mb4
      - --collation-server=utf8mb4_unicode_ci
      - --default-time-zone=+08:00
    volumes:
      - mariadb_data:/var/lib/mysql
      - ./database/init:/docker-entrypoint-initdb.d:ro
    healthcheck:
      test: ["CMD", "healthcheck.sh", "--connect", "--innodb_initialized"]
      interval: 5s
      timeout: 5s
      retries: 30
    networks:
      - labour-net
    stop_grace_period: 60s

  api:
    image: labour-api:${APP_VERSION:-0.1.0}
    build:
      context: ./backend
      dockerfile: Dockerfile
    restart: unless-stopped
    env_file:
      - .env
    environment:
      APP_ENV: prod
      TZ: Asia/Shanghai
      DATABASE_URL: mysql+aiomysql://${MARIADB_USER}:${MARIADB_PASSWORD}@db:3306/${MARIADB_DATABASE}?charset=utf8mb4
    depends_on:
      db:
        condition: service_healthy
    volumes:
      - uploads_data:/app/uploads
    expose:
      - "3307"
    networks:
      - labour-net
    stop_grace_period: 30s

  web:
    image: labour-web:${APP_VERSION:-0.1.0}
    build:
      context: ./admin-web
      dockerfile: Dockerfile
      args:
        NPM_REGISTRY: https://registry.npmmirror.com
        VITE_TENCENT_MAP_KEY: ${VITE_TENCENT_MAP_KEY:-}
    restart: unless-stopped
    ports:
      # 备选方案需配套使用监听 80/443 的 Nginx 配置；当前镜像实际监听 3308
      - "80:80"
      - "443:443"
    volumes:
      - ./certs:/etc/nginx/certs:ro
    depends_on:
      api:
        condition: service_healthy
    networks:
      - labour-net

volumes:
  mariadb_data:
  uploads_data:

networks:
  labour-net:
    driver: bridge
```

说明：

- `api` 不映射端口，只 `expose`，外部只能通过 web 访问。
- `db` 不映射端口，只在 `labour-net` 内。
- `web` 暴露 80/443，挂载证书。
- `api` 的 `env_file` 读取 `.env`，包含 JWT、管理员初始化、数据库账号等。
- `web` 不需要业务环境变量。
- `depends_on` 保证启动顺序；web 的 Nginx 仍使用 Docker DNS 动态解析 api。
- 当前开发用 `docker-compose.yml` 保留不动。

### 7.1 `.env` 新增

```env
APP_VERSION=0.1.0
```

其余继续使用：

```env
MARIADB_ROOT_PASSWORD=...
MARIADB_DATABASE=labour_activities
MARIADB_USER=app
MARIADB_PASSWORD=...
JWT_SECRET=...
ADMIN_INIT_USERNAME=admin
ADMIN_INIT_PASSWORD=...
SNOWFLAKE_WORKER_ID=1
# 腾讯位置服务 JS API Key，用于后台地图选点；构建 web 镜像时传入
VITE_TENCENT_MAP_KEY=...
```

`.env` 权限 600，不提交仓库。

---

## 8. 构建步骤

### 8.1 准备基础镜像

需要：

- `python:3.12-slim`
- `node:22-alpine`
- `nginx:1.27-alpine`
- `mariadb:10.11`

如果 Docker Hub 仍然 IPv6 超时，按方案 A 先拉取再打 tag：

```bash
docker pull docker.m.daocloud.io/library/python:3.12-slim
docker tag  docker.m.daocloud.io/library/python:3.12-slim python:3.12-slim

docker pull docker.m.daocloud.io/library/node:22-alpine
docker tag  docker.m.daocloud.io/library/node:22-alpine node:22-alpine

docker pull docker.m.daocloud.io/library/nginx:1.27-alpine
docker tag  docker.m.daocloud.io/library/nginx:1.27-alpine nginx:1.27-alpine

docker pull docker.m.daocloud.io/library/mariadb:10.11
docker tag  docker.m.daocloud.io/library/mariadb:10.11 mariadb:10.11
```

### 8.2 构建应用镜像

```bash
cd /home/ubuntu/labour/activities
docker compose -f docker-compose.prod.yml build
```

构建产物：

- `labour-api:0.1.0`
- `labour-web:0.1.0`

生产构建不要使用 `--no-cache` 以外的特殊参数；代码变更后重新 build。

`labour-web` 构建会读取根目录 `.env` 的 `VITE_TENCENT_MAP_KEY` 并通过 build arg 打入静态资源。该 Key 是前端公开 Key，必须配置腾讯位置服务域名白名单；修改 Key 后必须重新构建 web 镜像，不能只重启容器。

### 8.3 首次部署

```bash
cp .env.example .env
chmod 600 .env
# 修改数据库密码、JWT_SECRET、ADMIN_INIT_PASSWORD
# 准备 certs/fullchain.pem、certs/privkey.pem

docker compose -f docker-compose.prod.yml up -d --pull never

docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml logs -f api
```

首次启动前，先按 `deploy/README.md` 安装 host Nginx 配置；或先只启动容器，通过 `http://127.0.0.1:3308/` 验证。

首次启动：

1. 创建 `labour-activities_mariadb_data` 数据卷。
2. 执行 `database/init/00-create-database.sql` 及 `V01__schema.sql`～`V13__survey.sql`（首次空数据卷时自动执行，含 9 个剧本杀模板、图片线索示例 7009、公开房间、操作日志扩展和问卷模块）。
3. `api` 启动并创建管理员。
4. `web` 启动，浏览器访问 `https://你的域名/`。

### 8.4 验证

```bash
curl -k https://你的域名/healthz
# ok

curl -k https://你的域名/health
# {"code":0,"message":"ok",...}

docker compose -f docker-compose.prod.yml exec db bash -lc \
  'mariadb -uapp -p"$MARIADB_PASSWORD" labour_activities -e "SHOW TABLES;"'
```

浏览器登录：

- 地址：`https://你的域名/`
- 账号：`.env` 的 `ADMIN_INIT_USERNAME`
- 密码：`.env` 的 `ADMIN_INIT_PASSWORD`

首次登录后修改密码。

---

## 9. 更新与回滚

### 9.1 更新应用

```bash
cd /home/ubuntu/labour/activities
# 修改 APP_VERSION=0.1.1
docker compose -f docker-compose.prod.yml build
docker compose -f docker-compose.prod.yml up -d --pull never
```

- 只改代码：重新 build api/web，`up -d` 重建容器。
- 只改 admin-web：可以只 build web，但 `up -d` 会按依赖重建。
- 只改 API：build api，`up -d`。
- 数据库结构变更：当前项目还没接 Alembic；`database/init/V01/V02/V03/V04/V05/V06` 只在首次初始化执行，生产变更需要先补迁移流程，不要靠 `down -v`。
- 封面文件保存在 `uploads_data` 卷；备份时要同时备份数据库和该卷。

### 9.2 回滚

```bash
# 切回上一版
APP_VERSION=0.1.0 docker compose -f docker-compose.prod.yml up -d --pull never
```

- 保留上一版镜像 tag。
- 如果数据库结构已变更，回滚应用前先确认兼容性；必要时恢复数据库备份。

---

## 10. 备份与恢复

逻辑备份：

```bash
cd /home/ubuntu/labour/activities
mkdir -p backups

docker compose -f docker-compose.prod.yml exec -T db bash -lc \
  'mariadb-dump -uroot -p"$MARIADB_ROOT_PASSWORD" \
   --single-transaction --routines --triggers --events labour_activities' \
  > "backups/labour-$(date +%F-%H%M).sql"
```

恢复：

```bash
docker compose -f docker-compose.prod.yml stop api
docker compose -f docker-compose.prod.yml exec -T db bash -lc \
  'mariadb -uroot -p"$MARIADB_ROOT_PASSWORD" labour_activities' \
  < backups/labour-20261211-1200.sql
docker compose -f docker-compose.prod.yml start api
```

同时备份：

- `.env`
- `certs/`
- `database/init/`（初始化脚本，生产迁移前）

---

## 11. 安全与运维

- `.env`、`certs` 权限 600，不提交仓库。
- 数据库不暴露公网端口；API 只在内部网络。
- API 非 root 运行。
- Nginx 只暴露 80/443；HTTP 自动跳 HTTPS。
- `--forwarded-allow-ips=*` 只适用于 API 仅内网的场景；不要把 API 端口映射到公网。
- 管理员初始密码只用于首次登录，登录后修改。
- 建议 Nginx 增加限流（`limit_req`）和访问日志轮转。
- 定期备份数据库；升级前必须备份。
- 监控：`docker compose ps`、`logs`、`/health`、磁盘空间、证书到期时间。

---

## 12. 常见问题

| 问题 | 处理 |
|---|---|
| 构建时 Docker Hub 超时 | 按第 8.1 节先拉取基础镜像并打 tag |
| Nginx 启动失败 | 检查 `certs/fullchain.pem`、`privkey.pem` 是否存在且匹配域名 |
| 浏览器 502 | `api` 未健康；`docker compose logs api`；检查数据库连接 |
| 页面能开但接口 404 | 检查 Nginx `/admin/v1/` 反代路径和 `proxy_pass $api;` |
| 数据库没有表 | 数据卷已存在，初始化脚本不会重跑；新环境用新卷 |
| 管理员登录失败 | 确认 `.env` 的 `ADMIN_INIT_*`；管理员已存在时改 `.env` 不会自动改密码，需走改密接口 |
| 时间差 8 小时 | 检查 `TZ=Asia/Shanghai`、镜像内 `tzdata`、MariaDB `--default-time-zone` |
| 小程序请求失败 | 使用 HTTPS 域名、配置 request 合法域名、`useMock: false` |
| 修改代码不生效 | 镜像是不可变的，需要重新 build + `up -d` |

---

## 13. 实施清单

已完成：

- [x] `backend/Dockerfile`
- [x] `backend/.dockerignore`
- [x] `admin-web/Dockerfile`
- [x] `admin-web/nginx.conf`（HTTP-only）
- [x] `admin-web/.dockerignore`
- [x] `docker-compose.prod.yml`
- [x] `.env.example` / `.env` 增加 `APP_VERSION`
- [x] `certs/README.md`
- [x] `deploy/host-nginx-labourrun.conf`
- [x] `deploy/install-host-nginx.sh`
- [x] `deploy/README.md`
- [x] 更新 [06-部署方法](06-部署方法.md) 链接到本文
- [x] 后端 `bootstrap_admin` 多 worker 竞争处理
- [x] API 镜像改为 1 worker，避免雪花 ID 跨进程冲突

待执行（需要权限/外部环境）：

- [ ] 安装 host Nginx 配置并 reload（`deploy/install-host-nginx.sh`）
- [ ] 拉取 `node:22-alpine`、`nginx:1.27-alpine` 基础镜像
- [ ] `docker compose -f docker-compose.prod.yml build`
- [ ] `docker compose -f docker-compose.prod.yml up -d --pull never`
- [ ] `https://labourrun.cn/health` 返回 code 0
- [ ] 浏览器登录管理后台
- [ ] 确认 `labourrun.cn` DNS 指向本机入口
- [ ] 小程序 `useMock:false` 联调（需 C 端接口先实现）
