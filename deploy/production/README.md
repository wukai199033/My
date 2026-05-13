# 生产部署配套文件

本目录提供后端、管理端、客户端 H5 的生产部署样板文件。

## 目录说明

- `backend.env.example`
  - FastAPI 后端生产环境变量模板
- `.env.example`
  - Docker Compose 插值变量模板，用于数据库、MinIO、pgAdmin 与端口等部署变量
- `.env`
  - 本地或服务器实际使用的 Compose 变量文件，默认已被忽略
- `admin.env.example`
  - 管理端构建环境变量模板
- `backend.env`
  - 本地或服务器实际使用的后端应用环境文件，默认已被忽略
- `systemd/`
  - 后端 API、Celery Worker、Celery Beat 服务文件
- `nginx/`
  - `api.xxx.com`、`admin.xxx.com`、`m.xxx.com` 以及内网运维域名的 Nginx 配置模板
- `docker-compose.prod.yml`
  - 后端、PostgreSQL、Redis、MinIO 的生产编排示例
- `pgadmin-minio-access.md`
  - pgAdmin 与 MinIO Console 的内网访问、SSH 隧道与安全建议
- `nginx-fullstack-summary.md`
  - API、管理端、H5、pgAdmin、MinIO Console 的完整 Nginx 汇总说明
- `nginx-ssl-fullstack.md`
  - API、管理端、H5、pgAdmin、MinIO Console 的 HTTPS 与严格版 Nginx 汇总说明
- `certbot-renewal-guide.md`
  - Certbot 申请、自动续期与 Nginx 重载说明
- `https-enable-all-domains.md`
  - 全部域名一次性启用 HTTPS 的执行手册
- `panel-nginx-deployment.md`
  - 宝塔、1Panel 与面板化 Nginx 部署落地说明
- `server-first-go-live-playbook.md`
  - 服务器首次上线从 0 到 1 的完整执行清单
- `go-live-checklist-template.md`
  - 域名、证书、Nginx、Docker、数据库、回调地址等上线核对表
- `ops-handover-template.md`
  - 标准化运维交接文档模板
- `production-env-final-example.md`
  - 生产环境 `.env`、`backend.env`、管理端 `.env.production` 最终填写示例
- `third-party-platforms-matrix.md`
  - 第三方平台参数、域名、证书、负责人统一记录表
- `payment-miniprogram-storage-delivery-checklist.md`
  - 支付、小程序、对象存储、回调地址最终交付清单
- `production-release-commands.md`
  - 生产环境首次部署、日常发布、回滚、校验命令手册
- `incident-response-handbook.md`
  - 生产故障应急处理、止血、排查与回滚手册
- `INDEX.md`
  - `deploy/production` 全部部署文档的总目录导航
- `deployment-delivery-overview.md`
  - 面向客户、老板与项目负责人的部署交付总说明

## 推荐使用方式

1. 复制 `.env.example` 为 `deploy/production/.env`
2. 复制 `backend.env.example` 为 `deploy/production/backend.env`
3. 复制 `admin.env.example` 为管理端构建时使用的 `.env.production`
4. 按实际路径修改 `systemd/*.service`
5. 按实际域名修改 `nginx/*.conf`
6. 如需容器化部署后端，参考 `docker-compose.prod.yml`
7. 首次启动后执行 `minio-init` 和 `migrate`

## 客户端 H5 说明

- 客户端 H5 来自管理端导出的 UniApp zip
- 导出包默认以内置 `src/config/api.js` 为准
- 如需切换 API 地址，直接修改导出包中的 `src/config/api.js`

## 上线前检查

- 后端域名和回调地址全部改为生产地址
- `APP_CORS_ORIGINS` 包含管理端和客户端域名
- `EXPORT_CLIENT_API_BASE_URL` 指向生产 API 地址
- 支付密钥、JWT 密钥、数据库密码全部替换
- `deploy/production/.env` 与 `deploy/production/backend.env` 中的数据库、MinIO 凭据保持一致
- `api`、`pgadmin`、`minio` 端口默认仅绑定 `127.0.0.1`，需要配合 Nginx 反向代理使用
