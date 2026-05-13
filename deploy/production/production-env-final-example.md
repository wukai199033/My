# 生产环境 `.env` 最终填写示例

本文档给出一套完整的生产环境填写参考，包含：

- `deploy/production/.env`
- `deploy/production/backend.env`
- `frontend/admin/.env.production`

说明：

- 示例值请替换成你自己的真实生产值
- 不要把真实密钥提交到 Git
- `deploy/production/.env` 与 `deploy/production/backend.env` 中的数据库、MinIO 账号必须保持一致

## 一、`deploy/production/.env` 示例

```env
COMPOSE_PROJECT_NAME=youzan_prod

API_BIND_PORT=8000

POSTGRES_DB=youzan_lite
POSTGRES_USER=app_user
POSTGRES_PASSWORD=YourStrongDbPassword_2026

PGADMIN_DEFAULT_EMAIL=ops@example.com
PGADMIN_DEFAULT_PASSWORD=YourStrongPgadminPassword_2026
PGADMIN_BIND_PORT=5050

MINIO_ROOT_USER=youzanminio
MINIO_ROOT_PASSWORD=YourStrongMinioPassword_2026
MINIO_BUCKET=uploads
MINIO_BUCKET_POLICY=private

MINIO_API_PORT=9000
MINIO_CONSOLE_PORT=9001
```

## 二、`deploy/production/backend.env` 示例

```env
APP_NAME=Youzan Lite Backend
APP_ENV=production
APP_HOST=0.0.0.0
APP_PORT=8000
APP_DEBUG=false

APP_CORS_ORIGINS=https://admin.example.com,https://m.example.com

EXPORT_CLIENT_API_BASE_URL=https://api.example.com/api
EXPORT_CLIENT_TEMPLATE_DIR=frontend/storefront

DATABASE_URL=postgresql+psycopg://app_user:YourStrongDbPassword_2026@postgres:5432/youzan_lite
REDIS_URL=redis://redis:6379/0

JWT_SECRET_KEY=replace-with-64-char-random-secret-a
JWT_REFRESH_SECRET_KEY=replace-with-64-char-random-secret-b
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=120
REFRESH_TOKEN_EXPIRE_MINUTES=10080

MINIO_ENDPOINT=http://minio:9000
MINIO_PUBLIC_ENDPOINT=https://storage.example.com
MINIO_BUCKET=uploads
MINIO_ACCESS_KEY=youzanminio
MINIO_SECRET_KEY=YourStrongMinioPassword_2026
MINIO_REGION=us-east-1
MINIO_SECURE=false
OBJECT_STORAGE_DRIVER=minio
OBJECT_STORAGE_PRESIGN_EXPIRE_SECONDS=900

WECHAT_PAY_MCH_ID=1900000001
WECHAT_PAY_APP_ID=wx1234567890abcdef
WECHAT_PAY_API_KEY=replace-with-wechat-api-key
WECHAT_PAY_PRIVATE_KEY_PATH=/run/secrets/wechat_private_key.pem
WECHAT_PAY_PLATFORM_PUBLIC_KEY_PATH=/run/secrets/wechat_platform_public_key.pem
WECHAT_PAY_MERCHANT_SERIAL_NO=4A3B2C1D00000000000000000000000000000001
WECHAT_PAY_PLATFORM_SERIAL_NO=7F6E5D4C00000000000000000000000000000002
WECHAT_PAY_API_V3_KEY=replace-with-32-byte-v3-key
WECHAT_PAY_GATEWAY_BASE_URL=https://api.mch.weixin.qq.com
WECHAT_PAY_CALLBACK_URL=https://api.example.com/api/payment/callback/wechat_pay

ALIPAY_APP_ID=2021000000000000
ALIPAY_PRIVATE_KEY_PATH=/run/secrets/alipay_private_key.pem
ALIPAY_PUBLIC_KEY_PATH=/run/secrets/alipay_public_key.pem
ALIPAY_GATEWAY_URL=https://openapi.alipay.com/gateway.do
ALIPAY_SIGN_TYPE=RSA2
ALIPAY_CALLBACK_URL=https://api.example.com/api/payment/callback/alipay

PAYMENT_DYNAMIC_CONFIG_ENABLED=true
PAYMENT_SECRET_KEY=replace-with-32-byte-payment-secret
PAYMENT_ASSET_STORAGE_ROOT=/app/.storage/payment-secrets
PAYMENT_REQUEST_TIMEOUT_SECONDS=15
PAYMENT_CALLBACK_TOLERANCE_SECONDS=300
PAYMENT_CALLBACK_REPLAY_TTL_SECONDS=600

CELERY_TIMEZONE=Asia/Shanghai
```

## 三、`frontend/admin/.env.production` 示例

```env
VITE_API_BASE_URL=https://api.example.com/api
```

## 四、必须保证一致的字段

### 数据库

- `.env`
  - `POSTGRES_DB`
  - `POSTGRES_USER`
  - `POSTGRES_PASSWORD`
- `backend.env`
  - `DATABASE_URL`

### MinIO

- `.env`
  - `MINIO_ROOT_USER`
  - `MINIO_ROOT_PASSWORD`
  - `MINIO_BUCKET`
- `backend.env`
  - `MINIO_ACCESS_KEY`
  - `MINIO_SECRET_KEY`
  - `MINIO_BUCKET`

### 前后端 API 地址

- `backend.env`
  - `EXPORT_CLIENT_API_BASE_URL=https://api.example.com/api`
- `frontend/admin/.env.production`
  - `VITE_API_BASE_URL=https://api.example.com/api`

## 五、上线前重点检查

- `APP_CORS_ORIGINS` 是否包含 `admin` 与 `m`
- `EXPORT_CLIENT_API_BASE_URL` 是否为生产地址
- 回调地址是否全部为生产地址
- `MINIO_PUBLIC_ENDPOINT` 是否为真实对外地址
- JWT 密钥是否已替换
- 支付密钥是否已替换

## 六、密钥保管建议

- `.env` 与 `backend.env` 不提交 Git
- 真实支付密钥用密码库保管
- 证书文件不要直接放公共目录
- 建议交接时只交给运维负责人和业务负责人

## 七、关联文档

- [go-live-checklist-template.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/go-live-checklist-template.md)
- [ops-handover-template.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/ops-handover-template.md)
- [server-first-go-live-playbook.md](file:///e:/%E5%85%A8%E6%A0%88%E5%A4%9AAGEN/deploy/production/server-first-go-live-playbook.md)
