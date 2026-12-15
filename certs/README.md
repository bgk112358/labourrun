# 证书目录

当前使用域名：`labourrun.cn` / `www.labourrun.cn`。

| 文件 | 说明 |
|---|---|
| `labourrun.cn_bundle.pem` | 证书 + 中间证书链，SAN：`labourrun.cn`、`www.labourrun.cn` |
| `labourrun.cn.key` | 私钥 |

证书有效期：**2026-12-09 至 2027-03-09**（TrustAsia DV TLS ECC）。

## 权限

host Nginx 以 root 启动并读取证书，私钥只允许 root/部署用户读取：

```bash
chmod 600 labourrun.cn.key
chmod 644 labourrun.cn_bundle.pem
```

## 校验

```bash
openssl x509 -in labourrun.cn_bundle.pem -noout -subject -dates -ext subjectAltName
```

## 使用位置

- host Nginx：`/etc/nginx/conf.d/labourrun.conf` 直接引用本目录的绝对路径。
- web 容器不读取证书，TLS 由 host Nginx 终止。

## 注意

- 当前从本机解析 `labourrun.cn` / `www.labourrun.cn` 为 `111.230.16.196`，和本机公网出口 `183.23.74.52` 不同。请确认该 DNS 是否指向本机入口或前置负载均衡；如果不指向本机，域名无法访问到本方案。
- 证书到期前需要续期，并替换本目录文件后 `sudo systemctl reload nginx`。
