# 上线核对表

项目名称：

负责人：

计划上线时间：

实际上线时间：

服务器：

版本 / 分支 / Commit：

## 一、域名检查

- [ ] `api.example.com` 已解析到正确公网 IP
- [ ] `admin.example.com` 已解析到正确公网 IP
- [ ] `m.example.com` 已解析到正确公网 IP
- [ ] `pgadmin.internal.example.com` 已解析到正确地址
- [ ] `minio-console.internal.example.com` 已解析到正确地址

## 二、证书检查

- [ ] `api.example.com` HTTPS 证书已安装
- [ ] `admin.example.com` HTTPS 证书已安装
- [ ] `m.example.com` HTTPS 证书已安装
- [ ] 公网站点证书链完整
- [ ] 证书未过期
- [ ] `certbot renew --dry-run` 通过
- [ ] 自动续期已启用

## 三、Nginx 检查

- [ ] Nginx 配置已更新
- [ ] `nginx -t` 通过
- [ ] `systemctl reload nginx` 成功
- [ ] API 站点已启用正确配置
- [ ] 管理端站点已启用正确配置
- [ ] H5 站点已启用正确配置
- [ ] pgAdmin 站点访问控制已生效
- [ ] MinIO Console 站点访问控制已生效

## 四、Docker 检查

- [ ] `docker compose up -d --build` 成功
- [ ] `api` 容器正常
- [ ] `celery-worker` 容器正常
- [ ] `celery-beat` 容器正常
- [ ] `postgres` 容器正常
- [ ] `redis` 容器正常
- [ ] `minio` 容器正常
- [ ] `pgadmin` 容器正常
- [ ] `minio-init` 已执行
- [ ] `migrate` 已执行

## 五、数据库检查

- [ ] 数据库连接正常
- [ ] Alembic 迁移已执行
- [ ] 核心表已存在
- [ ] 初始账号或基础数据已检查
- [ ] 数据库账号密码已记录到运维文档

## 六、配置检查

- [ ] `deploy/production/.env` 已填写真实值
- [ ] `deploy/production/backend.env` 已填写真实值
- [ ] `frontend/admin/.env.production` 已填写真实值
- [ ] `DATABASE_URL` 与容器数据库账号一致
- [ ] `MINIO_ACCESS_KEY` 与 `MINIO_ROOT_USER` 一致
- [ ] `MINIO_SECRET_KEY` 与 `MINIO_ROOT_PASSWORD` 一致
- [ ] `APP_CORS_ORIGINS` 已配置正确
- [ ] `EXPORT_CLIENT_API_BASE_URL` 已配置正确

## 七、回调地址检查

- [ ] 微信支付回调地址已配置
- [ ] 支付宝回调地址已配置
- [ ] 小程序服务器域名已配置
- [ ] 对象存储公网地址已配置
- [ ] 所有回调地址均为生产地址

## 八、管理端检查

- [ ] `https://admin.example.com` 可访问
- [ ] 管理员可登录
- [ ] 页面装修可打开
- [ ] 页面发布可使用
- [ ] 发布导出页可使用
- [ ] 导出客户端 zip 可下载

## 九、客户端 H5 检查

- [ ] `https://m.example.com` 可访问
- [ ] 首页正常
- [ ] 分类页正常
- [ ] 活动页正常
- [ ] 商品详情正常
- [ ] 登录正常
- [ ] 加购正常
- [ ] 下单正常
- [ ] 支付链路正常
- [ ] 订单列表正常
- [ ] 售后链路正常
- [ ] 客服链路正常

## 十、API 检查

- [ ] `https://api.example.com/healthz` 正常
- [ ] `https://api.example.com/api/docs` 正常
- [ ] 登录接口正常
- [ ] 商品接口正常
- [ ] 订单接口正常
- [ ] 支付接口正常
- [ ] 售后接口正常
- [ ] 导出接口正常

## 十一、运维安全检查

- [ ] pgAdmin 非 VPN 地址不可访问
- [ ] MinIO Console 非 VPN 地址不可访问
- [ ] Basic Auth 已启用
- [ ] SSH 密钥已配置
- [ ] 明文弱密码已替换
- [ ] `.env` 文件未提交到 Git

## 十二、日志与监控检查

- [ ] API 日志可查看
- [ ] Nginx 日志可查看
- [ ] Docker 日志可查看
- [ ] 支付回调日志可查看
- [ ] 异常报警链路已确认

## 十三、备份与回滚检查

- [ ] 数据库备份已完成
- [ ] 旧版静态资源已备份
- [ ] 旧版配置已备份
- [ ] 回滚步骤已准备
- [ ] 负责人知道回滚命令

## 十四、交接检查

- [ ] 运维交接文档已填写
- [ ] 域名信息已归档
- [ ] 证书信息已归档
- [ ] 第三方平台配置已归档
- [ ] 服务器账号与责任人已确认

## 十五、上线结论

- [ ] 允许上线
- [ ] 有风险，需补充处理后上线
- [ ] 暂缓上线

备注：
