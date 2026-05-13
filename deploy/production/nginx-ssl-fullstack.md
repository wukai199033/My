# Nginx HTTPS 全量配置说明

本文档汇总当前仓库中可直接参考的 HTTPS Nginx 配置：

- API HTTPS
- 管理端 HTTPS
- 客户端 H5 HTTPS
- pgAdmin HTTPS 严格版
- MinIO Console HTTPS 严格版

## 一、配置文件清单

HTTPS 公网站点：

- API：[api.https.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/api.https.conf)
- 管理端：[admin.https.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/admin.https.conf)
- H5：[storefront-h5.https.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/storefront-h5.https.conf)

HTTPS 内网站点：

- pgAdmin 严格版：[pgadmin.vpn.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/pgadmin.vpn.conf)
- MinIO Console 严格版：[minio-console.vpn.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/minio-console.vpn.conf)

基础 HTTP / 非严格版仍可参考：

- [api.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/api.conf)
- [admin.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/admin.conf)
- [storefront-h5.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/storefront-h5.conf)
- [pgadmin.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/pgadmin.conf)
- [minio-console.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/minio-console.conf)

## 二、推荐域名

公网域名：

- `api.example.com`
- `admin.example.com`
- `m.example.com`

内网 / VPN 域名：

- `pgadmin.internal.example.com`
- `minio-console.internal.example.com`

## 三、证书路径占位

当前示例默认使用 Let's Encrypt 路径：

```text
/etc/letsencrypt/live/<domain>/fullchain.pem
/etc/letsencrypt/live/<domain>/privkey.pem
```

如果你使用的是：

- 云厂商证书
- 公司内部 CA
- 负载均衡卸载证书

请把配置中的证书路径替换成真实路径。

## 四、公共 HTTPS 策略

所有 HTTPS 示例都包含：

- `listen 443 ssl http2`
- `listen 80` 跳转到 `https`
- `ssl_protocols TLSv1.2 TLSv1.3`
- `Strict-Transport-Security`
- `X-Content-Type-Options`
- `X-Frame-Options`
- `Referrer-Policy`

## 五、各站点用途

### 1. API HTTPS

- 配置文件：`nginx/api.https.conf`
- 反代目标：`127.0.0.1:8000`
- 支持：
  - `/healthz`
  - `/ws/`
  - 标准 API 代理

### 2. 管理端 HTTPS

- 配置文件：`nginx/admin.https.conf`
- 静态目录：`/var/www/youzan-admin`
- 适用于 React SPA 路由

### 3. H5 HTTPS

- 配置文件：`nginx/storefront-h5.https.conf`
- 静态目录：`/var/www/youzan-storefront`
- 支持：
  - 前端路由
  - `/api/`
  - `/ws/`

### 4. pgAdmin HTTPS 严格版

- 配置文件：`nginx/pgadmin.vpn.conf`
- 代理目标：`127.0.0.1:5050`
- 强限制：
  - 仅 `VPN` 网段允许访问
  - 强制 `Basic Auth`

### 5. MinIO Console HTTPS 严格版

- 配置文件：`nginx/minio-console.vpn.conf`
- 代理目标：`127.0.0.1:9001`
- 强限制：
  - 仅 `VPN` 网段允许访问
  - 强制 `Basic Auth`

## 六、上线前必须替换

### 域名

- `api.example.com`
- `admin.example.com`
- `m.example.com`
- `pgadmin.internal.example.com`
- `minio-console.internal.example.com`

### 证书路径

- `/etc/letsencrypt/live/.../fullchain.pem`
- `/etc/letsencrypt/live/.../privkey.pem`

### VPN 网段

严格版默认示例：

```text
10.8.0.0/24
```

你需要替换为真实 VPN 网段。

### Basic Auth 文件

- `/etc/nginx/.htpasswd_pgadmin_vpn`
- `/etc/nginx/.htpasswd_minio_console_vpn`

## 七、Basic Auth 生成命令

```bash
sudo apt-get install apache2-utils -y
sudo htpasswd -c /etc/nginx/.htpasswd_pgadmin_vpn opsadmin
sudo htpasswd -c /etc/nginx/.htpasswd_minio_console_vpn opsadmin
```

## 八、站点启用示例

```bash
sudo cp deploy/production/nginx/api.https.conf /etc/nginx/sites-available/api.https.conf
sudo cp deploy/production/nginx/admin.https.conf /etc/nginx/sites-available/admin.https.conf
sudo cp deploy/production/nginx/storefront-h5.https.conf /etc/nginx/sites-available/storefront-h5.https.conf
sudo cp deploy/production/nginx/pgadmin.vpn.conf /etc/nginx/sites-available/pgadmin.vpn.conf
sudo cp deploy/production/nginx/minio-console.vpn.conf /etc/nginx/sites-available/minio-console.vpn.conf
```

```bash
sudo ln -s /etc/nginx/sites-available/api.https.conf /etc/nginx/sites-enabled/api.https.conf
sudo ln -s /etc/nginx/sites-available/admin.https.conf /etc/nginx/sites-enabled/admin.https.conf
sudo ln -s /etc/nginx/sites-available/storefront-h5.https.conf /etc/nginx/sites-enabled/storefront-h5.https.conf
sudo ln -s /etc/nginx/sites-available/pgadmin.vpn.conf /etc/nginx/sites-enabled/pgadmin.vpn.conf
sudo ln -s /etc/nginx/sites-available/minio-console.vpn.conf /etc/nginx/sites-enabled/minio-console.vpn.conf
```

## 九、校验与重载

```bash
sudo nginx -t
sudo systemctl reload nginx
```

## 十、推荐最终实践

- API：公网 HTTPS
- 管理端：公网 HTTPS
- H5：公网 HTTPS
- pgAdmin：VPN 网段 + Basic Auth + HTTPS
- MinIO Console：VPN 网段 + Basic Auth + HTTPS

如果安全要求更高，建议：

- pgAdmin 只允许 SSH 隧道，不走 Nginx
- MinIO Console 只允许 SSH 隧道，不走 Nginx
