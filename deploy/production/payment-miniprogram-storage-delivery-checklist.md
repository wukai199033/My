# 支付 / 小程序 / 对象存储 / 回调地址 最终交付清单

本文档用于项目上线交付前的最终收口。

适合在以下阶段使用：

- 上线前最后核对
- 对接完成后交接给运维
- 交付给甲方或业务负责人

## 一、支付配置交付

### 微信支付

- [ ] 商户号已配置
- [ ] AppID 已配置
- [ ] API Key 已配置
- [ ] API v3 Key 已配置
- [ ] 商户私钥文件已放到正确路径
- [ ] 平台公钥文件已放到正确路径
- [ ] 商户证书序列号已填写
- [ ] 平台证书序列号已填写
- [ ] 微信支付回调地址已配置为生产地址
- [ ] 回调地址已在微信支付后台登记
- [ ] 后端支付配置已生效

### 支付宝

- [ ] App ID 已配置
- [ ] 应用私钥已配置
- [ ] 支付宝公钥已配置
- [ ] 网关地址已配置
- [ ] 签名方式已确认
- [ ] 支付宝回调地址已配置为生产地址
- [ ] 回调地址已在支付宝后台登记
- [ ] 后端支付配置已生效

## 二、小程序交付

- [ ] 小程序 AppID 已确认
- [ ] 小程序 AppSecret 已保管
- [ ] request 合法域名已配置
- [ ] socket 合法域名已配置
- [ ] uploadFile 合法域名已配置
- [ ] downloadFile 合法域名已配置
- [ ] 业务域名已配置
- [ ] API 域名已使用 HTTPS
- [ ] 小程序发版账号权限已确认

## 三、对象存储交付

- [ ] MinIO Endpoint 已配置
- [ ] MinIO Public Endpoint 已配置
- [ ] Bucket 已创建
- [ ] Access Key 已配置
- [ ] Secret Key 已配置
- [ ] Console 登录已验证
- [ ] 对象上传可用
- [ ] 对象访问 URL 可用
- [ ] CDN 如有启用，已完成配置

## 四、回调地址交付

### 支付回调

- [ ] 微信支付回调地址正确
- [ ] 支付宝回调地址正确
- [ ] 回调域名使用生产 HTTPS
- [ ] 回调接口可从公网访问

### 业务回调

- [ ] 物流回调地址正确
- [ ] 客服消息回调地址正确
- [ ] 其他第三方通知回调地址正确

## 五、前后端地址交付

- [ ] `VITE_API_BASE_URL` 正确
- [ ] `EXPORT_CLIENT_API_BASE_URL` 正确
- [ ] `APP_CORS_ORIGINS` 正确
- [ ] H5 内嵌 API 地址正确
- [ ] 管理端 API 地址正确
- [ ] 小程序服务器域名正确

## 六、证书与 HTTPS 交付

- [ ] `api.example.com` HTTPS 正常
- [ ] `admin.example.com` HTTPS 正常
- [ ] `m.example.com` HTTPS 正常
- [ ] HTTPS 证书有效期正常
- [ ] 续期机制已验证

## 七、验证记录

- 支付验证人：
- 小程序验证人：
- 存储验证人：
- 回调验证人：
- 验证时间：

## 八、最终交付项

- [ ] 域名列表
- [ ] HTTPS 证书信息
- [ ] 支付参数表
- [ ] 小程序参数表
- [ ] 存储参数表
- [ ] 回调地址表
- [ ] 运维交接文档
- [ ] 上线核对表

## 九、关联文档

- [third-party-platforms-matrix.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/third-party-platforms-matrix.md)
- [production-env-final-example.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/production-env-final-example.md)
- [go-live-checklist-template.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/go-live-checklist-template.md)
