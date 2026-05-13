# 后端、管理端、客户端部署方案

## 整体架构

- 推荐拆成 3 个独立部署单元：`FastAPI 后端`、`React 管理端`、`UniApp 客户端`
- 推荐域名：
  - 后端 API：`https://api.xxx.com`
  - 管理端：`https://admin.xxx.com`
  - 客户端 H5：`https://m.xxx.com`
- 推荐部署顺序：
  - 先部署后端 API
  - 再部署管理端
  - 最后从管理端导出客户端并部署 H5/小程序
- 推荐原则：
  - 后端作为唯一业务中心
  - 管理端只调用后端 API
  - 客户端导出包内置 `API_BASE_URL`，不依赖管理端域名

## 一、后端部署方案

### 运行方式

- 使用 `uvicorn` 或 `gunicorn + uvicorn workers`
- 推荐用 `systemd`、`supervisor` 或 Docker 管理进程

### 依赖服务

- MySQL 或 PostgreSQL
- Redis
- 对象存储或本地存储目录
- 可选：Celery Worker / Beat

### 部署目录建议

- 代码：`/srv/youzan-backend`
- 虚拟环境：`/srv/youzan-backend/.venv`
- 上传目录：`/srv/youzan-backend/.storage`
- 日志目录：`/var/log/youzan-backend`

### 环境变量重点

- `APP_ENV=production`
- `APP_HOST=0.0.0.0`
- `APP_PORT=8000`
- `DATABASE_URL=...`
- `REDIS_URL=...`
- `JWT_SECRET_KEY=...`
- `JWT_REFRESH_SECRET_KEY=...`
- `APP_CORS_ORIGINS=https://admin.xxx.com,https://m.xxx.com`
- `EXPORT_CLIENT_API_BASE_URL=https://api.xxx.com/api`
- `EXPORT_CLIENT_TEMPLATE_DIR=frontend/storefront`

### 发布步骤

- 拉取代码
- 安装 Python 依赖
- 配置 `.env`
- 执行数据库迁移
- 启动 API 服务
- 启动 Celery Worker/Beat（如果启用异步任务）

### 启动示例

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 生产启动示例

```bash
gunicorn app.main:app -k uvicorn.workers.UvicornWorker -w 4 -b 0.0.0.0:8000
```

### Nginx 反向代理示例

```nginx
server {
  listen 80;
  server_name api.xxx.com;

  client_max_body_size 50m;

  location / {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
  }

  location /ws/ {
    proxy_pass http://127.0.0.1:8000;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $host;
  }
}
```

### 后端验收项

- `https://api.xxx.com/api/docs` 可打开
- 管理端能正常登录
- 客户端商品、下单、支付、售后、客服接口可通
- `/api/export/client/config` 能返回正确 API 地址
- `/api/export/client` 能正常导出 zip

## 二、管理端部署方案

### 构建方式

- 项目目录：`frontend/admin`
- 输出为纯静态资源，推荐 Nginx 托管

### 环境变量

- `VITE_API_BASE_URL=https://api.xxx.com/api`

### 构建步骤

```bash
cd frontend/admin
npm install
npm run build
```

### 构建产物

- `frontend/admin/dist`

### 部署目录建议

- `/var/www/youzan-admin`

### Nginx 配置示例

```nginx
server {
  listen 80;
  server_name admin.xxx.com;

  root /var/www/youzan-admin;
  index index.html;

  location / {
    try_files $uri $uri/ /index.html;
  }
}
```

### 管理端验收项

- 能访问登录页
- 登录后数据看板、页面装修、模板管理可用
- 新增的 `/publish` 页面可访问
- `/publish` 中能看到已发布页面列表
- 点击“导出客户端”后能下载 zip

## 三、客户端部署方案

### 客户端来源

- 运营在管理端 `/publish` 选择已发布页面后导出 UniApp 客户端 zip
- zip 中已自动注入：
  - `src/config/api.js`
  - `src/config/schemas.js`
  - `src/config/pagePayloads.js`
  - `README_DEPLOY.md`

### H5 部署

- 解压导出包
- 进入客户端根目录执行：

```bash
npm install
npm run build:h5
```

### H5 构建产物

- `dist/build/h5`

### H5 部署目录建议

- `/var/www/youzan-storefront`

### H5 Nginx 示例

```nginx
server {
  listen 80;
  server_name m.xxx.com;

  root /var/www/youzan-storefront;
  index index.html;

  location / {
    try_files $uri $uri/ /index.html;
  }

  location /api/ {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
  }

  location /ws/ {
    proxy_pass http://127.0.0.1:8000;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
  }
}
```

### 小程序部署

- 用 HBuilderX 打开导出包
- 发行到微信小程序
- 在微信后台配置合法域名：
  - `https://api.xxx.com`

### 客户端验收项

- 首页、分类页、活动页能直接显示导出时固化的装修内容
- 商品详情、登录、加购、下单、支付、订单、售后、客服正常
- 不存在对管理端域名的引用
- 接口全部指向 `src/config/api.js` 中的后端地址

## 四、推荐生产拓扑

### 单机版

- Nginx
- FastAPI
- MySQL/PostgreSQL
- Redis
- 管理端静态资源
- 客户端 H5 静态资源

### 标准版

- Nginx/SLB
- 1 台 API 应用服务器
- 1 台 Worker 服务器
- 1 台数据库
- 1 台 Redis
- OSS/MinIO 对象存储

### 高可用版

- API 多实例
- Redis 高可用
- 数据库主从
- 静态资源接 CDN

## 五、配置建议

### 跨域

- 开放管理端和客户端 H5 域名到后端 `CORS`

### HTTPS

- 三个域名都建议启用 HTTPS
- 小程序、支付、登录回调必须优先使用 HTTPS

### 导出能力

- 后端务必配置 `EXPORT_CLIENT_API_BASE_URL`
- 建议固定为生产 API 域名，而不是内网地址

### 上传与静态资源

- 建议商品图、评论图、售后图走对象存储/CDN

### 日志与监控

- API 访问日志
- 错误日志
- 导出客户端操作日志
- 支付回调、售后、客服消息链路日志

## 六、上线顺序

1. 部署数据库、Redis、对象存储
2. 部署并验证 FastAPI 后端
3. 部署管理端并验证登录、装修、发布
4. 在管理端发布页面
5. 在 `/publish` 导出客户端 zip
6. 部署客户端 H5 或发布小程序
7. 做冒烟测试：
   - 首页加载
   - 商品浏览
   - 登录
   - 加购
   - 下单
   - 支付
   - 订单查询
   - 售后申请
   - 客服发送消息

## 七、最小上线清单

- 后端 `.env` 已配置生产数据库、Redis、JWT、支付、导出 API 地址
- 管理端 `VITE_API_BASE_URL` 已指向生产后端
- 客户端导出包内 `src/config/api.js` 已指向生产后端
- Nginx 已配置 `/api` 和 `/ws`
- 后端 CORS 已放行 `admin.xxx.com`、`m.xxx.com`
- 导出 zip 已验证可 `npm install && npm run build:h5`

## 八、建议方案

- 后端：`Linux + systemd/gunicorn + Nginx + MySQL/PostgreSQL + Redis`
- 管理端：`Nginx 托管 React dist`
- 客户端 H5：`管理端导出 zip 后，Nginx 托管 dist/build/h5`
- 客户端小程序：`管理端导出 zip 后，HBuilderX 发布`

## 九、可继续补充的交付物

如果需要，可继续补充以下文件：

- 生产环境 `.env` 模板
- `systemd` 服务文件
- 后端 / 管理端 / 客户端三套 Nginx 配置
