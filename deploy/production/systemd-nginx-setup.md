# systemd + Nginx 安装启用步骤

本文档说明如何在 Linux 服务器上使用 `systemd + Nginx` 部署当前项目的后端、管理端与客户端 H5。

## 一、准备目录

推荐目录：

- 后端代码：`/srv/youzan-backend`
- 后端虚拟环境：`/srv/youzan-backend/.venv`
- 管理端静态资源：`/var/www/youzan-admin`
- 客户端 H5 静态资源：`/var/www/youzan-storefront`

执行：

```bash
sudo mkdir -p /srv/youzan-backend
sudo mkdir -p /var/www/youzan-admin
sudo mkdir -p /var/www/youzan-storefront
sudo chown -R $USER:$USER /srv/youzan-backend
sudo chown -R $USER:$USER /var/www/youzan-admin
sudo chown -R $USER:$USER /var/www/youzan-storefront
```

## 二、安装系统依赖

以 Ubuntu/Debian 为例：

```bash
sudo apt update
sudo apt install -y nginx python3 python3-venv python3-pip rsync
sudo apt install -y redis-server postgresql postgresql-contrib
```

如对象存储使用外部 MinIO/S3，可不在本机安装。

## 三、准备后端环境变量

1. 复制模板：

```bash
cp deploy/production/backend.env.example /srv/youzan-backend/.env
```

2. 修改以下关键项：

- `APP_CORS_ORIGINS`
- `EXPORT_CLIENT_API_BASE_URL`
- `DATABASE_URL`
- `REDIS_URL`
- `JWT_SECRET_KEY`
- `JWT_REFRESH_SECRET_KEY`
- `WECHAT_PAY_*`
- `ALIPAY_*`
- `MINIO_*`

## 四、准备管理端构建变量

```bash
cp deploy/production/admin.env.example frontend/admin/.env.production
```

修改：

- `VITE_API_BASE_URL=https://api.your-domain.com/api`

## 五、安装并启用 systemd 服务

### 1. 复制服务文件

```bash
sudo cp deploy/production/systemd/youzan-api.service /etc/systemd/system/
sudo cp deploy/production/systemd/youzan-celery-worker.service /etc/systemd/system/
sudo cp deploy/production/systemd/youzan-celery-beat.service /etc/systemd/system/
```

### 2. 按实际路径修改服务文件

重点检查：

- `User`
- `Group`
- `WorkingDirectory`
- `EnvironmentFile`
- `ExecStart`

### 3. 重新加载并启用

```bash
sudo systemctl daemon-reload
sudo systemctl enable youzan-api.service
sudo systemctl enable youzan-celery-worker.service
sudo systemctl enable youzan-celery-beat.service
```

### 4. 启动服务

```bash
sudo systemctl start youzan-api.service
sudo systemctl start youzan-celery-worker.service
sudo systemctl start youzan-celery-beat.service
```

### 5. 查看状态

```bash
sudo systemctl status youzan-api.service
sudo systemctl status youzan-celery-worker.service
sudo systemctl status youzan-celery-beat.service
```

### 6. 查看日志

```bash
sudo journalctl -u youzan-api.service -f
sudo journalctl -u youzan-celery-worker.service -f
sudo journalctl -u youzan-celery-beat.service -f
```

## 六、安装并启用 Nginx 配置

### 1. 复制配置文件

```bash
sudo cp deploy/production/nginx/api.conf /etc/nginx/sites-available/api.conf
sudo cp deploy/production/nginx/admin.conf /etc/nginx/sites-available/admin.conf
sudo cp deploy/production/nginx/storefront-h5.conf /etc/nginx/sites-available/storefront-h5.conf
```

### 2. 修改域名与目录

分别修改：

- `api.conf` 中的 `server_name api.example.com`
- `admin.conf` 中的 `server_name admin.example.com`
- `storefront-h5.conf` 中的 `server_name m.example.com`
- 管理端根目录：`/var/www/youzan-admin`
- 客户端 H5 根目录：`/var/www/youzan-storefront`

### 3. 建立软链接

```bash
sudo ln -sf /etc/nginx/sites-available/api.conf /etc/nginx/sites-enabled/api.conf
sudo ln -sf /etc/nginx/sites-available/admin.conf /etc/nginx/sites-enabled/admin.conf
sudo ln -sf /etc/nginx/sites-available/storefront-h5.conf /etc/nginx/sites-enabled/storefront-h5.conf
```

### 4. 校验并重载

```bash
sudo nginx -t
sudo systemctl enable nginx
sudo systemctl restart nginx
```

## 七、部署后端代码

```bash
rsync -av --delete --exclude ".git" --exclude "node_modules" --exclude "dist" ./ /srv/youzan-backend/
cd /srv/youzan-backend
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
alembic upgrade head
sudo systemctl restart youzan-api.service
sudo systemctl restart youzan-celery-worker.service
sudo systemctl restart youzan-celery-beat.service
```

## 八、部署管理端

```bash
cd frontend/admin
npm install
npm run build
rsync -av --delete dist/ /var/www/youzan-admin/
```

## 九、部署客户端 H5

客户端 H5 使用管理端导出的 zip：

1. 在管理端 `/publish` 导出客户端 zip
2. 解压后进入项目目录
3. 执行：

```bash
npm install
npm run build:h5
rsync -av --delete dist/build/h5/ /var/www/youzan-storefront/
```

## 十、HTTPS 建议

建议用 Certbot 或云厂商证书接入 HTTPS：

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx
```

## 十一、推荐上线顺序

1. 安装系统依赖
2. 配好数据库、Redis、对象存储
3. 配置后端 `.env`
4. 启用 systemd 后端服务
5. 启用 Nginx
6. 构建并部署管理端
7. 导出并部署客户端 H5
8. 做整链路冒烟测试
