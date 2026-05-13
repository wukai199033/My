# Nginx 汇总配置说明

本文档汇总当前生产部署中的 5 类 Nginx 站点配置：

- API：`api.example.com`
- 管理端：`admin.example.com`
- 客户端 H5：`m.example.com`
- pgAdmin：`pgadmin.internal.example.com`
- MinIO Console：`minio-console.internal.example.com`

适用前提：

- Docker 中的 `api` 仅绑定 `127.0.0.1:8000`
- Docker 中的 `pgadmin` 仅绑定 `127.0.0.1:5050`
- Docker 中的 `minio console` 仅绑定 `127.0.0.1:9001`
- Nginx 作为统一入口

## 一、配置文件位置

当前仓库中的 Nginx 配置文件：

- API：[api.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/api.conf)
- 管理端：[admin.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/admin.conf)
- H5：[storefront-h5.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/storefront-h5.conf)
- pgAdmin：[pgadmin.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/pgadmin.conf)
- MinIO Console：[minio-console.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/minio-console.conf)

## 二、推荐域名划分

公网域名：

- `api.example.com`
- `admin.example.com`
- `m.example.com`

内网域名：

- `pgadmin.internal.example.com`
- `minio-console.internal.example.com`

说明：

- 公网站点用于业务访问
- 内网站点仅供运维或开发排障
- `pgadmin` 与 `minio console` 不建议直接暴露公网

## 三、站点职责

### 1. API 站点

- 域名：`api.example.com`
- 代理目标：`127.0.0.1:8000`
- 用途：FastAPI 接口、导出接口、WebSocket

关键点：

- 支持 `/healthz`
- 支持 `/ws/`
- 透传 `X-Forwarded-*`
- 带基础安全响应头

### 2. 管理端站点

- 域名：`admin.example.com`
- 根目录：`/var/www/youzan-admin`
- 用途：React 管理后台静态资源

关键点：

- `try_files ... /index.html`
- 适用于 SPA 前端路由

### 3. 客户端 H5 站点

- 域名：`m.example.com`
- 根目录：`/var/www/youzan-storefront`
- 用途：导出后的 UniApp H5 静态资源

关键点：

- `try_files ... /index.html`
- `/api/` 反向代理到 `127.0.0.1:8000`
- `/ws/` 反向代理到 `127.0.0.1:8000`

### 4. pgAdmin 站点

- 域名：`pgadmin.internal.example.com`
- 代理目标：`127.0.0.1:5050`
- 用途：数据库运维后台

关键点：

- 白名单 `allow/deny`
- Basic Auth 占位
- 仅建议内网/VPN/堡垒机环境访问

### 5. MinIO Console 站点

- 域名：`minio-console.internal.example.com`
- 代理目标：`127.0.0.1:9001`
- 用途：对象存储控制台

关键点：

- 白名单 `allow/deny`
- Basic Auth 占位
- 仅建议内网/VPN/堡垒机环境访问

## 四、推荐部署结构

```text
Internet
  -> Nginx
     -> admin.example.com -> /var/www/youzan-admin
     -> m.example.com -> /var/www/youzan-storefront
     -> api.example.com -> 127.0.0.1:8000

Internal / VPN / SSH Tunnel
  -> Nginx
     -> pgadmin.internal.example.com -> 127.0.0.1:5050
     -> minio-console.internal.example.com -> 127.0.0.1:9001
```

## 五、Nginx 安装路径建议

站点文件建议放到：

- `/etc/nginx/sites-available/`

软链接到：

- `/etc/nginx/sites-enabled/`

示例：

```bash
sudo cp deploy/production/nginx/api.conf /etc/nginx/sites-available/api.conf
sudo cp deploy/production/nginx/admin.conf /etc/nginx/sites-available/admin.conf
sudo cp deploy/production/nginx/storefront-h5.conf /etc/nginx/sites-available/storefront-h5.conf
sudo cp deploy/production/nginx/pgadmin.conf /etc/nginx/sites-available/pgadmin.conf
sudo cp deploy/production/nginx/minio-console.conf /etc/nginx/sites-available/minio-console.conf
```

```bash
sudo ln -s /etc/nginx/sites-available/api.conf /etc/nginx/sites-enabled/api.conf
sudo ln -s /etc/nginx/sites-available/admin.conf /etc/nginx/sites-enabled/admin.conf
sudo ln -s /etc/nginx/sites-available/storefront-h5.conf /etc/nginx/sites-enabled/storefront-h5.conf
sudo ln -s /etc/nginx/sites-available/pgadmin.conf /etc/nginx/sites-enabled/pgadmin.conf
sudo ln -s /etc/nginx/sites-available/minio-console.conf /etc/nginx/sites-enabled/minio-console.conf
```

## 六、上线前必须替换的占位值

至少替换这些域名：

- `api.example.com`
- `admin.example.com`
- `m.example.com`
- `pgadmin.internal.example.com`
- `minio-console.internal.example.com`

至少替换这些访问控制项：

- `allow 10.0.0.0/8`
- `allow 172.16.0.0/12`
- `allow 192.168.0.0/16`
- `auth_basic_user_file`

说明：

- 白名单应改为你公司的办公网段、VPN 网段或堡垒机出口 IP
- Basic Auth 密码文件路径应改成你的真实路径

## 七、Basic Auth 生成示例

生成 pgAdmin 密码文件：

```bash
sudo apt-get install apache2-utils -y
sudo htpasswd -c /etc/nginx/.htpasswd_pgadmin opsadmin
```

生成 MinIO Console 密码文件：

```bash
sudo htpasswd -c /etc/nginx/.htpasswd_minio_console opsadmin
```

## 八、校验与重载

校验配置：

```bash
sudo nginx -t
```

重载：

```bash
sudo systemctl reload nginx
```

## 九、推荐 HTTPS 策略

公网域名建议全部启用 HTTPS：

- `api.example.com`
- `admin.example.com`
- `m.example.com`

内网域名也建议启用 HTTPS，如果你们公司有：

- 内网 CA
- 零信任网关
- 内部 LB / Ingress

如果暂时没有，也至少确保：

- 只能通过 VPN 或 SSH 隧道访问
- 不对公网开放

## 十、推荐最终组合

- `api.example.com`：公网业务 API
- `admin.example.com`：公网管理端
- `m.example.com`：公网客户端 H5
- `pgadmin.internal.example.com`：仅内网运维
- `minio-console.internal.example.com`：仅内网运维

如果你们运维要求更严，建议进一步收口为：

- pgAdmin 不走 Nginx，只允许 SSH 隧道
- MinIO Console 不走 Nginx，只允许 SSH 隧道
