# Certbot 申请与自动续期教程

本文档适用于当前部署结构：

- `api.example.com`
- `admin.example.com`
- `m.example.com`
- `pgadmin.internal.example.com`
- `minio-console.internal.example.com`

说明：

- 公网域名推荐直接使用 Let's Encrypt + Certbot
- 内网域名是否能使用 Certbot，取决于域名是否能被公网解析并完成验证
- 纯内网域名通常更适合使用内部 CA、零信任网关证书或 SSH 隧道，不一定适合直接走 Certbot

## 一、前提条件

在申请证书前，需要满足：

- 域名已解析到当前服务器公网 IP
- 防火墙已放行 `80` 和 `443`
- Nginx 已安装
- 当前域名未被其他错误站点占用

推荐系统：

- Ubuntu 22.04
- Debian 12

## 二、安装 Certbot

### Ubuntu / Debian

```bash
sudo apt update
sudo apt install -y certbot python3-certbot-nginx
```

检查版本：

```bash
certbot --version
```

## 三、推荐申请策略

推荐按下面顺序申请：

1. `api.example.com`
2. `admin.example.com`
3. `m.example.com`

内网站点：

- `pgadmin.internal.example.com`
- `minio-console.internal.example.com`

如果这两个域名不是公网可验证域名，建议不要强行使用 Certbot，而改用：

- 公司内部 CA
- VPN 网关证书
- 反向代理网关证书

## 四、单域名申请示例

### 1. API 域名

```bash
sudo certbot --nginx -d api.example.com
```

### 2. 管理端域名

```bash
sudo certbot --nginx -d admin.example.com
```

### 3. H5 域名

```bash
sudo certbot --nginx -d m.example.com
```

## 五、一次申请多个公网域名

如果你要一次性申请 3 个公网域名：

```bash
sudo certbot --nginx \
  -d api.example.com \
  -d admin.example.com \
  -d m.example.com
```

说明：

- Certbot 会自动修改 Nginx 站点
- 如果你更喜欢手工管理配置，可使用 `certonly`

## 六、手工模式推荐

如果你想手动维护 HTTPS 配置文件，建议这样申请：

```bash
sudo certbot certonly --nginx -d api.example.com
sudo certbot certonly --nginx -d admin.example.com
sudo certbot certonly --nginx -d m.example.com
```

申请后证书路径通常在：

```text
/etc/letsencrypt/live/<domain>/fullchain.pem
/etc/letsencrypt/live/<domain>/privkey.pem
```

然后再使用仓库中的 HTTPS 模板：

- [api.https.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/api.https.conf)
- [admin.https.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/admin.https.conf)
- [storefront-h5.https.conf](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx/storefront-h5.https.conf)

## 七、自动续期检查

Let's Encrypt 证书默认有效期约 90 天。

先做一次模拟续期：

```bash
sudo certbot renew --dry-run
```

如果成功，说明自动续期链路正常。

## 八、systemd 自动续期

大多数新系统安装 Certbot 后已自带定时器，可检查：

```bash
systemctl list-timers | grep certbot
```

查看服务状态：

```bash
systemctl status certbot.timer
```

如未启用，可手动启用：

```bash
sudo systemctl enable --now certbot.timer
```

## 九、自动续期后重载 Nginx

通常 Certbot Nginx 插件会自动处理，但更稳妥的方式是加一个 deploy hook：

```bash
sudo certbot renew --deploy-hook "systemctl reload nginx"
```

如果你想做成定时任务，也可以使用：

```bash
sudo crontab -e
```

加入：

```cron
0 3 * * * certbot renew --quiet --deploy-hook "systemctl reload nginx"
```

## 十、常见问题

### 1. 申请失败：域名未解析

检查：

```bash
nslookup api.example.com
nslookup admin.example.com
nslookup m.example.com
```

### 2. 申请失败：80 端口被占用

检查：

```bash
sudo ss -lntp | grep :80
```

### 3. 内网域名无法申请

原因通常是：

- 域名未公网解析
- ACME 验证无法从公网访问

解决方式：

- 改用内部 CA
- 改用 SSH 隧道
- 改为公司统一证书平台

### 4. 续期失败

检查：

```bash
sudo certbot renew --dry-run
sudo journalctl -u certbot.timer --no-pager | tail -n 50
```

## 十一、推荐实践

- 公网站点：用 Certbot
- 内网站点：优先内部 CA / VPN 网关证书
- 全部续期完成后统一：

```bash
sudo nginx -t
sudo systemctl reload nginx
```

## 十二、关联文档

- [nginx-ssl-fullstack.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx-ssl-fullstack.md)
- [nginx-fullstack-summary.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/nginx-fullstack-summary.md)
- [pgadmin-minio-access.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/pgadmin-minio-access.md)
