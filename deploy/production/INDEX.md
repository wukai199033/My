# 部署文档总目录

本文档用于统一索引 `deploy/production` 下的全部部署、运维、交付文档。

适用对象：

- 开发
- 运维
- 上线负责人
- 交付负责人

## 一、快速入口

如果你只想快速找到最常用文档，优先看：

- 首次上线执行：[server-first-go-live-playbook.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/server-first-go-live-playbook.md)
- 上线核对表：[go-live-checklist-template.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/go-live-checklist-template.md)
- 生产命令手册：[production-release-commands.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/production-release-commands.md)
- 故障应急手册：[incident-response-handbook.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/incident-response-handbook.md)
- 运维交接模板：[ops-handover-template.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/ops-handover-template.md)

## 二、部署与运行

- Docker 部署教程：[docker-deployment.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/docker-deployment.md)
- 生产编排文件：[docker-compose.prod.yml](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/docker-compose.prod.yml)
- 生产命令手册：[production-release-commands.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/production-release-commands.md)
- `systemd + Nginx` 安装说明：[systemd-nginx-setup.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/systemd-nginx-setup.md)
- 发布脚本：[deploy.sh](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/deploy.sh)

## 三、环境变量与配置

- Compose 变量模板：[.env.example](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/.env.example)
- Compose 实际变量文件：[.env](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/.env)
- 后端环境模板：[backend.env.example](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/backend.env.example)
- 后端实际环境文件：[backend.env](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/backend.env)
- 管理端环境模板：[admin.env.example](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/admin.env.example)
- 最终填写示例：[production-env-final-example.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/production-env-final-example.md)

## 四、Nginx 与 HTTPS

- Nginx 汇总说明：[nginx-fullstack-summary.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx-fullstack-summary.md)
- Nginx HTTPS 汇总：[nginx-ssl-fullstack.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx-ssl-fullstack.md)
- 全域名启用 HTTPS：[https-enable-all-domains.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/https-enable-all-domains.md)
- Certbot 教程：[certbot-renewal-guide.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/certbot-renewal-guide.md)
- 面板化 Nginx 部署：[panel-nginx-deployment.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/panel-nginx-deployment.md)

## 五、核心站点配置

- API HTTP：[api.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/api.conf)
- API HTTPS：[api.https.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/api.https.conf)
- 管理端 HTTP：[admin.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/admin.conf)
- 管理端 HTTPS：[admin.https.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/admin.https.conf)
- H5 HTTP：[storefront-h5.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/storefront-h5.conf)
- H5 HTTPS：[storefront-h5.https.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/storefront-h5.https.conf)

## 六、内网运维入口

- pgAdmin 访问说明：[pgadmin-minio-access.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/pgadmin-minio-access.md)
- pgAdmin 基础版：[pgadmin.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/pgadmin.conf)
- pgAdmin 严格版：[pgadmin.vpn.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/pgadmin.vpn.conf)
- MinIO Console 基础版：[minio-console.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/minio-console.conf)
- MinIO Console 严格版：[minio-console.vpn.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/minio-console.vpn.conf)

## 七、上线与交付

- 首次上线执行清单：[server-first-go-live-playbook.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/server-first-go-live-playbook.md)
- 上线核对表：[go-live-checklist-template.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/go-live-checklist-template.md)
- 支付/小程序/存储交付清单：[payment-miniprogram-storage-delivery-checklist.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/payment-miniprogram-storage-delivery-checklist.md)
- 第三方平台总表：[third-party-platforms-matrix.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/third-party-platforms-matrix.md)
- 运维交接模板：[ops-handover-template.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/ops-handover-template.md)

## 八、故障处理与回滚

- 故障应急手册：[incident-response-handbook.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/incident-response-handbook.md)
- 生产命令手册：[production-release-commands.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/production-release-commands.md)

## 九、推荐阅读顺序

- 开发/运维首次接手：
  - `INDEX.md`
  - `server-first-go-live-playbook.md`
  - `production-env-final-example.md`
- 实际上线执行：
  - `production-release-commands.md`
  - `go-live-checklist-template.md`
- 对外交付/交接：
  - `third-party-platforms-matrix.md`
  - `payment-miniprogram-storage-delivery-checklist.md`
  - `ops-handover-template.md`
- 故障处理：
  - `incident-response-handbook.md`

## 十、补充说明

- `deploy/production/.env` 与 `deploy/production/backend.env` 默认已被 Git 忽略
- 运维站点推荐仅内网、VPN 或 SSH 隧道访问
- 公网站点推荐全部启用 HTTPS
