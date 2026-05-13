# 完整生产发布命令手册

本文档汇总生产环境中最常用的发布、更新、校验、回滚命令。

适用对象：

- 运维
- 后端负责人
- 上线值班人员

## 一、目录约定

项目目录：

```bash
/srv/youzan-backend
```

部署目录：

```bash
/srv/youzan-backend/deploy/production
```

## 二、首次部署命令

### 1. 拉代码

```bash
cd /srv
git clone <仓库地址> youzan-backend
cd /srv/youzan-backend
```

### 2. 初始化配置

```bash
cd /srv/youzan-backend/deploy/production
cp .env.example .env
cp backend.env.example backend.env
cp ../../deploy/production/admin.env.example ../../frontend/admin/.env.production
```

### 3. 启动后端容器

```bash
cd /srv/youzan-backend/deploy/production
docker compose -f docker-compose.prod.yml up -d --build
```

### 4. 初始化对象存储桶

```bash
docker compose -f docker-compose.prod.yml --profile tools run --rm minio-init
```

### 5. 执行数据库迁移

```bash
docker compose -f docker-compose.prod.yml --profile tools run --rm migrate
```

## 三、日常发布命令

### 1. 更新代码

```bash
cd /srv/youzan-backend
git pull
```

### 2. 重建后端容器

```bash
cd /srv/youzan-backend/deploy/production
docker compose -f docker-compose.prod.yml up -d --build
```

### 3. 执行迁移

```bash
docker compose -f docker-compose.prod.yml --profile tools run --rm migrate
```

### 4. 查看运行状态

```bash
docker compose -f docker-compose.prod.yml ps
```

## 四、管理端发布命令

### 1. 构建

```bash
cd /srv/youzan-backend/frontend/admin
npm install
npm run build
```

### 2. 发布到静态目录

```bash
sudo rsync -av --delete dist/ /var/www/youzan-admin/
```

## 五、H5 发布命令

### 1. 进入导出后的客户端目录

```bash
cd /path/to/exported-client
```

### 2. 构建 H5

```bash
npm install
npm run build:h5
```

### 3. 发布到静态目录

```bash
sudo rsync -av --delete dist/build/h5/ /var/www/youzan-storefront/
```

## 六、Nginx 命令

### 校验配置

```bash
sudo nginx -t
```

### 重载配置

```bash
sudo systemctl reload nginx
```

### 重启 Nginx

```bash
sudo systemctl restart nginx
```

### 查看状态

```bash
sudo systemctl status nginx
```

## 七、证书命令

### 申请证书

```bash
sudo certbot --nginx -d api.example.com
sudo certbot --nginx -d admin.example.com
sudo certbot --nginx -d m.example.com
```

### 模拟续期

```bash
sudo certbot renew --dry-run
```

### 查看定时器

```bash
systemctl list-timers | grep certbot
```

## 八、Docker 运维命令

### 查看全部日志

```bash
cd /srv/youzan-backend/deploy/production
docker compose -f docker-compose.prod.yml logs -f
```

### 查看 API 日志

```bash
docker compose -f docker-compose.prod.yml logs -f api
```

### 查看 Worker 日志

```bash
docker compose -f docker-compose.prod.yml logs -f celery-worker
```

### 查看 Beat 日志

```bash
docker compose -f docker-compose.prod.yml logs -f celery-beat
```

### 查看数据库状态

```bash
docker compose -f docker-compose.prod.yml logs -f postgres
```

### 查看 MinIO 状态

```bash
docker compose -f docker-compose.prod.yml logs -f minio
```

### 进入 API 容器

```bash
docker compose -f docker-compose.prod.yml exec api bash
```

### 停止服务

```bash
docker compose -f docker-compose.prod.yml down
```

### 启动服务

```bash
docker compose -f docker-compose.prod.yml up -d
```

## 九、健康检查命令

### API

```bash
curl -I https://api.example.com/healthz
```

### 管理端

```bash
curl -I https://admin.example.com
```

### H5

```bash
curl -I https://m.example.com
```

## 十、回滚命令

### 1. 回滚代码

```bash
cd /srv/youzan-backend
git log --oneline -n 10
git checkout <旧版本commit或tag>
```

### 2. 重建容器

```bash
cd /srv/youzan-backend/deploy/production
docker compose -f docker-compose.prod.yml up -d --build
```

### 3. 回滚管理端静态资源

```bash
sudo rsync -av --delete /backup/youzan-admin/ /var/www/youzan-admin/
```

### 4. 回滚 H5 静态资源

```bash
sudo rsync -av --delete /backup/youzan-storefront/ /var/www/youzan-storefront/
```

## 十一、排障辅助命令

### 查看端口监听

```bash
ss -lntp | grep -E "80|443|8000|5050|9000|9001"
```

### 查看域名解析

```bash
nslookup api.example.com
nslookup admin.example.com
nslookup m.example.com
```

### 查看 HTTPS 证书

```bash
openssl s_client -connect api.example.com:443 -servername api.example.com
```

## 十二、关联文档

- [server-first-go-live-playbook.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/server-first-go-live-playbook.md)
- [go-live-checklist-template.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/go-live-checklist-template.md)
- [production-env-final-example.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/production-env-final-example.md)
