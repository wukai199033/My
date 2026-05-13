# 宝塔 / 1Panel / Nginx 面板落地版配置

本文档用于面板化环境部署：

- 宝塔面板
- 1Panel
- 其他提供“站点配置 / 反向代理 / SSL / 额外 Nginx 配置”的 Nginx 面板

目标站点：

- `api.example.com`
- `admin.example.com`
- `m.example.com`
- `pgadmin.internal.example.com`
- `minio-console.internal.example.com`

## 一、适用前提

当前后端和运维容器默认只监听本机：

- API：`127.0.0.1:8000`
- pgAdmin：`127.0.0.1:5050`
- MinIO Console：`127.0.0.1:9001`

所以在面板里配置站点时：

- API 站点走反向代理
- 管理端/H5 走静态目录
- pgAdmin/MinIO Console 走反向代理

## 二、推荐面板建站方式

### 1. API 站点

- 站点域名：`api.example.com`
- 类型：纯反向代理站点
- 目标地址：`http://127.0.0.1:8000`

### 2. 管理端站点

- 站点域名：`admin.example.com`
- 类型：静态站点
- 根目录：`/var/www/youzan-admin`

### 3. H5 站点

- 站点域名：`m.example.com`
- 类型：静态站点
- 根目录：`/var/www/youzan-storefront`

### 4. pgAdmin 站点

- 站点域名：`pgadmin.internal.example.com`
- 类型：纯反向代理站点
- 目标地址：`http://127.0.0.1:5050`

### 5. MinIO Console 站点

- 站点域名：`minio-console.internal.example.com`
- 类型：纯反向代理站点
- 目标地址：`http://127.0.0.1:9001`

## 三、宝塔面板落地方式

### API 站点

在“网站 -> 设置 -> 配置文件”中，站点核心逻辑可参考：

```nginx
location / {
    proxy_pass http://127.0.0.1:8000;
    proxy_http_version 1.1;
    proxy_redirect off;
    proxy_buffering off;

    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header X-Forwarded-Host $host;
    proxy_set_header X-Forwarded-Port 443;
}

location /ws/ {
    proxy_pass http://127.0.0.1:8000;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto https;
}
```

### 管理端站点

宝塔静态站点配置补充：

```nginx
location / {
    try_files $uri $uri/ /index.html;
}
```

### H5 站点

```nginx
location / {
    try_files $uri $uri/ /index.html;
}

location /api/ {
    proxy_pass http://127.0.0.1:8000;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto https;
}

location /ws/ {
    proxy_pass http://127.0.0.1:8000;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto https;
}
```

### pgAdmin / MinIO Console 站点

在“配置文件”中增加：

```nginx
allow 127.0.0.1;
allow 10.8.0.0/24;
deny all;

auth_basic "VPN Restricted";
auth_basic_user_file /www/server/panel/vhost/nginx/.htpasswd_ops;
```

对应反代：

```nginx
location / {
    proxy_pass http://127.0.0.1:5050;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto https;
}
```

MinIO Console 只需把端口改成 `9001`。

## 四、1Panel 落地方式

### 1. 新建网站

在 1Panel 中分别新建：

- `api.example.com`
- `admin.example.com`
- `m.example.com`
- `pgadmin.internal.example.com`
- `minio-console.internal.example.com`

### 2. 绑定 SSL

在证书管理中：

- 上传证书
- 或使用 ACME 自动申请

### 3. 自定义 Nginx 配置

1Panel 一般支持“反向代理”和“配置覆盖/额外配置”。

API 站点核心反代：

```nginx
location / {
    proxy_pass http://127.0.0.1:8000;
    proxy_http_version 1.1;
    proxy_redirect off;
    proxy_buffering off;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto https;
}
```

H5 站点：

```nginx
location / {
    try_files $uri $uri/ /index.html;
}

location /api/ {
    proxy_pass http://127.0.0.1:8000;
}
```

pgAdmin / MinIO Console 严格版：

```nginx
allow 127.0.0.1;
allow 10.8.0.0/24;
deny all;

auth_basic "VPN Restricted";
auth_basic_user_file /etc/nginx/.htpasswd_ops;
```

## 五、面板环境推荐证书策略

### 公网站点

推荐：

- 面板自带 ACME
- 或 Certbot 申请后导入

### 内网站点

推荐：

- 内部 CA 证书
- 零信任网关证书
- VPN 域名证书

如果没有合适证书：

- 不建议强上公网内网站点
- 可以继续只用 SSH 隧道

## 六、Basic Auth 文件生成

### Linux 通用

```bash
sudo apt-get install apache2-utils -y
sudo htpasswd -c /etc/nginx/.htpasswd_ops opsadmin
```

### 宝塔常见路径示例

```bash
sudo htpasswd -c /www/server/panel/vhost/nginx/.htpasswd_ops opsadmin
```

## 七、面板环境注意事项

- 面板会覆盖部分手工修改，优先使用“额外配置”区域
- 不要同时在系统级 Nginx 和面板里重复建同域名站点
- 站点证书、反代、重写、额外配置最好统一在同一个面板里维护
- 面板更新后要重新检查自定义配置是否仍保留

## 八、推荐最终方案

### 公网业务站点

- `api.example.com`
- `admin.example.com`
- `m.example.com`

### 内网运维站点

- `pgadmin.internal.example.com`
- `minio-console.internal.example.com`

访问控制：

- VPN 网段限制
- Basic Auth
- HTTPS

## 九、关联文档

- [nginx-ssl-fullstack.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx-ssl-fullstack.md)
- [https-enable-all-domains.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/https-enable-all-domains.md)
- [certbot-renewal-guide.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/certbot-renewal-guide.md)
