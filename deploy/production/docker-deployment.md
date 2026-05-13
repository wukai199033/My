# Docker 部署教程

本文档基于仓库中的 [docker-compose.prod.yml](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/docker-compose.prod.yml) 编写，适用于使用 Docker Compose 部署当前项目的后端服务。

## 一、部署目标

本教程默认通过 Docker 部署以下服务：

- FastAPI API
- Celery Worker
- Celery Beat
- PostgreSQL
- pgAdmin
- Redis
- MinIO
- MinIO 初始化任务

说明：

- 管理端 `frontend/admin` 推荐构建后以静态文件形式部署到 Nginx
- 客户端 H5 推荐从管理端 `/publish` 导出后，构建为静态资源部署
- 当前 `docker-compose.prod.yml` 主要用于后端与基础依赖服务

## 二、前置要求

服务器需已安装：

- Docker
- Docker Compose Plugin
- Git

推荐系统：

- Ubuntu 22.04 / Debian 12

检查版本：

```bash
docker -v
docker compose version
```

## 三、准备代码

```bash
cd /srv
git clone <你的仓库地址> youzan-backend
cd youzan-backend
```

如果代码已经存在：

```bash
cd /srv/youzan-backend
git pull
```

## 四、准备生产环境变量

Compose 运行时涉及两份环境文件：

- `deploy/production/.env`
  - 给 Docker Compose 本身做变量插值
- `deploy/production/backend.env`
  - 给 API / Worker / Beat 容器读取业务环境变量

如果第一次部署，可先复制模板生成真实环境文件：

```bash
cd /srv/youzan-backend
cp deploy/production/.env.example deploy/production/.env
cp deploy/production/backend.env.example deploy/production/backend.env
```

然后编辑：

```bash
vim deploy/production/.env
vim deploy/production/backend.env
```

至少要修改这些值：

- `POSTGRES_PASSWORD`
- `PGADMIN_DEFAULT_EMAIL`
- `PGADMIN_DEFAULT_PASSWORD`
- `MINIO_ROOT_USER`
- `MINIO_ROOT_PASSWORD`
- `MINIO_BUCKET`
- `APP_CORS_ORIGINS`
- `EXPORT_CLIENT_API_BASE_URL`
- `DATABASE_URL`
- `REDIS_URL`
- `JWT_SECRET_KEY`
- `JWT_REFRESH_SECRET_KEY`
- `MINIO_ACCESS_KEY`
- `MINIO_SECRET_KEY`
- `WECHAT_PAY_*`
- `ALIPAY_*`

重点说明：

- `deploy/production/.env` 中的 `POSTGRES_*`、`MINIO_ROOT_*` 用于 Compose 注入基础容器
- `deploy/production/.env` 中的 `PGADMIN_*` 用于本地受限访问 pgAdmin
- `deploy/production/backend.env` 中的 `DATABASE_URL`、`MINIO_ACCESS_KEY`、`MINIO_SECRET_KEY` 需要与之保持一致

- `EXPORT_CLIENT_API_BASE_URL` 必须是生产 API 地址，例如：
  - `https://api.your-store.com/api`

- `api`、`pgadmin`、`minio` 默认仅绑定到 `127.0.0.1`
- 公网流量建议全部通过 Nginx 反向代理进入

## 五、检查 docker-compose 生产文件

打开并确认：

- [docker-compose.prod.yml](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/docker-compose.prod.yml)

重点检查以下内容：

### 1. PostgreSQL 用户名和密码

默认示例值：

```yaml
POSTGRES_USER: app_user
POSTGRES_PASSWORD: strong_password
```

请改成真实生产值，并与 `DATABASE_URL` 保持一致。

### 2. MinIO 默认账号

默认示例值：

```yaml
MINIO_ROOT_USER: replace-access-key
MINIO_ROOT_PASSWORD: replace-secret-key
```

请替换为真实密钥。

### 3. 应用存储卷

当前生产版使用命名卷：

```yaml
volumes:
  - app_storage:/app/.storage
```

优点：

- 不依赖宿主机源码目录
- 容器升级时数据仍可保留
- 更适合生产环境

### 4. API / pgAdmin / MinIO 端口绑定

当前生产版默认绑定到本机回环地址，例如：

```yaml
ports:
  - "127.0.0.1:8000:8000"
```

这样可以避免容器端口直接暴露到公网，推荐通过 Nginx 转发。

## 六、启动容器

进入部署目录：

```bash
cd /srv/youzan-backend/deploy/production
```

构建并启动：

```bash
docker compose -f docker-compose.prod.yml up -d --build
```

首次启动 MinIO 后，执行自动建桶：

```bash
docker compose -f docker-compose.prod.yml --profile tools run --rm minio-init
```

查看状态：

```bash
docker compose -f docker-compose.prod.yml ps
```

查看日志：

```bash
docker compose -f docker-compose.prod.yml logs -f api
docker compose -f docker-compose.prod.yml logs -f celery-worker
docker compose -f docker-compose.prod.yml logs -f celery-beat
```

## 七、执行数据库迁移

当前生产版已提供一次性迁移工具服务 `migrate`。

首次启动后，推荐执行：

```bash
docker compose -f docker-compose.prod.yml --profile tools run --rm migrate
```

也可以手动在 API 容器内执行：

```bash
docker compose -f docker-compose.prod.yml exec api alembic upgrade head
```

如果需要初始化某些基础数据，可再执行对应初始化脚本。

## 八、验证后端服务

验证 API 是否正常：

```bash
curl http://127.0.0.1:8000/api/docs
```

或者通过浏览器访问：

- `http://127.0.0.1:8000/api/docs`

验证 pgAdmin：

- `http://127.0.0.1:5050`

验证 MinIO Console：

- `http://127.0.0.1:9001`

建议进一步验证：

- 登录接口
- 商品接口
- 页面发布接口
- `/healthz`
- `/api/export/client/config`
- `/api/export/client`

## 九、反向代理与 HTTPS

Docker Compose 只负责启动后端与依赖服务，生产环境仍建议使用 Nginx 做统一入口。

可直接复用这些配置模板：

- [api.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/api.conf)
- [admin.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/admin.conf)
- [storefront-h5.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/storefront-h5.conf)

推荐域名：

- API：`api.xxx.com`
- 管理端：`admin.xxx.com`
- H5：`m.xxx.com`

HTTPS 推荐使用：

- Certbot
- 云厂商负载均衡证书
- 或 CDN / 网关证书

## 十、管理端部署方式

管理端不建议放进当前 Compose 里长期运行开发服务器，生产推荐：

```bash
cd /srv/youzan-backend/frontend/admin
cp ../../deploy/production/admin.env.example .env.production
npm install
npm run build
```

然后把构建产物同步到静态目录：

```bash
rsync -av --delete dist/ /var/www/youzan-admin/
```

由 Nginx 托管。

## 十一、客户端 H5 部署方式

客户端 H5 推荐流程：

1. 登录管理端
2. 打开 `/publish`
3. 导出客户端 zip
4. 解压后进入项目目录
5. 构建 H5

示例：

```bash
npm install
npm run build:h5
```

将产物同步到：

```bash
rsync -av --delete dist/build/h5/ /var/www/youzan-storefront/
```

说明：

- 导出包中的 `src/config/api.js` 会使用后端注入的生产 API 地址
- 如果需要切换 API 地址，只改这个文件即可

## 十二、常用运维命令

### 启动

```bash
docker compose -f docker-compose.prod.yml up -d
```

### 重建并启动

```bash
docker compose -f docker-compose.prod.yml up -d --build
```

### 停止

```bash
docker compose -f docker-compose.prod.yml down
```

### 查看日志

```bash
docker compose -f docker-compose.prod.yml logs -f
```

### 只看 API 日志

```bash
docker compose -f docker-compose.prod.yml logs -f api
```

### 进入 API 容器

```bash
docker compose -f docker-compose.prod.yml exec api bash
```

### 执行迁移

```bash
docker compose -f docker-compose.prod.yml --profile tools run --rm migrate
```

### 初始化 MinIO 桶

```bash
docker compose -f docker-compose.prod.yml --profile tools run --rm minio-init
```

## 十三、升级发布流程

```bash
cd /srv/youzan-backend
git pull
cd deploy/production
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml --profile tools run --rm minio-init
docker compose -f docker-compose.prod.yml --profile tools run --rm migrate
```

然后：

- 重建管理端静态资源
- 如有页面更新，由运营重新导出客户端
- 重新构建 H5 并发布

## 十四、回滚建议

建议上线前准备：

- 数据库备份
- 旧版镜像标签
- 旧版前端静态资源备份

快速回滚思路：

1. 切回上一个 Git tag/commit
2. 重新 `docker compose up -d --build`
3. 必要时恢复数据库备份

## 十五、当前 Compose 生产特性

当前 `docker-compose.prod.yml` 已包含以下上线能力：

- `api` 健康检查：访问 `/healthz`
- `postgres` 健康检查：`pg_isready`
- `redis` 健康检查：`redis-cli ping`
- `depends_on` 基于健康状态等待
- `api` 仅绑定本机回环地址，适合配合 Nginx 暴露
- `pgadmin` 仅绑定本机回环地址
- `minio` / `minio console` 仅绑定本机回环地址
- `app_storage`、`postgres_data`、`redis_data`、`minio_data` 命名卷持久化
- `pgadmin_data` 命名卷持久化
- `restart: unless-stopped`
- `init: true`
- `stop_grace_period: 30s`
- `migrate` 一次性迁移工具服务
- `minio-init` 自动建桶工具服务

## 十六、上线检查

上线前建议结合以下文档一起执行：

- [server-go-live-checklist.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/server-go-live-checklist.md)
- [systemd-nginx-setup.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/systemd-nginx-setup.md)
- [deployment-plan-fullstack.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/docs/deployment-plan-fullstack.md)
