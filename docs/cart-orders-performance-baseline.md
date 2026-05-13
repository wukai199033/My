# 购物车订单性能基准报告

## 当前交付

- 已新增购物车订单查询索引：`customer_id + status + updated_at`
- 已提供压测脚本：`scripts/benchmark_cart_orders.py`
- 当前仓库内未包含稳定的 1k QPS 专用压测环境，本报告先交付脚本与指标模板

## 推荐压测命令

```bash
python scripts/benchmark_cart_orders.py --base-url http://localhost:8000 --token <ADMIN_TOKEN> --requests 1000 --concurrency 100
```

## 关注指标

- `latency_ms.p99 <= 200`
- `status_codes.200 == total_requests`
- CPU 占用 `< 60%`
- 内存无持续增长

## 环境记录模板

- API 服务地址：
- 数据库规模：
- 购物车订单总量：
- 压测机规格：
- 服务部署方式：

## 结果记录模板

- 总请求数：
- 并发度：
- QPS：
- P50：
- P95：
- P99：
- CPU 峰值：
- 内存峰值：
- 是否满足目标：
