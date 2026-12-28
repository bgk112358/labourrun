# 职工活动报名系统

微信小程序活动报名系统，包含微信小程序、管理后台前端、FastAPI 后端和 MariaDB 数据库。

## 目录结构

```text
activities/                     # 仓库根目录
├── backend/                    # FastAPI 后端
│   ├── app/
│   ├── tests/
│   ├── scripts/
│   ├── Dockerfile
│   ├── docker-compose.api.yml  # API 独立部署
│   ├── .env.api.example        # API 独立部署环境变量模板
│   └── requirements.txt
├── admin-web/                  # Vue 3 + Element Plus 管理后台
│   ├── docker-compose.web.yml  # 管理页面独立部署
│   ├── .env.web.example        # Web 独立部署环境变量模板
│   └── src/
├── miniprogram/                # 原生微信小程序
├── database/                   # 数据库初始化 SQL 与运维说明
│   ├── docker-compose.db.yml   # 数据库独立机器部署
│   ├── .env.example            # DB-only 环境变量模板
│   ├── init/
│   │   ├── 00-create-database.sql
│   │   ├── V01__schema.sql
│   │   ├── V02__seed.sql
│   │   ├── V03__user_blacklist.sql
│   │   ├── V04__activity_frozen_status.sql
│   │   ├── V05__project_admin_role.sql
│   │   └── V06__admin_must_change_password.sql
│   └── README.md
├── deploy/                     # 宿主机 Nginx 与部署脚本
├── docs/                       # 需求、接口、数据库、部署文档
├── certs/                      # TLS 证书（私钥不提交仓库）
├── docker-compose.yml          # 开发环境
├── docker-compose.prod.yml     # 生产/预发三容器环境
├── .env.example
└── .gitignore
```

## 快速开始（开发环境）

```bash
cd /home/ubuntu/labour/activities
cp .env.example .env
chmod 600 .env
# 修改 MARIADB_ROOT_PASSWORD、MARIADB_PASSWORD、JWT_SECRET、ADMIN_INIT_PASSWORD

docker compose up -d --pull never
docker compose ps
docker compose logs -f app
```

- API 文档：`http://127.0.0.1:8000/docs`（宿主机 8000 → 容器 3307）
- 健康检查：`http://127.0.0.1:8000/health`
- 管理后台：`http://<服务器IP>:5173`（`cd admin-web && npm run dev`）
- 小程序：用微信开发者工具导入 `miniprogram/`，默认请求开发后端；可切回 mock 预览

首次启动会创建 `labour_activities` 数据库，并按顺序执行 `database/init/` 下的初始化 SQL。已有数据卷不会重复执行。

## 生产部署

生产使用 `docker-compose.prod.yml` 三容器方案：MariaDB + FastAPI + Nginx 静态站点。宿主机 Nginx 负责 TLS 边缘。

```bash
docker compose -f docker-compose.prod.yml build
docker compose -f docker-compose.prod.yml up -d --pull never
```

完整步骤、前置条件、依赖关系和回滚方法见 [docs/09-Docker镜像构建与部署.md](docs/09-Docker镜像构建与部署.md)。

## 文档

- [01-报名小程序元素与数据](docs/01-报名小程序元素与数据.md)
- [02-接口契约-小程序端](docs/02-接口契约-小程序端.md)
- [03-接口契约-管理端](docs/03-接口契约-管理端.md)
- [04-数据库设计](docs/04-数据库设计.md)
- [05-开发环境](docs/05-开发环境.md)
- [06-部署方法](docs/06-部署方法.md)
- [07-管理后台前端](docs/07-管理后台前端.md)
- [08-微信小程序](docs/08-微信小程序.md)
- [09-Docker镜像构建与部署](docs/09-Docker镜像构建与部署.md)
- [数据库初始化说明](database/README.md)

## 说明

- `.env`、`certs/*.key`、`certs/*.pem` 不应提交到仓库。
- 小程序当前默认 `useMock: false`，请求 `http://192.168.100.87:8000/api/v1`；微信开发者工具模拟器当前使用 `config.devLogin`（`dev:demo`）调用后端开发登录，真机仍使用 `wx.login`；首次进入静默创建用户。生产需配置真实微信 AppID/AppSecret、HTTPS 域名和 request 合法域名，并关闭 `devLogin.enabled`。
- 生产数据库备份、迁移和账号权限见 [docs/06-部署方法.md](docs/06-部署方法.md) 与 [docs/09-Docker镜像构建与部署.md](docs/09-Docker镜像构建与部署.md)。
