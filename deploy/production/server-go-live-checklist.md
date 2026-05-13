# 服务器上线检查清单

## 一、基础资源

- 服务器已创建并可 SSH 登录
- 系统时间、时区已校准
- 域名解析已指向目标服务器或负载均衡
- 已开放 80/443 端口
- 防火墙与安全组规则已配置

## 二、后端环境

- Python 已安装
- 虚拟环境已创建
- PostgreSQL / MySQL 可连接
- Redis 可连接
- 对象存储可连接
- `.env` 已放置到生产路径
- `DATABASE_URL` 正确
- `REDIS_URL` 正确
- `APP_CORS_ORIGINS` 包含管理端和客户端域名
- `EXPORT_CLIENT_API_BASE_URL` 已指向生产 API

## 三、安全与密钥

- `JWT_SECRET_KEY` 已替换为强密钥
- `JWT_REFRESH_SECRET_KEY` 已替换为强密钥
- 支付密钥与证书文件已替换真实值
- 生产数据库密码不使用默认值
- Redis 未暴露公网或已设置访问控制
- 对象存储访问密钥不使用默认值

## 四、数据库与迁移

- 已备份数据库
- 已执行 `alembic upgrade head`
- 初始化数据脚本已按需执行
- 核心表结构与最新版本一致

## 五、后端服务

- `youzan-api.service` 已启用
- `youzan-celery-worker.service` 已启用
- `youzan-celery-beat.service` 已启用
- `systemctl status` 显示服务正常
- `journalctl` 无持续报错
- `https://api.xxx.com/api/docs` 可访问
- WebSocket 路径 `/ws/` 可转发

## 六、管理端

- `frontend/admin` 已成功构建
- 静态资源已同步到 `/var/www/youzan-admin`
- `VITE_API_BASE_URL` 已指向生产 API
- `https://admin.xxx.com` 可访问
- 登录功能正常
- 页面装修、模板管理、发布导出页面可访问

## 七、客户端 H5

- 已从管理端 `/publish` 导出客户端 zip
- 解压后已执行 `npm install`
- 已执行 `npm run build:h5`
- H5 产物已同步到 `/var/www/youzan-storefront`
- `src/config/api.js` 指向生产 API
- `https://m.xxx.com` 可访问
- 页面装修内容可正常显示

## 八、Nginx

- `api.conf` 已配置正确域名
- `admin.conf` 已配置正确域名和静态目录
- `storefront-h5.conf` 已配置正确域名和静态目录
- `nginx -t` 校验通过
- `systemctl restart nginx` 成功
- API、管理端、客户端都可通过域名访问

## 九、HTTPS

- API 域名已启用 HTTPS
- 管理端域名已启用 HTTPS
- 客户端域名已启用 HTTPS
- 支付回调使用 HTTPS
- 小程序合法域名已配置 HTTPS 地址

## 十、业务冒烟测试

- 首页加载正常
- 分类页加载正常
- 活动页加载正常
- 登录正常
- 商品浏览正常
- 加购正常
- 下单正常
- 支付回调正常或模拟支付正常
- 订单列表与订单详情正常
- 售后申请正常
- 客服消息发送正常
- 管理端导出客户端 zip 正常

## 十一、运维与监控

- API 访问日志可查看
- 错误日志可查看
- Nginx 日志可查看
- 数据库备份策略已设置
- Redis 持久化策略已设置
- 对象存储生命周期策略已设置
- 异常告警通道已配置

## 十二、上线前最终确认

- 域名已切换到生产环境
- 所有默认账号密码已替换
- 关键功能已回归验证
- 已准备回滚方案
- 已通知业务与运营上线窗口
