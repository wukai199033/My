# Production Deployment

## Core Parameters

- `APP_ENV=production`
- `APP_DEBUG=false`
- `APP_CORS_ORIGINS` must contain only trusted admin and client domains
- `DATABASE_URL` should use a dedicated production database user
- `REDIS_URL` should point to a private Redis instance
- `JWT_SECRET_KEY` and `JWT_REFRESH_SECRET_KEY` must be replaced with strong secrets

## Object Storage

- Configure `MINIO_ENDPOINT`, `MINIO_PUBLIC_ENDPOINT`, `MINIO_BUCKET`, `MINIO_ACCESS_KEY`, `MINIO_SECRET_KEY`
- Use `MINIO_ENDPOINT` for server-side SDK access inside the runtime network, and `MINIO_PUBLIC_ENDPOINT` for browser/admin-facing presigned URLs
- Set `OBJECT_STORAGE_DRIVER=minio` to enable real presigned upload URLs for product images and payment certificate staging uploads
- Set `MINIO_SECURE=true` for HTTPS endpoints and tune `OBJECT_STORAGE_PRESIGN_EXPIRE_SECONDS` to match admin upload flows
- Prefer S3-compatible managed storage in production
- Restrict bucket policy to signed upload only
- Payment certificate reserve-upload now uses a temporary object key; `bind-upload` imports that raw object into an encrypted `object://...` asset and deletes the temporary object

## Payment Parameters

- Configure `WECHAT_PAY_*` and `ALIPAY_*` environment variables for the default merchant
- Configure `PAYMENT_SECRET_KEY` so uploaded API keys, PEM content, and provider secrets are encrypted at rest
- Configure `PAYMENT_ASSET_STORAGE_ROOT` for certificate asset storage when using server-side uploaded PEM files
- Enable `PAYMENT_DYNAMIC_CONFIG_ENABLED=true` to allow runtime merchant binding from the admin API
- Provide PEM files through `WECHAT_PAY_PRIVATE_KEY_PATH`, `WECHAT_PAY_PLATFORM_PUBLIC_KEY_PATH`, `ALIPAY_PRIVATE_KEY_PATH`, `ALIPAY_PUBLIC_KEY_PATH`
- Configure `WECHAT_PAY_MERCHANT_SERIAL_NO`, `WECHAT_PAY_PLATFORM_SERIAL_NO`, and `WECHAT_PAY_API_V3_KEY` for WeChat Pay API v3 flows
- Configure `PAYMENT_CALLBACK_TOLERANCE_SECONDS` and `PAYMENT_CALLBACK_REPLAY_TTL_SECONDS` to enforce callback time-window and replay protection
- Protect `/api/payment/callback/*` behind TLS and provider IP allowlists where possible
- Use real provider certificates/keys instead of sandbox placeholders

## Asset Audit Notifications

- Configure `ASSET_AUDIT_DEFAULT_HOT_THRESHOLD` to define when an asset becomes a hot-reference issue
- Configure `ASSET_AUDIT_NOTIFY_SEVERITY` to control the default severity used by `/api/assets/audit/report-preview`, `/api/assets/audit/latest/report-preview`, and task `assets.generate_audit_digest`
- Configure `ASSET_AUDIT_DIGEST_MAX_ISSUES` to limit how many issues are included in a daily digest
- Configure `ASSET_AUDIT_DAILY_RECIPIENTS` as a comma-separated recipient list for operations and development teams
- Configure `ASSET_AUDIT_WEBHOOK_ENABLED=true` and `ASSET_AUDIT_WEBHOOK_URL` to enable real outbound delivery through a generic JSON webhook
- Configure `ASSET_AUDIT_WEBHOOK_AUTH_HEADER` and `ASSET_AUDIT_WEBHOOK_AUTH_TOKEN` if the receiver requires header-based authentication
- Configure `ASSET_AUDIT_WEBHOOK_TIMEOUT_SECONDS` to match the webhook provider latency budget
- Configure `ASSET_AUDIT_WEBHOOK_MAX_RETRIES` and `ASSET_AUDIT_WEBHOOK_BACKOFF_SECONDS` for retry/backoff behavior when the receiver is temporarily unavailable
- Configure `ASSET_AUDIT_DELIVERY_LOG_PREFIX` so delivery records are persisted under a durable object-storage prefix for later inspection
- Configure `ASSET_AUDIT_DAILY_REPORT_HOUR`, `ASSET_AUDIT_DAILY_REPORT_MINUTE`, and `CELERY_TIMEZONE` for the daily Beat schedule
- Use task `assets.send_audit_digest_notification` as the scheduled entrypoint; it refreshes the audit snapshot, builds the digest, and delivers it to the configured webhook in one step
- Use `/api/assets/audit/delivery/latest` and `/api/assets/audit/delivery/history` to inspect the latest delivery outcome, retry attempts, and persisted failure details

## Recommended Runtime Topology

- `api`: FastAPI application
- `celery-worker`: async payment query / timeout close tasks
- `celery-beat`: scheduled trigger for daily asset audit digest delivery
- `postgres`: production-grade PostgreSQL with backups
- `redis`: cache + Celery broker/backend
- `minio` or managed S3-compatible storage

## Pre-Release Checklist

- Run `alembic upgrade head`
- Verify `/healthz` and `/openapi.json`
- Verify at least one merchant config via `/api/payment-configs`
- Verify `/api/payment-configs/{id}/credentials/reserve-upload` returns a real presigned URL when `OBJECT_STORAGE_DRIVER=minio`
- Verify the returned presigned URL uses `MINIO_PUBLIC_ENDPOINT` rather than the container-only MinIO hostname
- Verify payment callback signatures in sandbox before switching to live credentials
- Verify certificate files are mounted into the runtime containers with correct read permissions
- If using uploaded certificate assets, ensure `PAYMENT_ASSET_STORAGE_ROOT` is backed by persistent volume storage
- If using MinIO/S3-backed staged uploads, verify the bucket lifecycle clears abandoned `_pending/` objects
- Verify replay protection does not reject valid provider retries outside the configured TTL window
- Verify `/api/assets/audit/report-preview` returns the expected default severity and recipient list from environment configuration
- Verify `assets.generate_audit_digest` output matches the previewed severity filter and issue cap
- Verify `assets.send_audit_digest_notification` can reach the production webhook endpoint and receives `2xx`
- Verify failed webhook deliveries are retried according to the configured retry/backoff values and written under `ASSET_AUDIT_DELIVERY_LOG_PREFIX`
- Verify `/api/assets/audit/delivery/latest` returns the same status as the most recent scheduled delivery record
- Verify `celery-beat` is running with the intended `CELERY_TIMEZONE` and triggers the daily job at the configured hour/minute
- Run `pytest -q`

## Suggested Commit Message

```text
feat: enhance payments, admin APIs, page builder validation, and deployment assets
```
