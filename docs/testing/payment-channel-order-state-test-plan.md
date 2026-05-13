# 支付渠道切换与订单状态管理测试方案

## 目标
- 覆盖支付渠道激活切换、双渠道面板选择、订单状态隔离、用户取消订单、管理端同步刷新。
- 将可自动化部分落到 `pytest + Vitest + Playwright`，将跨平台/真机/性能压测保留为执行手册。

## 自动化测试矩阵
| 场景 | 自动化层 | 文件 |
| --- | --- | --- |
| 激活微信后直连微信、切换支付宝后同会话感知 | Playwright | `frontend/storefront/tests/e2e/payment-channel-switching.spec.ts` |
| 双渠道激活时展示选择面板，且只展示已激活渠道 | Playwright | `frontend/storefront/tests/e2e/payment-channel-switching.spec.ts` |
| 渠道激活切换、旧渠道失效保护 | Pytest | `tests/test_payment_channel_and_order_state.py` |
| completed / cancelled / paid+shipped 列表隔离、搜索、排序 | Pytest | `tests/test_payment_channel_and_order_state.py` |
| 待支付取消订单幂等、客户端移除、管理端可见 | Pytest | `tests/test_payment_channel_and_order_state.py` |
| 管理端订单页服务端分页/搜索/排序 + 2 秒轮询 | 代码改造 + 构建验证 | `frontend/admin/src/App.tsx` |

## 手工验证矩阵
| 场景 | 环境 | 次数 | 结果记录 |
| --- | --- | --- | --- |
| 支付渠道单激活直连 | Windows Chrome / macOS Safari / iOS WKWebView / Android Chrome | 30 次 | 记录跳转耗时、是否出现错误渠道 |
| 双渠道选择面板 | 同上 | 30 次 | 记录面板展示内容、进入收银台耗时 |
| 取消订单实时同步 | 同上 | 30 次 | 记录客户端与管理端状态一致时间差 |
| 1000 笔订单分页 | Windows Chrome / Android Chrome | 10 次 | 记录首屏请求时延与分页耗时 |

## 支付渠道切换步骤
- 单渠道直连：先关闭非目标渠道，再仅激活目标渠道；验证 `/payment-configs/binding/active` 只返回该渠道。
- 同会话切换：在不刷新客户端页面的情况下，后台执行“关闭微信 -> 激活支付宝”或反向操作，再次点击支付并确认客户端使用最新渠道。
- 双渠道面板：同时激活微信与支付宝；验证客户端弹出选择面板，且面板内容与激活列表严格一致。

## 通过标准映射
- 支付渠道跳转耗时 `<= 1.5s`
  - 自动化：Playwright 记录点击到 `payOrder` 请求完成耗时
  - 手工：浏览器 Performance + HAR 采样
- 渠道切换后 `3s` 内客户端感知
  - 自动化：切换激活配置后直接重复点击支付并断言新渠道
- 订单状态变更后两端同步差 `<= 2s`
  - 自动化：管理端订单页 `2s` 轮询；客户端依赖进入页重载/轮询
- 1000 笔数据分页加载 `<= 500ms`
  - 手工：批量造数 + 浏览器 network/trace 记录
- 取消订单接口幂等
  - 自动化：连续两次调用取消接口，断言响应一致、库存不重复回滚

## 当前自动化命令
```bash
python -m pytest tests/test_payment_channel_and_order_state.py
cd frontend/storefront && npm run test:e2e -- tests/e2e/payment-channel-switching.spec.ts
cd frontend/storefront && npm run type-check
cd frontend/admin && npm run build
```

## 已知限制
- Playwright 当前验证的是“支付渠道选择与发起请求”链路，不是第三方原生收银台真支付。
- 当前仓库未配置跨平台云真机；iOS WKWebView / macOS Safari / Android Chrome 的 30 次重复验证需通过外部测试设备池执行。
- 1000 笔大数据量与多终端 100% 通过率属于环境级验证，需要独立压测/真机流水线支持。
