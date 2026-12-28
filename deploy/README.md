# 宿主机 Nginx 边缘配置

当前宿主机已有 Nginx 监听 443，用于把 `192.168.100.87` 反代到 code-server（127.0.0.1:8080）。

本方案不停止 host Nginx，而是新增一个 `labourrun.cn` / `www.labourrun.cn` 的 server 块，反代到 web 容器的 `127.0.0.1:3308`。

## 安装

```bash
cd /home/ubuntu/labour/activities

# 证书权限：root 读取即可
chmod 600 certs/labourrun.cn.key
chmod 644 certs/labourrun.cn_bundle.pem

sudo cp deploy/host-nginx-labourrun.conf /etc/nginx/conf.d/labourrun.conf
sudo nginx -t
sudo systemctl reload nginx
```

## 依赖

- `docker-compose.prod.yml` 中 web 映射默认：`${WEB_BIND_IP:-0.0.0.0}:3308:3308`；只允许本机 host Nginx 反代时在 `.env` 设置 `WEB_BIND_IP=127.0.0.1`
- web 容器内的 Nginx 负责静态文件和 `/admin/v1`、`/api/v1` 反代
- host Nginx 只负责 TLS 和把 `/` 转给 3308


## 应用容器

```bash
cd /home/ubuntu/labour/activities

# 需要 docker 权限：加入 docker 组，或使用 sudo docker compose
docker compose -f docker-compose.prod.yml build
docker compose -f docker-compose.prod.yml up -d --pull never

docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml logs -f api
```

web 容器默认映射 `0.0.0.0:3308:3308`，局域网可直接访问 `http://<服务器IP>:3308`；host Nginx 仍可通过 `http://127.0.0.1:3308` 反代并负责 443 和证书。如不需要局域网直连，可在 `.env` 设置 `WEB_BIND_IP=127.0.0.1`。

## 检查

```bash
curl -k https://labourrun.cn/healthz
curl -k https://labourrun.cn/health
```

## 说明

- 原来的 443 server（`192.168.100.87` → code-server）保持不变。
- 如果 3308 被占用，修改 compose 映射和本配置里的 `proxy_pass` 端口。
- 证书文件是 `labourrun.cn_bundle.pem` / `labourrun.cn.key`，SAN 同时包含 `labourrun.cn` 和 `www.labourrun.cn`。
- 域名 DNS 需指向本机公网入口；当前从本机解析 `labourrun.cn` 为 `111.230.16.196`，请确认该地址是否为本机入口/转发。
