# Youzan Lite Backend

API-first commerce backend powered by FastAPI, PostgreSQL, Redis, Celery, and Alembic.

## Quick Start

```bash
cp .env.example .env
pip install -e .
alembic upgrade head
uvicorn app.main:app --reload
```

## Customer Points Module

- Backend adds `Customer.points` available balance, `PointsRecord` points ledger, and `PointsRule` rule configuration.
- Default rules:
  - `order_per_yuan=1`: every 1 yuan of paid order amount earns 1 point
  - `sign_in_points=5`: reserved for sign-in rewards
- Order points are awarded after payment callback marks the order as paid.
- Admin UI exposes customer points adjustment, ledger query, and `/settings/points-rules` rule management.

## After-Sales Module

- Backend adds complete售后域模型与迁移：
  - `AfterSale`
  - `AfterSaleLog`
  - `AfterSaleEvidence`
  - `ReturnWarehouse`
  - `RefundRecord`
- Enterprise upgrade adds:
  - `AfterSaleTypeConfig`: 动态售后类型配置、类目适配、时效控制
  - `AfterSaleTransactionTrace`: 手动补偿式事务链路追踪
  - `AfterSale.return_address_token`: 签名退货地址快照，客户端本地加密存储
  - `AfterSale.flow_status` / `status_version`: 严格流转态与并发版本号
- New backend API groups:
  - User side: `/api/after-sales`
  - Admin side: `/api/admin/after-sales`
  - OpenAPI docs: [http://localhost:8000/docs](http://localhost:8000/docs)
- New admin page:
  - `/service/after-sales`
  - `/service/after-sale-types`
  - `/service/quality-center`
  - `/service/transaction-traces`
- New storefront pages:
  - `/pages/after-sale/list`
  - `/pages/after-sale/detail?id=<afterSaleId>`
  - `/pages/after-sale/apply?order_id=<orderId>&order_item_id=<orderItemId>`
  - `/pages/after-sale/return-ship?id=<afterSaleId>`
- Built-in capabilities:
  - 风控自动标记与高亮
  - 最近退货仓智能分配
  - 模拟物流轨迹同步与签收转质检
  - 原路退款记录落表
  - 补发/换货自动生成新出库订单
  - 售后看板聚合数据接口
  - 售后专用凭证上传接口
  - `X-Idempotency-Key` 写接口幂等保护，Redis 60 秒去重
  - Redis 缓存：售后类型配置、物流公司选项
  - 退货地址签名校验、防篡改、客户端加密存储
  - 质检中心、敏感词拦截、退款闭环、事务追踪
- Docs:
  - [after-sales-api.md](file:///e:/全栈多AGEN/docs/after-sales-api.md)
  - [after-sales-ops.md](file:///e:/全栈多AGEN/docs/after-sales-ops.md)
  - [after-sales-test-report.md](file:///e:/全栈多AGEN/docs/after-sales-test-report.md)

## After-Sales Enterprise Ops

```bash
alembic upgrade head
python scripts/init_after_sale_enterprise_redis.py
python scripts/verify_redis_connection.py
pytest tests/test_after_sale_state_machine.py tests/test_after_sales.py tests/test_after_sales_integrations.py
```

- Redis warm-up script:
  - `python scripts/init_after_sale_enterprise_redis.py`
- Redis connectivity verification:
  - `python scripts/verify_redis_connection.py`
- Benchmark seed script:
  - `docker exec agen-api-bench python scripts/seed_after_sale_benchmark_cases.py --base-url http://localhost:8000 --count 30 --output artifacts/after_sale_benchmark_cases_submit_only.json`
- Celery worker:
  - 通用队列：`celery -A app.tasks.celery_app.celery_app worker --loglevel=info --concurrency=${CELERY_WORKER_CONCURRENCY:-4} --prefetch-multiplier=${CELERY_WORKER_PREFETCH_MULTIPLIER:-1} --max-tasks-per-child=${CELERY_WORKER_MAX_TASKS_PER_CHILD:-200} -Q ${CELERY_WORKER_QUEUES:-celery} -O fair`
  - 退款队列：`CELERY_WORKER_QUEUES=${CELERY_REFUND_QUEUE:-after_sales_refund} celery -A app.tasks.celery_app.celery_app worker --loglevel=info --concurrency=2 --prefetch-multiplier=1 --max-tasks-per-child=100 -Q ${CELERY_REFUND_QUEUE:-after_sales_refund} -O fair`
  - 完结队列：`CELERY_WORKER_QUEUES=${CELERY_FINALIZE_QUEUE:-after_sales_finalize} celery -A app.tasks.celery_app.celery_app worker --loglevel=info --concurrency=3 --prefetch-multiplier=1 --max-tasks-per-child=100 -Q ${CELERY_FINALIZE_QUEUE:-after_sales_finalize} -O fair`
  - 完结副作用队列：`CELERY_WORKER_QUEUES=${CELERY_FINALIZE_SIDE_EFFECTS_QUEUE:-after_sales_finalize_side_effects} celery -A app.tasks.celery_app.celery_app worker --loglevel=info --concurrency=2 --prefetch-multiplier=1 --max-tasks-per-child=100 -Q ${CELERY_FINALIZE_SIDE_EFFECTS_QUEUE:-after_sales_finalize_side_effects} -O fair`
  - 可通过环境变量调节：`CELERY_WORKER_CONCURRENCY`、`CELERY_WORKER_PREFETCH_MULTIPLIER`、`CELERY_WORKER_MAX_TASKS_PER_CHILD`、`CELERY_TASK_ACKS_LATE`、`CELERY_WORKER_QUEUES`、`CELERY_REFUND_QUEUE`、`CELERY_FINALIZE_QUEUE`、`CELERY_FINALIZE_SIDE_EFFECTS_QUEUE`
- Return shipping benchmark `submit_only`:
  - `python scripts/benchmark_after_sale_return_shipping.py --base-url http://localhost:8001 --cases-file artifacts/after_sale_benchmark_cases_submit_only.json --concurrency 10 --mode submit_only --output artifacts/after_sale_return_shipping_submit_only.json`
- Return shipping benchmark `submit_to_finished`:
  - `docker exec agen-api-bench python scripts/seed_after_sale_benchmark_cases.py --base-url http://localhost:8000 --count 30 --output artifacts/after_sale_benchmark_cases_submit_to_finished.json`
  - `python scripts/benchmark_after_sale_return_shipping.py --base-url http://localhost:8001 --cases-file artifacts/after_sale_benchmark_cases_submit_to_finished.json --concurrency 10 --mode submit_to_finished --poll-interval-seconds 0.2 --output artifacts/after_sale_return_shipping_submit_to_finished.json`
  - `python scripts/benchmark_after_sale_return_shipping.py --base-url http://localhost:8001 --cases-file artifacts/after_sale_benchmark_cases_submit_to_finished.json --concurrency 10 --mode submit_to_finished --completion-source websocket --output artifacts/after_sale_return_shipping_submit_to_finished_ws.json`
- Benchmark report:
  - [after-sale-return-shipping-benchmark-report.md](file:///e:/全栈多AGEN/docs/after-sale-return-shipping-benchmark-report.md)
- P99 target:
  - 先看 `submit_only.submit_latency_ms.p99` 判断主请求是否足够轻，再看 `submit_to_finished.completion_latency_ms.p99` 判断后台异步收口是否存在瓶颈

## After-Sales Start

```bash
alembic upgrade head
uvicorn app.main:app --reload
```

- Admin dev: `cd frontend/admin && npm install && npm run dev`
- Storefront H5 dev: `cd frontend/storefront && npm install && npm run dev:h5`

## Migration Steps

```bash
alembic upgrade head
```

- The points module migration is `20260509_0003_customer_points`.
- If the environment has already started before pulling this change, rerun Alembic upgrade before starting the API service.
- One-off drift self-check: `python scripts/check_migration_drift.py`
- One-off empty database upgrade check: `python scripts/verify_empty_db_upgrade.py`
- If the backend runs in Docker and `.env` uses container-only hostnames, run the self-check inside the API container so `DATABASE_URL` resolves correctly.
  - Example: `docker compose exec -T api python scripts/verify_empty_db_upgrade.py`

## Frontend Start

```bash
cd frontend/admin
npm install
npm run dev
```

- Ensure `VITE_API_BASE_URL` points to the backend `/api` entry when using a separate frontend dev server.

## Storefront Start

```bash
cd frontend/storefront
npm install
npm run dev:h5
```

- Default storefront API base is `http://localhost:8000/api`.
- Override with `VITE_API_BASE_URL=http://your-host:8000/api`.
- Key pages:
  - `/pages/index/index`: dynamic home page
  - `/pages/category/index`: dynamic category page
  - `/pages/activity/index?slug=activity`: dynamic campaign page
  - `/pages/preview/index?previewToken=<token>`: draft mobile preview page
  - `/pages/goods/list`: product list
  - `/pages/goods/detail?id=<productId>`: product detail
  - `/pages/cart/index`: cart and checkout
  - `/pages/user/index`: profile and coupons
  - `/pages/user/profile`: profile editor
  - `/pages/user/address/edit?id=<addressId>`: address editor
  - `/pages/review/submit?product_id=<productId>&order_item_id=<orderItemId>`: review submit
  - `/pages/after-sale/detail?id=<afterSaleId>`: after-sale detail
  - `/pages/after-sale/apply?order_id=<orderId>&order_item_id=<orderItemId>`: after-sale apply
  - `/pages/after-sale/return-ship?id=<afterSaleId>`: return shipment

## Multi-Page Decoration

- Backend now exposes `GET /api/pages/by-slug?slug=<slug>` as a published-page alias for storefront runtime consumption.
- Backend now also exposes:
  - `POST /api/pages/{page_id}/preview-session`: create a time-limited draft preview token after page save
  - `GET /api/pages/preview/{previewToken}`: fetch the latest saved draft schema for mobile preview
  - `GET/PUT /api/settings/page-preview`: manage deployed H5 base URL and preview token TTL
- Startup seed now initializes demo storefront data:
  - pages: `home`, `category`, `activity`
  - templates: default page templates derived from seeded pages
  - demo categories, products, coupons, announcements, seckill data
- Published page cache is cleared on page update, navigation update, delete, and re-publish related flows to keep storefront rendering fresh.

## Admin Workflow

- Admin now adds quick entries in page editor:
  - `装修首页`
  - `装修分类页`
  - `新建活动页`
  - `存为模板`
  - `手机草稿预览`
  - `已发布预览`
- Mobile preview configuration is available at `系统设置 / 手机预览配置` and stores the deployed H5 base URL in backend settings.
- A new template management page is available at `frontend/admin/src/pages/TemplateManagerPage.tsx`.
- Template flow:
  - save current page schema as template
  - instantiate template into a new page with custom `slug`
  - open the generated page directly in the editor

## Storefront Runtime

- `frontend/storefront/src/components/DynamicPage.vue` renders backend page schema recursively.
- `frontend/storefront/src/components/GenericPage.vue` now serves as the common route renderer for schema-driven pages and resolves page `slug` from the site route bindings.
- `frontend/storefront/src/pages/goods/detail.vue`, `frontend/storefront/src/pages/cart/index.vue`, `frontend/storefront/src/pages/user/index.vue`, `frontend/storefront/src/pages/order/list.vue` now all delegate to `GenericPage`, so核心业务页共用统一动态渲染入口。
- `frontend/storefront/src/pages/order/detail.vue`, `frontend/storefront/src/pages/order/checkout.vue`, `frontend/storefront/src/pages/after-sale/list.vue`, `frontend/storefront/src/pages/user/coupons.vue`, `frontend/storefront/src/pages/user/favorites.vue`, `frontend/storefront/src/pages/user/address/index.vue`, `frontend/storefront/src/pages/user/feedback.vue` now also delegate to `GenericPage`, covering order/售后/用户域二级页面。
- `frontend/storefront/src/pages/user/profile.vue`, `frontend/storefront/src/pages/user/address/edit.vue`, `frontend/storefront/src/pages/review/submit.vue`, `frontend/storefront/src/pages/after-sale/detail.vue`, `frontend/storefront/src/pages/after-sale/apply.vue`, `frontend/storefront/src/pages/after-sale/return-ship.vue` now also delegate to `GenericPage`; `pages.json` only keeps UniApp route declarations while业务实现统一走动态页壳。
- `frontend/storefront/src/components/SchemaPage.vue` now refreshes remote page data both on first open and when the app returns to foreground, so saved decoration changes can take effect quickly on mobile.
- `frontend/storefront/src/stores/site.ts` consumes `/api/pages/site-settings/published` and merges exported `src/config/site.js` so local export bundles and live runtime share one site-level contract.
- Supported storefront runtime blocks include:
  - `Carousel`, `ProductList`, `Text`, `Image`, `Button`
  - `ProductDetailCore`, `CartIcon`, `CartList`, `UserMenu`, `OrderList`
  - `OrderDetailCore`, `CheckoutCore`, `AfterSaleList`, `AfterSaleDetailCore`, `AfterSaleApplyForm`, `ReturnShipmentForm`
  - `CouponCenter`, `FavoritesList`, `AddressBook`, `AddressEditor`, `ReviewSubmitCore`, `ProfileEditor`
  - `Form`, `FormInput`, `FormTextarea`, `FormRadio`, `FormCheckbox`, `FormSelect`
  - `CategoryPage`, `CustomerServiceButton`, `BottomNavigation`, `ScrollNotice`, `Tag`
  - `CountdownTimer`, `CouponCard`, `SearchBar`, `Spacer`, `Grid`, `CouponBanner`, `PaymentButton`, `FreightCalculator`
- When a remote page schema is unavailable, storefront pages fall back to local template schemas in `frontend/storefront/src/config/fallbackSchemas.ts`.

## Operations Guide

- See [storefront-ops.md](file:///e:/全栈多AGEN/docs/storefront-ops.md) for a short operator guide covering home/category decoration and mobile preview.
- Admin site-level settings are stored under `/api/settings/page-preview/site-editor`; the page editor can now maintain route bindings, theme tokens, app shell, and default bottom navigation in one place.
- Client export bundles now include `src/config/site.js`, `src/config/pagePayloads.js`, and `src/config/api.js`, so exported UniApp projects can build with the same site settings used by the admin editor.

## Preview Sync

- Start backend, admin, and storefront H5 in sequence:
  - backend: `uvicorn app.main:app --reload`
  - admin: `cd frontend/admin && npm install && npm run dev`
  - storefront H5: `cd frontend/storefront && npm install && npm run dev:h5`
- Docker Compose one-key device preview entry:
  - set `.env` or environment vars:
    - `STOREFRONT_H5_API_BASE_URL=http://<你的主机IP>:8000/api`
    - `STOREFRONT_H5_PUBLIC_BASE_URL=http://<你的主机IP>:3001`
  - run `docker compose --profile device-preview up api postgres redis minio preview-bootstrap admin-web storefront-h5`
  - desktop admin opens `http://localhost:5174`
  - phone opens `http://<你的主机IP>:3001/#/pages/index/index`
- Open admin `系统设置 / 手机预览配置`, fill the deployed H5 base URL such as `https://h5.example.com/storefront`, and save.
- Optional seed script for initial environment delivery: `python scripts/seed_page_preview_settings.py --h5-base-url https://h5.example.com/storefront --ttl 1800`
- For same-LAN phone debugging on Windows, you can start an externally accessible H5 dev server with:
  - `powershell -ExecutionPolicy Bypass -File scripts/start_storefront_device_preview.ps1 -ApiBaseUrl http://<your-host>:8000/api`
  - add `-ConfigurePreviewSetting -AdminUsername admin@example.com -AdminPassword Admin@123456` to auto-write the backend preview base URL
- In the page editor:
  - click `保存` to persist the current draft
  - click `手机草稿预览` to generate a QR code and preview link
  - scan the QR code or open the copied link on mobile to view the latest saved draft page
- Real-time sync behavior:
  - mobile preview reads `GET /api/pages/preview/{previewToken}` and always resolves the latest saved draft of the bound page
  - published storefront pages read `GET /api/pages/by-slug?slug=<slug>`
  - storefront re-fetches page data on first open and when the page/app returns to foreground
- Playwright coverage:
  - `cd frontend/storefront && npx playwright test tests/e2e/preview-mobile.spec.ts`
  - `cd frontend/storefront && npx playwright test tests/e2e/dynamic-page-components.spec.ts`
  - this case requires an available backend at `PLAYWRIGHT_API_BASE_URL`; if you run from host, make sure `.env` does not still point to container-only database hosts
