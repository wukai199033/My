# 全部域名一次性启用 HTTPS 操作手册

本文档用于把以下站点一次性切换到 HTTPS：

- `api.example.com`
- `admin.example.com`
- `m.example.com`
- `pgadmin.internal.example.com`
- `minio-console.internal.example.com`

说明：

- 公网站点建议直接启用 HTTPS
- 内网站点建议根据实际情况选择：
  - 内网证书
  - VPN 网关证书
  - 或继续只走 SSH 隧道

## 一、上线前准备

先确认：

- 域名全部已经解析正确
- Nginx 已安装并可正常重载
- Docker 服务已运行
- 站点 HTTP 版先可访问
- 公网站点证书来源已确定

公网域名建议：

- `api.example.com`
- `admin.example.com`
- `m.example.com`

内网域名建议：

- `pgadmin.internal.example.com`
- `minio-console.internal.example.com`

## 二、建议切换顺序

推荐按这个顺序进行：

1. 申请公网域名证书
2. 启用 `api` HTTPS
3. 启用 `admin` HTTPS
4. 启用 `H5` HTTPS
5. 验证业务接口和 WebSocket
6. 再决定 `pgadmin` 与 `minio console` 是否走 HTTPS 内网域名

## 三、准备证书

### 公网站点

参考：

- [certbot-renewal-guide.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/certbot-renewal-guide.md)

建议先拿到这些证书：

- `api.example.com`
- `admin.example.com`
- `m.example.com`

### 内网站点

如果内网域名可签发证书，可准备：

- `pgadmin.internal.example.com`
- `minio-console.internal.example.com`

如果不能签发，建议：

- 不启用这两个站点的公网/内网域名暴露
- 仅保留 SSH 隧道访问

## 四、替换 HTTPS 配置中的占位值

使用这些配置：

- [api.https.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/api.https.conf)
- [admin.https.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/admin.https.conf)
- [storefront-h5.https.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/storefront-h5.https.conf)
- [pgadmin.vpn.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/pgadmin.vpn.conf)
- [minio-console.vpn.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/minio-console.vpn.conf)

必须替换：

- 域名
- 证书路径
- VPN 网段
- `htpasswd` 文件路径

## 五、推荐分步启用

### 1. 先启用 API HTTPS

```bash
sudo cp deploy/production/nginx/api.https.conf /etc/nginx/sites-available/api.https.conf
sudo ln -s /etc/nginx/sites-available/api.https.conf /etc/nginx/sites-enabled/api.https.conf
sudo nginx -t
sudo systemctl reload nginx
```

验证：

- `https://api.example.com/healthz`
- `https://api.example.com/api/docs`

### 2. 启用管理端 HTTPS

```bash
sudo cp deploy/production/nginx/admin.https.conf /etc/nginx/sites-available/admin.https.conf
sudo ln -s /etc/nginx/sites-available/admin.https.conf /etc/nginx/sites-enabled/admin.https.conf
sudo nginx -t
sudo systemctl reload nginx
```

验证：

- `https://admin.example.com`
- 登录是否正常

### 3. 启用 H5 HTTPS

```bash
sudo cp deploy/production/nginx/storefront-h5.https.conf /etc/nginx/sites-available/storefront-h5.https.conf
sudo ln -s /etc/nginx/sites-available/storefront-h5.https.conf /etc/nginx/sites-enabled/storefront-h5.https.conf
sudo nginx -t
sudo systemctl reload nginx
```

验证：

- `https://m.example.com`
- 页面加载
- `/api/` 请求
- `/ws/` 请求

### 4. 启用 pgAdmin 严格版

仅当你真的需要内网域名访问时：

```bash
sudo cp deploy/production/nginx/pgadmin.vpn.conf /etc/nginx/sites-available/pgadmin.vpn.conf
sudo ln -s /etc/nginx/sites-available/pgadmin.vpn.conf /etc/nginx/sites-enabled/pgadmin.vpn.conf
sudo nginx -t
sudo systemctl reload nginx
```

### 5. 启用 MinIO Console 严格版

```bash
sudo cp deploy/production/nginx/minio-console.vpn.conf /etc/nginx/sites-available/minio-console.vpn.conf
sudo ln -s /etc/nginx/sites-available/minio-console.vpn.conf /etc/nginx/sites-enabled/minio-console.vpn.conf
sudo nginx -t
sudo systemctl reload nginx
```

## 六、统一冒烟检查

### API

- `https://api.example.com/healthz`
- `https://api.example.com/api/docs`
- 登录、下单、支付、售后接口可访问

### 管理端

- `https://admin.example.com`
- 登录、装修、发布导出正常

### H5

- `https://m.example.com`
- 首页加载
- 商品浏览
- 登录
- 加购
- 下单
- WebSocket / 客服链路

### 运维站点

- `https://pgadmin.internal.example.com`
- `https://minio-console.internal.example.com`

并验证：

- 非 VPN 地址不可访问
- 未输入 Basic Auth 不可访问

## 七、回滚策略

如果某个 HTTPS 站点配置异常：

1. 先移除对应 `sites-enabled` 链接
2. 保留原 HTTP 配置
3. `nginx -t`
4. `systemctl reload nginx`

示例：

```bash
sudo rm -f /etc/nginx/sites-enabled/api.https.conf
sudo nginx -t
sudo systemctl reload nginx
```

## 八、推荐最终状态

推荐最后保持：

- `api.example.com`：HTTPS
- `admin.example.com`：HTTPS
- `m.example.com`：HTTPS
- `pgadmin.internal.example.com`：VPN + Basic Auth + HTTPS
- `minio-console.internal.example.com`：VPN + Basic Auth + HTTPS

如果安全要求更高：

- `pgadmin` 仅 SSH 隧道
- `minio console` 仅 SSH 隧道

## 九、关联文档

- [nginx-ssl-fullstack.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx-ssl-fullstack.md)
- [certbot-renewal-guide.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/certbot-renewal-guide.md)
- [pgadmin-minio-access.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/pgadmin-minio-access.md)
