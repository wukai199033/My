# 售后回寄物流压测报告

## 1. 范围

- 目标接口：`PUT /api/after-sales/{after_sale_id}/return-ship`
- 关注能力：
  - 写接口幂等校验
  - 退货地址签名校验
  - 运单号格式校验
  - 售后状态流转与事务追踪写入
  - Redis/数据库无死锁

## 2. 本轮交付物

- 压测脚本：`scripts/benchmark_after_sale_return_shipping.py`
- 样本生成脚本：`scripts/seed_after_sale_benchmark_cases.py`
- Redis 真连校验脚本：`scripts/verify_redis_connection.py`
- Redis 预热脚本：`scripts/init_after_sale_enterprise_redis.py`
- 事务追踪后台页：`/service/transaction-traces`

## 3. 本轮验证结果

### 3.1 代码与回归

- 管理端构建通过：`cd frontend/admin && npm run build`
- 售后相关回归通过：
  - `pytest tests/test_after_sale_state_machine.py tests/test_after_sales.py tests/test_after_sales_integrations.py`
  - 结果：`34 passed`

### 3.2 Redis 真连

- 启动命令：

```bash
docker compose up -d redis
docker compose exec -T redis redis-cli ping
docker compose run --rm api python scripts/verify_redis_connection.py --redis-url redis://redis:6379/0
```

- 实测结果：
  - `redis-cli ping` 返回 `PONG`
  - `verify_redis_connection.py` 返回：

```json
{
  "redis_url": "redis://redis:6379/0",
  "ping": true,
  "set_get_delete": true,
  "pubsub": true,
  "success": true
}
```

### 3.3 联调环境

- 联调方式：
  - `docker compose` 启动 `postgres + redis + minio`
  - 使用当前工作树代码通过 `docker compose run -p 8001:8000 api` 启动独立 bench API
  - 启动 Celery worker 承接售后异步任务：`celery -A app.tasks.celery_app.celery_app worker --loglevel=info`
- 健康检查：
  - `http://localhost:8001/healthz` 返回 `{"status":"ok"}`

### 3.4 历史基线结果

- 样本准备：
  - 通过 `scripts/seed_after_sale_benchmark_cases.py` 自动生成 `30` 条独立 `wait_return` 售后样本
  - 样本文件：`artifacts/after_sale_benchmark_cases_run2.json`
- 压测执行：
  - 结果文件：`artifacts/after_sale_return_shipping_benchmark_result_run2.json`
  - 请求总数：`30`
  - 并发数：`10`
  - 成功率：`100%` (`200 x 30`)
  - 总耗时：`1.319s`
  - `QPS`: `22.75`
  - `avg`: `408.35ms`
  - `p50`: `369.05ms`
  - `p95`: `747.90ms`
  - `p99`: `749.10ms`
  - `max`: `749.10ms`
- 说明：
  - 以上数据是“同步版回寄链路”的历史基线，用于对比异步化前后的收益
  - 异步化后请按第 4 节重新执行双模式压测，新的结果文件建议单独输出

### 3.5 异步化后真实压测结果（开发态 bench）

- 测试环境：
  - `agen-api-bench`：当前工作树代码，`http://localhost:8001`
  - `agen-celery-bench`：当前工作树代码对应 Celery worker
  - 依赖：`agen-postgres-1`、`agen-redis-1`、`agen-minio-1`
- 样本文件：
  - `artifacts/after_sale_benchmark_cases_submit_only.json`
  - `artifacts/after_sale_benchmark_cases_submit_to_finished.json`
- 结果文件：
  - `artifacts/after_sale_return_shipping_submit_only.json`
  - `artifacts/after_sale_return_shipping_submit_to_finished.json`

#### A. 仅回寄录入 `submit_only`

- 请求总数：`30`
- 并发数：`10`
- 成功率：`100%`（`200 x 30`）
- 最终状态：`returned x 30`
- 总耗时：`2.070s`
- `QPS`: `14.50`
- `submit_latency_ms.avg`: `648.70ms`
- `submit_latency_ms.p50`: `517.83ms`
- `submit_latency_ms.p95`: `1156.25ms`
- `submit_latency_ms.p99`: `1192.74ms`
- `submit_latency_ms.max`: `1192.74ms`

#### B. 回寄后自动完结 `submit_to_finished`

- 请求总数：`30`
- 并发数：`10`
- 成功率：`100%`（`200 x 30`）
- 最终状态：`finished x 30`
- 超时数：`0`
- 总耗时：`4.173s`
- `QPS`: `7.19`
- 主请求 `submit_latency_ms.avg`: `539.67ms`
- 主请求 `submit_latency_ms.p50`: `560.74ms`
- 主请求 `submit_latency_ms.p95`: `888.40ms`
- 主请求 `submit_latency_ms.p99`: `917.98ms`
- 主请求 `submit_latency_ms.max`: `917.98ms`
- 异步收口 `completion_latency_ms.avg`: `1264.22ms`
- 异步收口 `completion_latency_ms.p50`: `1236.67ms`
- 异步收口 `completion_latency_ms.p95`: `1844.03ms`
- 异步收口 `completion_latency_ms.p99`: `1866.79ms`
- 异步收口 `completion_latency_ms.max`: `1866.79ms`

### 3.6 生产态 bench API + 分段任务链复测结果

- 测试环境：
  - `agen-api-bench`：当前工作树代码，使用 `uvicorn app.main:app --host 0.0.0.0 --port 8000` 启动，无 `--reload`
  - `agen-celery-bench`：当前工作树代码对应 Celery worker
  - `after_sales.process_pipeline` 已拆分为 `process_logistics_sync -> process_refund -> process_finalize`
- 样本文件：
  - `artifacts/after_sale_benchmark_cases_submit_only_prod.json`
  - `artifacts/after_sale_benchmark_cases_submit_to_finished_prod.json`
- 结果文件：
  - `artifacts/after_sale_return_shipping_submit_only_prod.json`
  - `artifacts/after_sale_return_shipping_submit_to_finished_prod.json`

#### A. 仅回寄录入 `submit_only`

- 请求总数：`30`
- 并发数：`10`
- 成功率：`100%`（`200 x 30`）
- 最终状态：`returned x 30`
- 总耗时：`1.914s`
- `QPS`: `15.68`
- `submit_latency_ms.avg`: `596.18ms`
- `submit_latency_ms.p50`: `502.06ms`
- `submit_latency_ms.p95`: `1082.07ms`
- `submit_latency_ms.p99`: `1116.68ms`
- `submit_latency_ms.max`: `1116.68ms`

#### B. 回寄后自动完结 `submit_to_finished`

- 请求总数：`30`
- 并发数：`10`
- 成功率：`100%`（`200 x 30`）
- 最终状态：`finished x 30`
- 超时数：`0`
- 总耗时：`3.549s`
- `QPS`: `8.45`
- 主请求 `submit_latency_ms.avg`: `447.34ms`
- 主请求 `submit_latency_ms.p50`: `509.88ms`
- 主请求 `submit_latency_ms.p95`: `718.95ms`
- 主请求 `submit_latency_ms.p99`: `751.42ms`
- 主请求 `submit_latency_ms.max`: `751.42ms`
- 异步收口 `completion_latency_ms.avg`: `1084.33ms`
- 异步收口 `completion_latency_ms.p50`: `1066.38ms`
- 异步收口 `completion_latency_ms.p95`: `1470.27ms`
- 异步收口 `completion_latency_ms.p99`: `1566.14ms`
- 异步收口 `completion_latency_ms.max`: `1566.14ms`

### 3.7 主请求瘦身 + tuned worker 复测结果

- 优化项：
  - `return-ship` 写接口改为轻量写入查询，避免提交前先加载整套详情关联
  - 提交成功后仅做一次详情回读，并在 eager 测试场景下只对当前售后对象做定点失效刷新
  - `return_shipping` 直接投递 `process_logistics_sync`，减少一跳 `process_pipeline` 路由任务
  - Celery worker 调整为 `concurrency=6`、`prefetch_multiplier=1`、`max_tasks_per_child=100`，并启用 `-O fair`
- 样本文件：
  - `artifacts/after_sale_benchmark_cases_submit_only_tuned.json`
  - `artifacts/after_sale_benchmark_cases_submit_to_finished_tuned.json`
- 结果文件：
  - `artifacts/after_sale_return_shipping_submit_only_tuned.json`
  - `artifacts/after_sale_return_shipping_submit_to_finished_tuned.json`

#### A. 仅回寄录入 `submit_only`

- 请求总数：`30`
- 并发数：`10`
- 成功率：`100%`（`200 x 30`）
- 最终状态：`returned x 30`
- 总耗时：`1.128s`
- `QPS`: `26.59`
- `submit_latency_ms.avg`: `344.44ms`
- `submit_latency_ms.p50`: `248.81ms`
- `submit_latency_ms.p95`: `634.25ms`
- `submit_latency_ms.p99`: `636.02ms`
- `submit_latency_ms.max`: `636.02ms`

#### B. 回寄后自动完结 `submit_to_finished`

- 请求总数：`30`
- 并发数：`10`
- 成功率：`100%`（`200 x 30`）
- 最终状态：`finished x 30`
- 超时数：`0`
- 总耗时：`2.637s`
- `QPS`: `11.38`
- 主请求 `submit_latency_ms.avg`: `228.07ms`
- 主请求 `submit_latency_ms.p50`: `116.26ms`
- 主请求 `submit_latency_ms.p95`: `663.27ms`
- 主请求 `submit_latency_ms.p99`: `671.51ms`
- 主请求 `submit_latency_ms.max`: `671.51ms`
- 异步收口 `completion_latency_ms.avg`: `780.19ms`
- 异步收口 `completion_latency_ms.p50`: `653.03ms`
- 异步收口 `completion_latency_ms.p95`: `1261.32ms`
- 异步收口 `completion_latency_ms.p99`: `1261.37ms`
- 异步收口 `completion_latency_ms.max`: `1261.37ms`

### 3.8 窄字段更新 + 完结后副作用拆分复测结果

- 优化项：
  - `submit_return_shipping()` 改为基于 `status_version` 的窄字段 `UPDATE`，主链路直接写入 `status/flow_status/status_version/inspection` 相关字段
  - 状态变更的日志、通知、事件、事务追踪改为按新版本号单独组包，不再依赖 ORM 整对象脏写
  - `finalize_after_sale()` 改为优先完成“退款成功 -> 标记 finished”，再把库存回补、补发单创建、补偿券发放、维修完成日志后移到 `process_finalize_side_effects`
  - 新增 `finalize_side_effects` 事务追踪分支，作为完结后副作用的幂等标记
- SQL 抽样：
  - 在 SQLite eager 测试环境下，对未签收 `return-ship` 请求采样仍为 `19` 条语句：`SELECT 15 / UPDATE 2 / INSERT 2`
  - 其中主要查询目标仍集中在 `after_sales`、鉴权用户与最终详情回读，说明主请求剩余成本已更多落在鉴权、提交和响应装配，而不只是 ORM 脏写
- 样本文件：
  - `artifacts/after_sale_benchmark_cases_submit_only_tuned2.json`
  - `artifacts/after_sale_benchmark_cases_submit_to_finished_tuned2.json`
- 结果文件：
  - `artifacts/after_sale_return_shipping_submit_only_tuned2.json`
  - `artifacts/after_sale_return_shipping_submit_to_finished_tuned2.json`

#### A. 仅回寄录入 `submit_only`

- 请求总数：`30`
- 并发数：`10`
- 成功率：`100%`（`200 x 30`）
- 最终状态：`returned x 30`
- 总耗时：`1.011s`
- `QPS`: `29.68`
- `submit_latency_ms.avg`: `308.77ms`
- `submit_latency_ms.p50`: `225.42ms`
- `submit_latency_ms.p95`: `662.43ms`
- `submit_latency_ms.p99`: `681.70ms`
- `submit_latency_ms.max`: `681.70ms`

#### B. 回寄后自动完结 `submit_to_finished`

- 请求总数：`30`
- 并发数：`10`
- 成功率：`100%`（`200 x 30`）
- 最终状态：`finished x 30`
- 超时数：`0`
- 总耗时：`2.740s`
- `QPS`: `10.95`
- 主请求 `submit_latency_ms.avg`: `241.63ms`
- 主请求 `submit_latency_ms.p50`: `217.92ms`
- 主请求 `submit_latency_ms.p95`: `451.41ms`
- 主请求 `submit_latency_ms.p99`: `463.53ms`
- 主请求 `submit_latency_ms.max`: `463.53ms`
- 异步收口 `completion_latency_ms.avg`: `839.55ms`
- 异步收口 `completion_latency_ms.p50`: `773.83ms`
- 异步收口 `completion_latency_ms.p95`: `1102.91ms`
- 异步收口 `completion_latency_ms.p99`: `1160.27ms`
- 异步收口 `completion_latency_ms.max`: `1160.27ms`

### 3.9 轻量鉴权 + 单重详情查询 + refund 队列隔离复测结果

- 优化项：
  - C 端售后接口改用轻量鉴权依赖，仅加载 `id/username/email/phone/status/is_superuser`，不再为 storefront 请求预加载角色权限与安全策略
  - `resolve_customer_for_user()` 的高频读场景补充 `resolve_customer_id_for_user()`，在只需要 `customer_id` 时避免整对象读取
  - C 端/管理端售后详情接口改为“先轻量读取判断是否派发任务，再做一次详情查询返回”，避免原先的双重详情加载
  - `after_sales.process_refund` 与 `payments.retry_failed_refunds` 路由到独立 `after_sales_refund` 队列，并由单独 refund worker 承接
- worker 拓扑：
  - 通用 worker：`queues=celery`，`concurrency=6`
  - refund worker：`queues=after_sales_refund`，`concurrency=2`
- 样本文件：
  - `artifacts/after_sale_benchmark_cases_submit_only_tuned3.json`
  - `artifacts/after_sale_benchmark_cases_submit_to_finished_tuned3.json`
- 结果文件：
  - `artifacts/after_sale_return_shipping_submit_only_tuned3.json`
  - `artifacts/after_sale_return_shipping_submit_to_finished_tuned3.json`

#### A. 仅回寄录入 `submit_only`

- 请求总数：`30`
- 并发数：`10`
- 成功率：`100%`（`200 x 30`）
- 最终状态：`returned x 30`
- 总耗时：`0.966s`
- `QPS`: `31.06`
- `submit_latency_ms.avg`: `290.91ms`
- `submit_latency_ms.p50`: `222.23ms`
- `submit_latency_ms.p95`: `625.16ms`
- `submit_latency_ms.p99`: `626.43ms`
- `submit_latency_ms.max`: `626.43ms`

#### B. 回寄后自动完结 `submit_to_finished`

- 请求总数：`30`
- 并发数：`10`
- 成功率：`100%`（`200 x 30`）
- 最终状态：`finished x 30`
- 超时数：`0`
- 总耗时：`2.502s`
- `QPS`: `11.99`
- 主请求 `submit_latency_ms.avg`: `201.23ms`
- 主请求 `submit_latency_ms.p50`: `154.08ms`
- 主请求 `submit_latency_ms.p95`: `439.70ms`
- 主请求 `submit_latency_ms.p99`: `467.36ms`
- 主请求 `submit_latency_ms.max`: `467.36ms`
- 异步收口 `completion_latency_ms.avg`: `754.68ms`
- 异步收口 `completion_latency_ms.p50`: `681.49ms`
- 异步收口 `completion_latency_ms.p95`: `1055.98ms`
- 异步收口 `completion_latency_ms.p99`: `1071.96ms`
- 异步收口 `completion_latency_ms.max`: `1071.96ms`

### 3.10 窄响应 + 支付连接复用 + finalize 队列实验结果

- 优化项：
  - `PUT /after-sales/{id}/return-ship` 改为返回轻量确认响应，不再序列化整份 `AfterSaleDetailResponse`
  - 支付网关 `httpx.Client` 改为按 `channel + gateway_base_url + timeout` 共享复用，避免每次退款/查询/关单新建连接
  - 新增 `after_sales_finalize` 队列，将 `process_finalize` 与通用任务、refund 任务隔离
- 样本文件：
  - `artifacts/after_sale_benchmark_cases_submit_only_tuned4.json`
  - `artifacts/after_sale_benchmark_cases_submit_to_finished_tuned4.json`
- 结果文件：
  - `artifacts/after_sale_return_shipping_submit_only_tuned4.json`
  - `artifacts/after_sale_return_shipping_submit_to_finished_tuned4.json`

#### A. 仅回寄录入 `submit_only`

- 请求总数：`30`
- 并发数：`10`
- 成功率：`100%`（`200 x 30`）
- 最终状态：`returned x 30`
- 总耗时：`0.823s`
- `QPS`: `36.47`
- `submit_latency_ms.avg`: `249.95ms`
- `submit_latency_ms.p50`: `174.75ms`
- `submit_latency_ms.p95`: `571.30ms`
- `submit_latency_ms.p99`: `571.34ms`
- `submit_latency_ms.max`: `571.34ms`

#### B. 回寄后自动完结 `submit_to_finished`

- 请求总数：`30`
- 并发数：`10`
- 成功率：`100%`（`200 x 30`）
- 最终状态：`finished x 30`
- 超时数：`0`
- 总耗时：`2.527s`
- `QPS`: `11.87`
- 主请求 `submit_latency_ms.avg`: `178.03ms`
- 主请求 `submit_latency_ms.p50`: `109.01ms`
- 主请求 `submit_latency_ms.p95`: `420.13ms`
- 主请求 `submit_latency_ms.p99`: `424.48ms`
- 主请求 `submit_latency_ms.max`: `424.48ms`
- 异步收口 `completion_latency_ms.avg`: `769.44ms`
- 异步收口 `completion_latency_ms.p50`: `670.71ms`
- 异步收口 `completion_latency_ms.p95`: `1176.29ms`
- 异步收口 `completion_latency_ms.p99`: `1183.97ms`
- 异步收口 `completion_latency_ms.max`: `1183.97ms`

### 3.11 finalize 与 finalize-side-effects 分队列复测结果

- 优化项：
  - `process_finalize` 独占 `after_sales_finalize` 队列
  - `process_finalize_side_effects` 下沉到独立 `after_sales_finalize_side_effects` 队列，避免与真正负责打 `finished` 的任务争抢 worker 槽位
  - finalize worker 并发从 `2` 提到 `3`
- 样本文件：
  - `artifacts/after_sale_benchmark_cases_submit_to_finished_tuned5.json`
- 结果文件：
  - `artifacts/after_sale_return_shipping_submit_to_finished_tuned5.json`

#### A. 回寄后自动完结 `submit_to_finished`

- 请求总数：`30`
- 并发数：`10`
- 成功率：`100%`（`200 x 30`）
- 最终状态：`finished x 30`
- 超时数：`0`
- 总耗时：`2.464s`
- `QPS`: `12.18`
- 主请求 `submit_latency_ms.avg`: `178.94ms`
- 主请求 `submit_latency_ms.p50`: `97.09ms`
- 主请求 `submit_latency_ms.p95`: `428.94ms`
- 主请求 `submit_latency_ms.p99`: `431.02ms`
- 主请求 `submit_latency_ms.max`: `431.02ms`
- 异步收口 `completion_latency_ms.avg`: `750.70ms`
- 异步收口 `completion_latency_ms.p50`: `679.29ms`
- 异步收口 `completion_latency_ms.p95`: `1046.57ms`
- 异步收口 `completion_latency_ms.p99`: `1085.77ms`
- 异步收口 `completion_latency_ms.max`: `1085.77ms`

### 3.12 收口链分阶段耗时埋点 + 轮询影响量化

- 新增能力：
  - benchmark 样本文件会附带 `admin_token`，便于压测脚本自动拉取事务追踪
  - `after_sales.process_logistics_sync / process_refund / process_finalize / process_finalize_side_effects` 会写入阶段 trace，记录 `queue_wait_ms`、`duration_ms`、`started_at`、`finished_at`
  - benchmark 输出新增 `poll_interval_seconds`、`poll_rounds`、`pipeline_stage_metrics`
- 说明：
  - `completion_latency` 的统计口径是“从提交回寄开始，到 benchmark 轮询第一次观察到 `finished` 为止”
  - `finalize_side_effects` 发生在 `finished` 之后，不属于 `completion_latency` 的关键路径，但会反映后台收尾压力

#### A. 轮询 `0.5s`

- 样本文件：`artifacts/after_sale_benchmark_cases_trace_poll_05.json`
- 结果文件：`artifacts/after_sale_return_shipping_trace_poll_05.json`
- 主请求 `submit_latency_ms.p99`: `482.10ms`
- 异步收口 `completion_latency_ms.p99`: `1103.47ms`
- 关键阶段 `p99`：
  - `logistics_sync.total_ms`: `8.28ms`
  - `refund.total_ms`: `138.38ms`
  - `finalize.total_ms`: `90.33ms`
  - 关键链合计约 `236.99ms`
- 结论：
  - `submit p99 + 关键链 p99` 约为 `719.09ms`
  - 与 `completion p99 1103.47ms` 之间仍有约 `384ms` 差值，说明 `0.5s` 轮询窗口明显放大了观测结果

#### B. 轮询 `0.2s`

- 样本文件：`artifacts/after_sale_benchmark_cases_trace_poll_02.json`
- 结果文件：`artifacts/after_sale_return_shipping_trace_poll_02.json`
- 主请求 `submit_latency_ms.p99`: `413.34ms`
- 异步收口 `completion_latency_ms.p99`: `796.18ms`
- 关键阶段 `p99`：
  - `logistics_sync.total_ms`: `4.43ms`
  - `refund.total_ms`: `39.27ms`
  - `finalize.total_ms`: `23.86ms`
  - 关键链合计约 `67.56ms`
- 结论：
  - `submit p99 + 关键链 p99` 约为 `480.90ms`
  - `completion p99` 直接降到 `< 1000ms`，表明上一轮超标的很大一部分来自 benchmark 轮询口径，而不是服务端执行本身

#### C. 轮询 `0.1s`

- 样本文件：`artifacts/after_sale_benchmark_cases_trace_poll_01.json`
- 结果文件：`artifacts/after_sale_return_shipping_trace_poll_01.json`
- 主请求 `submit_latency_ms.p99`: `307.89ms`
- 异步收口 `completion_latency_ms.p99`: `598.15ms`
- `poll_rounds.p99`: `2`
- 关键阶段 `p99`：
  - `logistics_sync.total_ms`: `15.80ms`
  - `refund.total_ms`: `39.47ms`
  - `finalize.total_ms`: `26.73ms`
  - 关键链合计约 `82.00ms`
- 结论：
  - `completion p99` 继续显著下降，说明在当前链路下，benchmark 轮询粒度已经成为主导因素之一
  - 继续把轮询压得更细会继续改善观测值，但会逐步偏离真实客户端成本与系统负载之间的平衡点

### 3.13 完成态通知替代轮询方案验证

- 方案补充：
  - API 进程启动时新增 Redis Pub/Sub -> WebSocket 桥，订阅 `after_sale:events` 并转发到现有 `/api/ws/store/orders`
  - 售后 `status_changed` 与 `notification` 统一先发 Redis，再由 API 进程桥接到 WebSocket，避免 worker 进程直接向自身内存里的连接管理器广播
  - benchmark 新增 `--completion-source websocket`，改为“等待 `after_sale.status_changed` 且 `detail.status=finished`”替代轮询
- 样本文件：
  - `artifacts/after_sale_benchmark_cases_ws_notify.json`
  - `artifacts/after_sale_benchmark_cases_poll_02_control.json`
- 结果文件：
  - `artifacts/after_sale_return_shipping_ws_notify.json`
  - `artifacts/after_sale_return_shipping_poll_02_control.json`

#### A. WebSocket 完成态通知

- `completion_source`: `websocket`
- 请求总数：`30`
- 并发数：`10`
- 成功率：`100%`（`200 x 30`）
- 最终状态：`finished x 30`
- `QPS`: `17.34`
- 主请求 `submit_latency_ms.p99`: `432.20ms`
- 通知完成 `completion_latency_ms.p99`: `722.04ms`
- 关键阶段 `p99`：
  - `logistics_sync.total_ms`: `83.47ms`
  - `refund.total_ms`: `154.13ms`
  - `finalize.total_ms`: `60.22ms`
- 结论：
  - 在不依赖轮询的情况下，完成态可见时间稳定低于 `< 1000ms`
  - 这条口径更接近真实“服务端完成后即时通知客户端”的最终形态

#### B. 轮询 `0.2s` 控制组

- `completion_source`: `polling`
- 请求总数：`30`
- 并发数：`10`
- 成功率：`100%`（`200 x 30`）
- 最终状态：`finished x 30`
- `QPS`: `15.24`
- 主请求 `submit_latency_ms.p99`: `465.99ms`
- 轮询完成 `completion_latency_ms.p99`: `843.84ms`
- `poll_observation_delay_ms.p99`: `985.0ms`
- 结论：
  - 即便把轮询压到 `0.2s`，观测值仍显著高于 WebSocket 通知
  - 差值主要来自“状态已完成，但客户端还在等下一次轮询观察”

## 4. 压测执行说明

### 4.1 前置条件

- 已启动后端 API，且 `REDIS_URL` 可用
- 已准备一批处于 `wait_return` 状态的售后单
- 建议使用样本脚本自动生成压测用例文件

### 4.2 执行命令

```bash
docker exec agen-api-bench python scripts/seed_after_sale_benchmark_cases.py \
  --base-url http://localhost:8000 \
  --count 30 \
  --output artifacts/after_sale_benchmark_cases_submit_only_prod.json

# 仅回寄录入：运单不会触发 mock 签收，主要衡量主请求耗时
python scripts/benchmark_after_sale_return_shipping.py \
  --base-url http://localhost:8001 \
  --cases-file artifacts/after_sale_benchmark_cases_submit_only_prod.json \
  --concurrency 10 \
  --mode submit_only \
  --output artifacts/after_sale_return_shipping_submit_only_prod.json

docker exec agen-api-bench python scripts/seed_after_sale_benchmark_cases.py \
  --base-url http://localhost:8000 \
  --count 30 \
  --output artifacts/after_sale_benchmark_cases_submit_to_finished_prod.json

# 回寄后自动完结：运单会触发 mock 签收，并统计异步收口到 finished 的耗时
python scripts/benchmark_after_sale_return_shipping.py \
  --base-url http://localhost:8001 \
  --cases-file artifacts/after_sale_benchmark_cases_submit_to_finished_prod.json \
  --concurrency 10 \
  --mode submit_to_finished \
  --poll-interval-seconds 0.2 \
  --output artifacts/after_sale_return_shipping_submit_to_finished_prod.json

# 完成态通知验证：通过 WebSocket 等待 after_sale.status_changed(status=finished)
python scripts/benchmark_after_sale_return_shipping.py \
  --base-url http://localhost:8001 \
  --cases-file artifacts/after_sale_benchmark_cases_submit_to_finished_prod.json \
  --concurrency 10 \
  --mode submit_to_finished \
  --completion-source websocket \
  --output artifacts/after_sale_return_shipping_submit_to_finished_ws.json
```

### 4.3 输出字段

- `total_requests`：总请求数
- `concurrency`：并发数
- `qps`：吞吐
- `completion_source`：完成态检测来源，支持 `polling` 或 `websocket`
- `poll_interval_seconds`：`submit_to_finished` 模式使用的轮询间隔
- `submit_latency_ms.p50/p95/p99/max`：主请求延迟分位
- `completion_latency_ms.p50/p95/p99/max`：异步收口到 `finished` 的端到端延迟分位，仅 `submit_to_finished` 模式输出
- `poll_rounds`：轮询次数分布，仅 `submit_to_finished` 模式输出
- `pipeline_stage_metrics.<stage>.queue_wait_ms/duration_ms/total_ms`：异步阶段排队、执行和总耗时分位
- `status_codes`：接口返回码分布
- `final_statuses`：售后最终状态分布
- `failures`：失败摘要

## 5. 验收标准

- `P99 <= 500ms`
- 不出现数据库死锁
- 不出现状态回退或非法状态漂移
- 事务追踪页能看到对应 `status_update / refund / notify` 等分支记录

## 6. 建议记录模板

| 场景 | requests | concurrency | p50 | p95 | p99 | max | 结论 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 同步版历史基线.submit_latency | 30 | 10 | 369.05ms | 747.90ms | 749.10ms | 749.10ms | 未达标 |
| 异步版.submit_only.submit_latency | 30 | 10 | 517.83ms | 1156.25ms | 1192.74ms | 1192.74ms | 未达标 |
| 异步版.submit_to_finished.submit_latency | 30 | 10 | 560.74ms | 888.40ms | 917.98ms | 917.98ms | 未达标 |
| 异步版.submit_to_finished.completion_latency | 30 | 10 | 1236.67ms | 1844.03ms | 1866.79ms | 1866.79ms | 未达标 |
| 生产态.submit_only.submit_latency | 30 | 10 | 502.06ms | 1082.07ms | 1116.68ms | 1116.68ms | 未达标 |
| 生产态.submit_to_finished.submit_latency | 30 | 10 | 509.88ms | 718.95ms | 751.42ms | 751.42ms | 接近历史基线，仍未达标 |
| 生产态.submit_to_finished.completion_latency | 30 | 10 | 1066.38ms | 1470.27ms | 1566.14ms | 1566.14ms | 未达标 |
| tuned.submit_only.submit_latency | 30 | 10 | 248.81ms | 634.25ms | 636.02ms | 636.02ms | 明显改善，仍略高于目标 |
| tuned.submit_to_finished.submit_latency | 30 | 10 | 116.26ms | 663.27ms | 671.51ms | 671.51ms | 明显改善，仍略高于目标 |
| tuned.submit_to_finished.completion_latency | 30 | 10 | 653.03ms | 1261.32ms | 1261.37ms | 1261.37ms | 显著下降，仍未达标 |
| tuned2.submit_only.submit_latency | 30 | 10 | 225.42ms | 662.43ms | 681.70ms | 681.70ms | 吞吐继续提升，尾延迟波动仍在 |
| tuned2.submit_to_finished.submit_latency | 30 | 10 | 217.92ms | 451.41ms | 463.53ms | 463.53ms | 达标 |
| tuned2.submit_to_finished.completion_latency | 30 | 10 | 773.83ms | 1102.91ms | 1160.27ms | 1160.27ms | 继续下降，仍未达标 |
| tuned3.submit_only.submit_latency | 30 | 10 | 222.23ms | 625.16ms | 626.43ms | 626.43ms | 继续改善，仍略高于目标 |
| tuned3.submit_to_finished.submit_latency | 30 | 10 | 154.08ms | 439.70ms | 467.36ms | 467.36ms | 达标 |
| tuned3.submit_to_finished.completion_latency | 30 | 10 | 681.49ms | 1055.98ms | 1071.96ms | 1071.96ms | 继续下降，仍未达标 |
| tuned4.submit_only.submit_latency | 30 | 10 | 174.75ms | 571.30ms | 571.34ms | 571.34ms | 显著改善，逼近目标 |
| tuned4.submit_to_finished.submit_latency | 30 | 10 | 109.01ms | 420.13ms | 424.48ms | 424.48ms | 达标 |
| tuned4.submit_to_finished.completion_latency | 30 | 10 | 670.71ms | 1176.29ms | 1183.97ms | 1183.97ms | 主请求改善，但收口回退 |
| tuned5.submit_to_finished.submit_latency | 30 | 10 | 97.09ms | 428.94ms | 431.02ms | 431.02ms | 达标 |
| tuned5.submit_to_finished.completion_latency | 30 | 10 | 679.29ms | 1046.57ms | 1085.77ms | 1085.77ms | 再次收敛，仍略高于 1000ms |
| trace.poll0.5.submit_to_finished.completion_latency | 30 | 10 | 674.11ms | 1099.92ms | 1103.47ms | 1103.47ms | 0.5s 轮询口径下仍略高于 1000ms |
| trace.poll0.2.submit_to_finished.completion_latency | 30 | 10 | 479.77ms | 757.91ms | 796.18ms | 796.18ms | 达成 `<1000ms` |
| trace.poll0.1.submit_to_finished.completion_latency | 30 | 10 | 400.51ms | 581.12ms | 598.15ms | 598.15ms | 达成 `<1000ms`，但口径更激进 |
| notify.websocket.submit_to_finished.completion_latency | 30 | 10 | 387.06ms | 618.15ms | 722.04ms | 722.04ms | 达成 `<1000ms`，且更贴近真实通知链路 |
| notify.poll0.2.submit_to_finished.completion_latency | 30 | 10 | 447.36ms | 832.33ms | 843.84ms | 843.84ms | 达成 `<1000ms`，但仍受轮询观察窗口影响 |

## 7. 结论

- 本轮已经完成：
  - `sync_return_logistics()`、自动质检、退款收口异步化
  - 审计日志、通知推送、事务分支记录异步化
  - benchmark 拆分为 `submit_only` 与 `submit_to_finished`
  - bench API 已切到无 `--reload` 的生产态启动
  - `after_sales.process_pipeline` 已细分为物流同步、退款、完结三段任务链
  - `return-ship` 已切到轻量写入查询 + 单次详情回读
  - worker 已按 `concurrency=6 / prefetch=1 / max_tasks_per_child=100 / -O fair` 复测
  - `submit_return_shipping()` 已改为窄字段更新
  - `finalize_after_sale()` 已拆成“先 finished，后副作用任务”
  - C 端售后接口已切到轻量鉴权依赖与 `customer_id` 快路径
  - refund 任务已隔离到独立 `after_sales_refund` 队列
  - `return-ship` 已切到轻量确认响应
  - 支付网关客户端已改为共享连接复用
  - `process_finalize` 与 `process_finalize_side_effects` 已拆到独立队列
  - benchmark 已支持自动拉阶段 trace 并输出阶段排队/执行耗时
  - API 进程已新增售后 Redis 事件到 WebSocket 的桥接
  - benchmark 已支持 `completion_source=websocket`
- 本次真实对比结论：
  - 历史同步基线 `submit_latency_ms.p99 = 749.10ms`
  - 当前异步版 `submit_only.submit_latency_ms.p99 = 1192.74ms`
  - 当前异步版 `submit_to_finished.submit_latency_ms.p99 = 917.98ms`
  - 当前异步版 `submit_to_finished.completion_latency_ms.p99 = 1866.79ms`
  - 当前生产态 `submit_only.submit_latency_ms.p99 = 1116.68ms`
  - 当前生产态 `submit_to_finished.submit_latency_ms.p99 = 751.42ms`
  - 当前生产态 `submit_to_finished.completion_latency_ms.p99 = 1566.14ms`
  - 当前 tuned `submit_only.submit_latency_ms.p99 = 636.02ms`
  - 当前 tuned `submit_to_finished.submit_latency_ms.p99 = 671.51ms`
  - 当前 tuned `submit_to_finished.completion_latency_ms.p99 = 1261.37ms`
  - 当前 tuned2 `submit_only.submit_latency_ms.p99 = 681.70ms`
  - 当前 tuned2 `submit_to_finished.submit_latency_ms.p99 = 463.53ms`
  - 当前 tuned2 `submit_to_finished.completion_latency_ms.p99 = 1160.27ms`
  - 当前 tuned3 `submit_only.submit_latency_ms.p99 = 626.43ms`
  - 当前 tuned3 `submit_to_finished.submit_latency_ms.p99 = 467.36ms`
  - 当前 tuned3 `submit_to_finished.completion_latency_ms.p99 = 1071.96ms`
  - 当前 tuned4 `submit_only.submit_latency_ms.p99 = 571.34ms`
  - 当前 tuned4 `submit_to_finished.submit_latency_ms.p99 = 424.48ms`
  - 当前 tuned4 `submit_to_finished.completion_latency_ms.p99 = 1183.97ms`
  - 当前 tuned5 `submit_to_finished.submit_latency_ms.p99 = 431.02ms`
  - 当前 tuned5 `submit_to_finished.completion_latency_ms.p99 = 1085.77ms`
  - 当前 trace.poll0.5 `submit_to_finished.completion_latency_ms.p99 = 1103.47ms`
  - 当前 trace.poll0.2 `submit_to_finished.completion_latency_ms.p99 = 796.18ms`
  - 当前 trace.poll0.1 `submit_to_finished.completion_latency_ms.p99 = 598.15ms`
  - 当前 notify.websocket `submit_to_finished.completion_latency_ms.p99 = 722.04ms`
  - 当前 notify.poll0.2 `submit_to_finished.completion_latency_ms.p99 = 843.84ms`
- 结论判断：
  - 窄响应对主请求收益最明显：`submit_only.submit_latency_ms.p99` 进一步从 `626.43ms` 压到 `571.34ms`，`submit_to_finished.submit_latency_ms.p99` 压到 `424.48ms`
  - 单独引入 finalize 队列时，`completion_latency_ms.p99` 一度回退到 `1183.97ms`，说明 `process_finalize_side_effects` 与 `process_finalize` 共享 finalize 队列会带来排队竞争
  - 将 finalize 与 finalize-side-effects 再次拆分后，`completion_latency_ms.p99` 回落到 `1085.77ms`，但距离 `< 1000ms` 仍差最后约 `85ms`
  - 引入阶段埋点后可以确认：`logistics_sync + refund + finalize` 的关键链 `p99` 只在几十到两百多毫秒级，远低于此前 `completion p99 > 1000ms` 的观测值
  - 当 benchmark 轮询从 `0.5s` 收紧到 `0.2s` 时，`completion_latency_ms.p99` 从 `1103.47ms` 直接降到 `796.18ms`，已经达到 `< 1000ms` 目标
  - 用 WebSocket 完成态通知替代轮询后，`completion_latency_ms.p99` 进一步稳定在 `722.04ms`，比 `polling 0.2s` 控制组再低约 `121.8ms`
- 原因推断：
  - 主请求这一轮的新增收益主要来自“窄响应”，证明 `AfterSaleDetailResponse` 的序列化与关联装配确实是上一阶段的主要尾延迟来源
  - 支付连接复用在本地 mock/沙箱退款路径里收益不明显，但对于真实远端退款网关调用应能减少 TCP/TLS 建连成本
  - 当前收口链真正的服务端执行成本已经不再是主要瓶颈，剩余差距主要来自 benchmark 轮询观察窗口
  - 原先“worker 直接广播 WebSocket”在多进程部署下无效，必须通过 Redis channel 回到 API 进程后再广播，通知方案才能真实成立
- 下一步优化建议：
  - 若客户端允许接入 WebSocket 完成态通知，当前方案已验证可稳定达到 `< 1000ms`
  - 若仍需保留轮询兜底，建议把默认轮询口径维持在 `0.2s`，同时把通知作为优先通道
  - 下一步更值得做的是 storefront 售后详情/列表页真正消费 `after_sale.status_changed`，而不是继续堆 worker 并发
