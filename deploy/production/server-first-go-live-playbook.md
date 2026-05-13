# 服务器首次上线从 0 到 1 执行清单

本文档用于首次把整套系统部署到新服务器并完成上线。

适用范围：

- FastAPI 后端
- React 管理端
- UniApp H5 客户端
- Docker + Nginx
- PostgreSQL + Redis + MinIO

## 一、上线目标

最终需要达到：

- `api.example.com` 可访问
- `admin.example.com` 可访问
- `m.example.com` 可访问
- 导出客户端功能正常
- 登录、下单、支付、售后、客服等接口可通
- 证书自动续期正常
- 运维资料交接完整

## 二、准备阶段

### 1. 服务器准备

- 准备 Linux 服务器
- 确认公网 IP
- 开通 `80`、`443`
- 如需 SSH 隧道，确认 `22` 端口可访问

### 2. 域名准备

- 配置 `api.example.com`
- 配置 `admin.example.com`
- 配置 `m.example.com`
- 如需内网运维域名，再配置：
  - `pgadmin.internal.example.com`
  - `minio-console.internal.example.com`

### 3. 安装基础软件

- Docker
- Docker Compose Plugin
- Git
- Nginx
- Certbot

参考文档：

- [docker-deployment.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/docker-deployment.md)
- [certbot-renewal-guide.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/certbot-renewal-guide.md)

## 三、代码与配置准备

### 1. 拉取代码

```bash
cd /srv
git clone <你的仓库地址> youzan-backend
cd /srv/youzan-backend
```

### 2. 复制生产配置

```bash
cd /srv/youzan-backend/deploy/production
cp .env.example .env
cp backend.env.example backend.env
cp ../production/admin.env.example ../../frontend/admin/.env.production
```

### 3. 填写关键配置

必须填写：

- `deploy/production/.env`
- `deploy/production/backend.env`
- `frontend/admin/.env.production`

重点项：

- 数据库密码
- Redis 地址
- MinIO 账号
- JWT 密钥
- 支付密钥
- `EXPORT_CLIENT_API_BASE_URL`
- `APP_CORS_ORIGINS`
- 管理端 API 地址

## 四、启动后端服务

### 1. 启动容器

```bash
cd /srv/youzan-backend/deploy/production
docker compose -f docker-compose.prod.yml up -d --build
```

### 2. 初始化 MinIO 桶

```bash
docker compose -f docker-compose.prod.yml --profile tools run --rm minio-init
```

### 3. 执行数据库迁移

```bash
docker compose -f docker-compose.prod.yml --profile tools run --rm migrate
```

### 4. 检查容器状态

```bash
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml logs -f api
```

## 五、部署管理端

### 1. 构建管理端

```bash
cd /srv/youzan-backend/frontend/admin
npm install
npm run build
```

### 2. 发布静态文件

```bash
sudo mkdir -p /var/www/youzan-admin
sudo rsync -av --delete dist/ /var/www/youzan-admin/
```

## 六、部署客户端 H5

### 1. 在管理端发布页面

- 登录管理端
- 确认装修页面已发布

### 2. 导出客户端

- 打开 `/publish`
- 导出客户端 zip
- 下载并解压

### 3. 构建 H5

```bash
npm install
npm run build:h5
```

### 4. 发布静态文件

```bash
sudo mkdir -p /var/www/youzan-storefront
sudo rsync -av --delete dist/build/h5/ /var/www/youzan-storefront/
```

## 七、配置 Nginx

根据你的部署模式选择：

- HTTP 基础版
- HTTPS 公网版
- HTTPS 严格运维版

推荐文档：

- [nginx-fullstack-summary.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx-fullstack-summary.md)
- [nginx-ssl-fullstack.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx-ssl-fullstack.md)
- [https-enable-all-domains.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/https-enable-all-domains.md)

## 八、申请 HTTPS 证书

公网域名推荐：

- `api.example.com`
- `admin.example.com`
- `m.example.com`

参考：

- [certbot-renewal-guide.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/certbot-renewal-guide.md)

完成后：

```bash
sudo nginx -t
sudo systemctl reload nginx
```

## 九、配置回调与外部平台

至少确认：

- 微信支付回调地址
- 支付宝回调地址
- 小程序合法请求域名
- MinIO 公网访问地址
- 前端调用 API 地址

## 十、全链路冒烟验证

### 后端

- `https://api.example.com/healthz`
- `https://api.example.com/api/docs`
- 导出接口可用

### 管理端

- 登录
- 页面装修
- 页面发布
- 导出客户端

### H5 客户端

- 首页加载
- 商品浏览
- 登录
- 加购
- 下单
- 支付
- 订单查询
- 售后申请
- 客服消息

## 十一、上线后立即检查

- Docker 容器都正常
- Nginx 配置已加载
- 证书正常
- 导出客户端可构建
- 自动续期正常
- 日志目录可查看
- 运维账号已交接

## 十二、交接与归档

上线完成后必须补齐：

- 运维交接文档
- 上线核对表
- 服务器账号说明
- 域名与证书信息
- 回调地址与第三方平台信息

建议使用：

- [go-live-checklist-template.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/go-live-checklist-template.md)
- [ops-handover-template.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/ops-handover-template.md)
