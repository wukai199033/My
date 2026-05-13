# 故障应急处理手册

本文档用于生产环境故障时快速定位、止血、回滚和交接。

适用对象：

- 运维值班人员
- 后端负责人
- 上线值班人员
- 紧急故障处理负责人

## 一、故障分级建议

### P0

- API 全站不可用
- 支付不可用
- 下单不可用
- 管理端无法登录且无法恢复

### P1

- 部分核心接口异常
- H5 首页或商品页不可用
- 导出客户端功能不可用
- 回调异常导致业务中断

### P2

- 非核心功能异常
- 局部页面异常
- 内网运维入口异常

## 二、故障处理总原则

- 先止血，再定位
- 先恢复业务，再修根因
- 变更前先记录
- 回滚优先于现场盲改
- 故障期间所有操作要留痕

## 三、第一时间要做的事

### 1. 确认故障范围

- API 是否不可用
- 管理端是否不可用
- H5 是否不可用
- 支付是否异常
- 回调是否异常
- 对象存储是否异常

### 2. 检查基础服务

```bash
cd /srv/youzan-backend/deploy/production
docker compose -f docker-compose.prod.yml ps
sudo systemctl status nginx
```

### 3. 检查关键地址

```bash
curl -I https://api.example.com/healthz
curl -I https://admin.example.com
curl -I https://m.example.com
```

## 四、常见故障场景

### 1. API 无法访问

检查：

```bash
docker compose -f docker-compose.prod.yml logs -f api
docker compose -f docker-compose.prod.yml ps
sudo nginx -t
sudo systemctl status nginx
```

处理建议：

- 如果容器异常退出，先看日志
- 如果 Nginx 配置错误，先恢复到最近可用配置
- 如果是新版本导致，优先回滚代码并重建容器

### 2. 管理端白屏或 404

检查：

```bash
ls -la /var/www/youzan-admin
sudo nginx -t
```

处理建议：

- 重新同步 `dist/`
- 检查 `index.html` 是否存在
- 检查 `try_files` 是否正确

### 3. H5 页面打不开

检查：

```bash
ls -la /var/www/youzan-storefront
curl -I https://m.example.com
```

处理建议：

- 重新发布 H5 静态资源
- 检查 `/api/` 反代是否正确
- 检查导出客户端中的 API 地址是否正确

### 4. 支付失败

检查：

- 回调地址是否可达
- 微信支付配置是否正确
- 支付宝配置是否正确
- 支付密钥是否变更

命令与排查：

```bash
docker compose -f docker-compose.prod.yml logs -f api
```

处理建议：

- 回滚到最近可用支付配置
- 重新核对第三方平台参数
- 检查证书、私钥文件权限和路径

### 5. 数据库连接失败

检查：

```bash
docker compose -f docker-compose.prod.yml logs -f postgres
docker compose -f docker-compose.prod.yml exec api bash
```

处理建议：

- 核对 `DATABASE_URL`
- 核对容器健康状态
- 检查数据库磁盘是否满

### 6. MinIO 无法上传或访问

检查：

```bash
docker compose -f docker-compose.prod.yml logs -f minio
```

处理建议：

- 核对 `MINIO_PUBLIC_ENDPOINT`
- 核对 `MINIO_ACCESS_KEY` / `MINIO_SECRET_KEY`
- 重新执行 `minio-init`

### 7. WebSocket / 客服异常

检查：

- Nginx `/ws/` 是否配置
- API 是否正常
- H5 是否正确连接 `wss://` 或 `https://` 下的 `/ws/`

处理建议：

- 检查代理头与升级头
- 检查超时配置

## 五、标准止血动作

### 1. 回滚到上一版本

```bash
cd /srv/youzan-backend
git checkout <旧版本commit或tag>
cd /srv/youzan-backend/deploy/production
docker compose -f docker-compose.prod.yml up -d --build
```

### 2. 回滚静态资源

```bash
sudo rsync -av --delete /backup/youzan-admin/ /var/www/youzan-admin/
sudo rsync -av --delete /backup/youzan-storefront/ /var/www/youzan-storefront/
```

### 3. 恢复 Nginx 配置

```bash
sudo nginx -t
sudo systemctl reload nginx
```

## 六、故障记录模板

- 故障标题：
- 开始时间：
- 发现人：
- 影响范围：
- 当前等级：
- 临时止血动作：
- 根因：
- 恢复时间：
- 后续改进项：

## 七、必须保留的日志

- Docker 日志
- Nginx 访问日志
- Nginx 错误日志
- API 应用日志
- 支付回调日志
- 数据库异常日志

## 八、常用命令速查

### 查看容器

```bash
cd /srv/youzan-backend/deploy/production
docker compose -f docker-compose.prod.yml ps
```

### 查看 API 日志

```bash
docker compose -f docker-compose.prod.yml logs -f api
```

### 查看 Nginx 状态

```bash
sudo systemctl status nginx
```

### 校验 Nginx

```bash
sudo nginx -t
```

### 重新加载 Nginx

```bash
sudo systemctl reload nginx
```

### 查看证书续期状态

```bash
systemctl list-timers | grep certbot
sudo certbot renew --dry-run
```

## 九、故障后的复盘建议

- 补齐监控
- 补齐告警
- 补齐回滚预案
- 补齐上线核对表
- 把根因和解决方法写入交接文档

## 十、关联文档

- [production-release-commands.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/production-release-commands.md)
- [go-live-checklist-template.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/go-live-checklist-template.md)
- [ops-handover-template.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/ops-handover-template.md)
