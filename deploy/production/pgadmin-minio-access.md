# pgAdmin 与 MinIO Console 访问说明

本文档适用于当前生产版 Docker 编排：

- `api` 仅绑定 `127.0.0.1:8000`
- `pgadmin` 仅绑定 `127.0.0.1:5050`
- `minio` API 仅绑定 `127.0.0.1:9000`
- `minio console` 仅绑定 `127.0.0.1:9001`

这意味着：

- 以上端口不会直接暴露到公网
- 推荐优先使用内网访问或 SSH 隧道
- 不建议把 `pgadmin` 与 `minio console` 直接对公网开放

## 一、推荐访问方式

推荐优先级如下：

1. 服务器本机访问
2. 堡垒机或内网跳板机访问
3. SSH 本地端口转发
4. 受限内网 Nginx 反向代理

不推荐：

- 直接开放 `5050`、`9001` 到公网
- 直接开放数据库端口到公网

## 二、服务器本机访问

如果你已经登录到服务器本机，可直接访问：

- pgAdmin: `http://127.0.0.1:5050`
- MinIO Console: `http://127.0.0.1:9001`
- MinIO API: `http://127.0.0.1:9000`

可先确认容器运行状态：

```bash
cd /srv/youzan-backend/deploy/production
docker compose -f docker-compose.prod.yml ps
```

## 三、SSH 隧道访问

这是最推荐的远程访问方式。

### 1. 转发 pgAdmin

在你的本地电脑执行：

```bash
ssh -L 5050:127.0.0.1:5050 user@your-server-ip
```

然后在本地浏览器打开：

- `http://127.0.0.1:5050`

### 2. 转发 MinIO Console

```bash
ssh -L 9001:127.0.0.1:9001 user@your-server-ip
```

然后在本地浏览器打开：

- `http://127.0.0.1:9001`

### 3. 同时转发 pgAdmin 与 MinIO Console

```bash
ssh -L 5050:127.0.0.1:5050 -L 9001:127.0.0.1:9001 user@your-server-ip
```

### 4. 同时转发 MinIO API

如果你需要本地使用 `mc` 或 SDK 调试 MinIO，也可以加上：

```bash
ssh -L 5050:127.0.0.1:5050 -L 9000:127.0.0.1:9000 -L 9001:127.0.0.1:9001 user@your-server-ip
```

本地可访问：

- pgAdmin: `http://127.0.0.1:5050`
- MinIO API: `http://127.0.0.1:9000`
- MinIO Console: `http://127.0.0.1:9001`

## 四、Windows 本地 SSH 隧道

如果你在 Windows PowerShell 中操作，可直接执行：

```powershell
ssh -L 5050:127.0.0.1:5050 -L 9001:127.0.0.1:9001 user@your-server-ip
```

如果使用私钥：

```powershell
ssh -i C:\path\to\id_rsa -L 5050:127.0.0.1:5050 -L 9001:127.0.0.1:9001 user@your-server-ip
```

## 五、pgAdmin 登录说明

pgAdmin 登录账号来自：

- `deploy/production/.env`

对应变量：

- `PGADMIN_DEFAULT_EMAIL`
- `PGADMIN_DEFAULT_PASSWORD`

首次登录后，建议立即：

- 修改默认密码
- 仅允许运维账号使用
- 不要将浏览器自动保存密码共享给多人

### 添加 PostgreSQL 连接

在 pgAdmin 中新增 Server 时：

- Host: `postgres`
- Port: `5432`
- Username: `POSTGRES_USER`
- Password: `POSTGRES_PASSWORD`

说明：

- 如果你是通过 pgAdmin 容器访问数据库，主机名应使用 Compose 服务名 `postgres`
- 不要填 `127.0.0.1`，否则会指向 pgAdmin 容器自身

## 六、MinIO Console 登录说明

MinIO Console 登录账号来自：

- `deploy/production/.env`

对应变量：

- `MINIO_ROOT_USER`
- `MINIO_ROOT_PASSWORD`

桶默认由 `minio-init` 自动创建：

- `MINIO_BUCKET`

如果桶未创建，可手动执行：

```bash
cd /srv/youzan-backend/deploy/production
docker compose -f docker-compose.prod.yml --profile tools run --rm minio-init
```

## 七、受限内网反向代理

如果公司内部有 VPN、零信任网关或办公内网，可通过 Nginx 仅对内暴露：

- `pgadmin.internal.example.com`
- `minio-console.internal.example.com`

建议同时加上这些限制：

- 内网 IP 白名单
- Basic Auth
- 公司 VPN
- 双因素认证

Nginx 示例思路：

```nginx
location / {
  allow 10.0.0.0/8;
  allow 192.168.0.0/16;
  deny all;

  proxy_pass http://127.0.0.1:5050;
}
```

## 八、安全建议

- 不要把 `pgadmin` 或 `minio console` 直接暴露到公网
- 不要复用弱密码
- 仅在排障、运维、巡检时临时访问
- 使用完毕后关闭 SSH 隧道
- 定期轮换 `PGADMIN_DEFAULT_PASSWORD`
- 定期轮换 `MINIO_ROOT_PASSWORD`

## 九、排障命令

### 查看端口监听

```bash
ss -lntp | grep -E "8000|5050|9000|9001"
```

### 查看容器状态

```bash
cd /srv/youzan-backend/deploy/production
docker compose -f docker-compose.prod.yml ps
```

### 查看 pgAdmin 日志

```bash
docker compose -f docker-compose.prod.yml logs -f pgadmin
```

### 查看 MinIO 日志

```bash
docker compose -f docker-compose.prod.yml logs -f minio
```

### 重新初始化桶

```bash
docker compose -f docker-compose.prod.yml --profile tools run --rm minio-init
```

## 十、推荐做法

- API：公网域名 + Nginx
- pgAdmin：SSH 隧道
- MinIO Console：SSH 隧道
- MinIO API：仅应用内网访问，必要时再临时转发

如果需要进一步收口权限，建议下一步增加：

- `pgadmin` 基于 profile 按需启动
- MinIO Console 独立内网域名与访问白名单
- 运维专用 Bastion Host / Jump Server
