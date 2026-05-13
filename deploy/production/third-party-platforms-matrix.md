# 第三方平台配置总表

本文档用于统一记录与上线相关的第三方平台配置。

适用对象：

- 运维
- 后端
- 前端
- 产品
- 支付/平台对接负责人

## 一、基础信息

- 项目名称：
- 环境：
- 负责人：
- 更新时间：

## 二、微信支付

- 商户号：
- AppID：
- API Key：
- API v3 Key：
- 商户证书序列号：
- 平台证书序列号：
- 商户私钥路径：
- 平台公钥路径：
- 回调地址：
- 网关地址：
- 负责人：
- 备注：

## 三、支付宝

- App ID：
- 应用私钥路径：
- 支付宝公钥路径：
- 网关地址：
- 签名方式：
- 回调地址：
- 负责人：
- 备注：

## 四、小程序平台

- 小程序名称：
- AppID：
- AppSecret 保管位置：
- 服务器域名：
- request 合法域名：
- socket 合法域名：
- uploadFile 合法域名：
- downloadFile 合法域名：
- 业务域名：
- 负责人：
- 备注：

## 五、对象存储 / MinIO

- 存储类型：
- MinIO Endpoint：
- MinIO Public Endpoint：
- Bucket：
- Access Key：
- Secret Key 保管位置：
- Console 地址：
- 是否启用 CDN：
- CDN 域名：
- 负责人：
- 备注：

## 六、短信 / 邮件 / 通知

- 短信服务商：
- 短信签名：
- 短信模板编号：
- 邮件服务商：
- SMTP 地址：
- 发信账号：
- 密码保管位置：
- 报警通知渠道：
- 负责人：
- 备注：

## 七、客服 / IM / WebSocket

- 客服系统名称：
- WebSocket 地址：
- H5 客服地址：
- 管理端客服地址：
- 负责人：
- 备注：

## 八、地图 / 地理位置 / 物流

- 地图服务商：
- 地图 Key 保管位置：
- 物流服务商：
- 物流回调地址：
- 负责人：
- 备注：

## 九、前端域名与回调域名

- API 域名：
- 管理端域名：
- H5 域名：
- MinIO 域名：
- pgAdmin 域名：
- MinIO Console 域名：
- 微信支付回调域名：
- 支付宝回调域名：
- 小程序服务器域名：

## 十、证书与密钥保管

- 微信私钥位置：
- 微信平台公钥位置：
- 支付宝私钥位置：
- 支付宝公钥位置：
- Nginx HTTPS 证书位置：
- 证书续期方式：
- 密钥保管负责人：

## 十一、上线前确认

- [ ] 微信支付参数已核对
- [ ] 支付宝参数已核对
- [ ] 小程序合法域名已配置
- [ ] 对象存储公网地址已核对
- [ ] 回调地址全部为生产地址
- [ ] 密钥文件存在且权限正确
- [ ] 负责人信息完整

## 十二、关联文档

- [production-env-final-example.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/production-env-final-example.md)
- [payment-miniprogram-storage-delivery-checklist.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/payment-miniprogram-storage-delivery-checklist.md)
- [ops-handover-template.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/ops-handover-template.md)
