# Release Handoff

## Delivered Scope

- FastAPI project scaffold with CORS, logging, exception handling, JWT auth, and RBAC
- Core business APIs for products, orders, payments, pages, templates, customers, promotions
- Dynamic merchant payment binding via `/api/payment-configs`
- Page builder schema validation with extended component registry
- Docker-based local runtime with PostgreSQL, Redis, MinIO, API, and Celery worker
- Alembic migrations including `payment_provider_configs`

## Runtime Status

- API: `http://127.0.0.1:8000`
- Swagger: `http://127.0.0.1:8000/docs`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`
- MinIO API: `http://127.0.0.1:9010`
- MinIO Console: `http://127.0.0.1:9011`
- External presigned uploads now return public MinIO URLs for `/api/uploads/product-image` and `/api/payment-configs/{id}/credentials/reserve-upload`
- Asset governance API: `/api/assets` for listing product images and payment credential assets with reference status; unreferenced objects can be removed via `DELETE /api/assets/{asset_type}/{object_key}`
- Asset governance API now also tracks page-builder media from `page_schema`, `published_schema`, `template_schema`, and `preview_image` under `asset_type=page_media`
- `/api/assets` now supports pagination, keyword filtering, and sorting by `object_key|asset_type|reference_count|size|last_modified_ts`; `/api/assets/export/references` exports flattened reference rows for operations
- Asset audit automation is available via `/api/assets/audit`, `/api/assets/audit/latest`, `/api/assets/audit/history`, `/api/assets/audit/groups`, and Celery task `assets.run_health_audit` for orphan, missing, and hot-reference detection with severity filtering and grouped output
- Asset lifecycle helpers: `/api/assets/stats`, `/api/assets/{asset_type}/{object_key}/precheck-delete`, and Celery task `assets.cleanup_stale_pending_payment_uploads` for stale pending payment uploads
- Asset audit notification preview is available via `/api/assets/audit/report-preview` and `/api/assets/audit/latest/report-preview`; default digest severity, recipient list, and issue cap come from `ASSET_AUDIT_*` environment variables
- Daily digest generation is available through Celery task `assets.generate_audit_digest`, which now uses the configured default severity filter unless explicitly overridden
- Real digest delivery is now available through task `assets.send_audit_digest_notification`, which posts the digest as JSON to the configured webhook endpoint
- Webhook delivery now supports retry/backoff and persists each final delivery result under the configured object-storage prefix for auditability
- Delivery visibility is available through `/api/assets/audit/delivery/latest` and `/api/assets/audit/delivery/history`
- Docker runtime now includes `celery-beat` so the daily asset audit digest can be dispatched automatically at the configured hour/minute

## Release Commands

```bash
pip install -e .[dev]
pytest -q
docker compose up -d postgres redis minio
docker compose run --rm api alembic upgrade head
docker compose up -d api celery-worker celery-beat
```

## Production Checklist

- Copy `.env.production.example` to `.env` or your secret manager
- Replace all JWT, storage, and payment secrets
- Verify one active payment config per channel through `/api/payment-configs`
- Verify callback URLs use HTTPS and public DNS
- Verify payment signatures in sandbox before enabling live credentials
- Run smoke checks for auth, product CRUD, page publish, product image presigned upload, and payment certificate presigned upload flow
- Delete assets only after references are cleared; referenced objects return `409` from `/api/assets/...`
- Page builder images and carousel media are now included in `/api/assets?asset_type=page_media` before cleanup decisions
- Run `assets.cleanup_stale_pending_payment_uploads` on a schedule to purge expired `_pending/payment-configs/` upload objects
- Set `ASSET_AUDIT_DEFAULT_HOT_THRESHOLD`, `ASSET_AUDIT_NOTIFY_SEVERITY`, `ASSET_AUDIT_DIGEST_MAX_ISSUES`, and `ASSET_AUDIT_DAILY_RECIPIENTS` before enabling scheduled asset audit digests
- Set `ASSET_AUDIT_WEBHOOK_ENABLED`, `ASSET_AUDIT_WEBHOOK_URL`, `ASSET_AUDIT_WEBHOOK_AUTH_*`, `ASSET_AUDIT_DAILY_REPORT_*`, and `CELERY_TIMEZONE` before enabling automatic delivery
- Set `ASSET_AUDIT_WEBHOOK_MAX_RETRIES`, `ASSET_AUDIT_WEBHOOK_BACKOFF_SECONDS`, and `ASSET_AUDIT_DELIVERY_LOG_PREFIX` before relying on persisted delivery history
- Smoke check `/api/assets/audit/report-preview`, `assets.generate_audit_digest`, and `assets.send_audit_digest_notification` to confirm the delivered recipient list, severity filter, and webhook reachability match operations expectations

## Recommended Commit Message

```text
feat: enhance payments, admin APIs, page builder validation, and deployment assets
```

## Git Note

- Current workspace does not contain a `.git` directory
- Initialize a repository or open the actual git root before running:

```bash
git init
git add .
git commit -m "feat: enhance payments, admin APIs, page builder validation, and deployment assets"
```
