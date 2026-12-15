# 管理后台前端

Vue 3 + Vite + TypeScript + Element Plus，对应后端 `/admin/v1`。

## 页面

- 登录
- 工作台（统计卡片、近 7 天报名趋势、状态分布、热门活动排行、待办提醒）
- 活动管理（列表、只读详情、新建/编辑、封面/图集上传、腾讯地图选点、场次地点、工作人员分配、动态表单设计器与条件显隐）
- 报名管理（列表、详情、审核通过/拒绝/取消、报名报表与 Excel 导出；支持按微信用户筛选并自动打开指定报名）
- 签到管理（名单、统计、手动签到）
- 抽签管理（抽签制活动状态、按场次发起抽签、抽签记录）
- 内容管理（Banner、公告增删改查与 Banner 图片上传）
- 操作日志（管理员写操作记录查询）
- 用户管理（注册过的人员、按手机号/姓名筛选、重复检测、报名人列表与搜索、黑名单增删、管理员账号创建、角色设置、禁用/启用、重置初始密码）
- 新管理员首次登录强制修改初始密码

## 开发

```bash
cd admin-web
npm install --registry=https://registry.npmmirror.com
npm run dev
```

默认访问 `http://<服务器IP>:5173`。

Vite 会把 `/admin/v1` 代理到 `http://127.0.0.1:8000`。如果后端不在这个端口：

```bash
VITE_API_PROXY=http://127.0.0.1:8012 npm run dev
```

登录账号来自项目根目录 `.env` 的 `ADMIN_INIT_USERNAME` / `ADMIN_INIT_PASSWORD`。首次启动后端会自动创建超级管理员；登录后请修改密码。

### 腾讯地图选点

后台活动/场次编辑使用腾讯位置服务 JavaScript API GL 地图选点。

在 `admin-web/.env` 中配置：

```bash
VITE_TENCENT_MAP_KEY=你的腾讯位置服务_JS_API_Key
```

- Key 会出现在前端静态资源中，不是服务端 Secret；必须在腾讯位置服务控制台配置域名白名单。
- 本地开发需要重启 Vite 才会读取新 Key。
- 修改 Key 后必须重新执行 `npm run build` 或重新构建镜像。
- 地图选点需要开通 JavaScript API GL 权限；建议同时开通 WebService API 权限，用于地址搜索和逆地址解析。

## 构建

```bash
npm run build
```

产物在 `admin-web/dist/`。生产环境用 Nginx/Caddy 托管静态文件，并把 `/admin/v1` 反向代理到 FastAPI。

Nginx 示例：

```nginx
server {
    listen 80;
    server_name admin.example.com;

    root /opt/labour/activities/admin-web/dist;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /admin/v1/ {
        proxy_pass http://127.0.0.1:3307;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

## 独立镜像 `labour-web`

`labour-web` 只负责管理页面静态文件和 API 反代，不包含后端代码、数据库和数据库账号。API 必须是另一个容器，并在同一 Docker 网络中可通过 `api:3307` 访问。

### 镜像边界

| 项目 | 内容 |
|---|---|
| 镜像名 | `labour-web:${APP_VERSION}` |
| 构建上下文 | `admin-web/` |
| 运行时 | Nginx + `npm run build` 产物 |
| 容器内端口 | `3308` |
| API 上游 | `http://api:3307` |
| 持久化 | 无 |
| 数据库 | 不直接连接；数据库只由 API 访问 |
| TLS | 镜像只提供 HTTP，HTTPS 由 host Nginx 终止 |
| 健康检查 | 镜像内 `http://127.0.0.1:3308/healthz` |

> 基础镜像 `nginx:1.27-alpine` 的元数据里可能还保留 `80/tcp` 声明；本项目的 Nginx 实际只监听 `3308`。

### 构建镜像

以下命令假设当前用户已加入 docker 组，`docker run --rm hello-world` 能成功。

```bash
cd /home/ubuntu/labour/activities
# 从根目录 .env 读取 VITE_TENCENT_MAP_KEY
set -a
. ./.env
set +a
docker build \
  --build-arg VITE_TENCENT_MAP_KEY="$VITE_TENCENT_MAP_KEY" \
  -t labour-web:0.1.0 \
  -f admin-web/Dockerfile \
  admin-web
```

如果 Docker Hub 访问超时（常见于 IPv6 网络），先拉镜像再打标准 tag：

```bash
docker pull docker.m.daocloud.io/library/node:22-alpine
docker tag  docker.m.daocloud.io/library/node:22-alpine node:22-alpine

docker pull docker.m.daocloud.io/library/nginx:1.27-alpine
docker tag  docker.m.daocloud.io/library/nginx:1.27-alpine nginx:1.27-alpine
```

检查：

```bash
docker image inspect labour-web:0.1.0 \
  --format '{{json .Config.ExposedPorts}}'
# 输出包含 3308/tcp；以 Nginx 实际 listen 3308 为准
```

### 导出、导入和推送

```bash
# 构建机
docker save labour-web:0.1.0 | gzip > labour-web-0.1.0.tar.gz
scp labour-web-0.1.0.tar.gz ubuntu@目标机器:/tmp/

# 目标机器
gunzip -c /tmp/labour-web-0.1.0.tar.gz | docker load
docker image inspect labour-web:0.1.0 >/dev/null
```

有镜像仓库时：

```bash
docker tag labour-web:0.1.0 registry.example.com/labour/labour-web:0.1.0
docker push registry.example.com/labour/labour-web:0.1.0
```

### 新机器部署

#### 1. Docker 权限

```bash
sudo usermod -aG docker "$USER"
newgrp docker
docker run --rm hello-world
docker compose version
```

#### 2. 网络前置条件

`admin-web/nginx.conf` 写死了：

```nginx
set $api http://api:3307;
```

所以目标机器必须满足以下之一：

- API 容器和 web 容器在同一 Docker 网络 `labour-api-net`，且 API 在该网络中的名称/别名是 `api`。
- 或者修改 `admin-web/nginx.conf` 的 upstream 为 API 的私网 IP/域名，然后重新构建 `labour-web` 镜像。

先启动 API 时，`backend/docker-compose.api.yml` 会创建 `labour-api-net`。如果 web 先启动，可以手动创建：

```bash
docker network inspect labour-api-net >/dev/null 2>&1 || docker network create labour-api-net
```

**跨机器部署时不能直接解析 `api`**：必须改 Nginx upstream，或者让 host Nginx 直接反代 API。

#### 3. 配置

```bash
cd /home/ubuntu/labour/activities/admin-web
cp .env.web.example .env
chmod 600 .env
```

编辑：

```bash
APP_VERSION=0.1.0
WEB_BIND_IP=127.0.0.1
```

- `WEB_BIND_IP=127.0.0.1`：和 host Nginx 同机，只允许本机反代。
- 独立机器访问：填 web 机器的私网 IP，并限制防火墙。
- 本文件不需要数据库密码、JWT 或管理员密码。

#### 4. 启动

```bash
cd /home/ubuntu/labour/activities/admin-web

docker compose -f docker-compose.web.yml up -d
docker compose -f docker-compose.web.yml ps
docker compose -f docker-compose.web.yml logs -f web
```

容器内监听 `3308`，默认映射为宿主机 `127.0.0.1:3308`。

#### 5. 验证

```bash
curl http://127.0.0.1:3308/healthz
# ok

curl -I http://127.0.0.1:3308/
# HTTP/1.1 200 OK

curl http://127.0.0.1:3308/health
# 透传到 API；API 正常时返回 {"code":0,...}
```

如果 `/healthz` 正常、`/` 正常，但 `/health` 或 `/admin/v1` 返回 502：

1. 检查 API 容器是否在同一网络。
2. 检查 API 容器名称/别名是否为 `api`。
3. 检查 API 是否监听 `3307`。
4. 检查 Nginx 日志：

```bash
docker compose -f docker-compose.web.yml logs web
```

#### 6. host Nginx 接入

host Nginx 终止 TLS 后，把 `/` 全部反代到 web：

```nginx
server {
    listen 443 ssl;
    server_name admin.example.com;

    ssl_certificate     /path/to/fullchain.pem;
    ssl_certificate_key /path/to/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:3308;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

`labour-web` 只提供 HTTP，不要让 `3308` 直接暴露公网。完整 host Nginx 配置见 [deploy/host-nginx-labourrun.conf](../deploy/host-nginx-labourrun.conf)。

#### 7. 升级与回滚

```bash
# 构建机
cd /home/ubuntu/labour/activities
docker build -t labour-web:0.1.1 -f admin-web/Dockerfile admin-web
docker save labour-web:0.1.1 | gzip > labour-web-0.1.1.tar.gz

# 目标机器：导入镜像后，把 admin-web/.env 的 APP_VERSION 改为 0.1.1
cd /home/ubuntu/labour/activities/admin-web
docker compose -f docker-compose.web.yml up -d
```

回滚时把 `APP_VERSION` 改回上一版并重新 `up -d`。镜像无状态；如果修改了 `admin-web/nginx.conf` 或前端代码，必须重新构建镜像，不能只重启容器。

### API 地址耦合

`labour-web` 的 Nginx 配置是镜像内文件，不是运行时环境变量：

- 同机同网络：保持 `api:3307`，不需要改。
- 跨机器：修改 `admin-web/nginx.conf` 的 `set $api http://<API私网IP>:3307;`，然后重新 build。
- 如果 API 和 web 不在同一 Docker 网络，也可以让 host Nginx 分别反代静态文件/API，但这会绕过 `labour-web` 的同源反代设计，需自行调整。

## 完整三容器方案

当前生产方案由 `admin-web/Dockerfile` 构建 Nginx 静态镜像，host Nginx 终止 TLS 并反代到 `127.0.0.1:3308`。完整说明见 [docs/09-Docker镜像构建与部署.md](../docs/09-Docker镜像构建与部署.md)。

## 说明

- 当前是核心闭环版本：登录/RBAC、活动/场次、动态表单、报名审核、签到。
- 订单/退款、抽签、内容/消息/统计/系统管理页面尚未实现。
- 活动封面使用本地上传：JPG/PNG/WebP，≤5MB，服务端居中裁剪为 16:9（1280×720）；分享图仍填写 URL。
- 构建时 Element Plus 全量引入，首包较大；后续可改为按需引入。
- Node 20 可构建；依赖提示 Node 22 更佳。
