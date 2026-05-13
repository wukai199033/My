# 管理端客服未读气泡实时联动方案

## 目标

- 解决管理端客服未读气泡需要手动刷新才能消失的问题
- 在左侧菜单 `客服中心` 展示全局未读总数
- 让会话已读状态、会话列表气泡、菜单总气泡保持实时联动
- 在网络中断恢复、页面切换、切换账号后自动完成状态补偿

## 状态管理方案

- 前端以 React Query 作为单一缓存层，统一维护两类数据：
  - `customer-service-conversations`：会话列表及每个会话的 `unread_count`
  - `customer-service-unread-summary`：菜单总气泡统计
- 新增 `frontend/admin/src/customerServiceUnread.tsx`，集中封装以下操作：
  - 服务端未读汇总回填 `replaceUnreadSummaryCache()`
  - 实时消息推送更新 `patchConversationRealtimeState()`
  - 打开会话后的本地即时清零 `markConversationAsReadInCache()`
- `CustomerServicePage.tsx` 与 `App.tsx` 共用同一份未读缓存键，避免页面内和菜单栏各自维护状态导致漂移

## 实时同步机制

- 当前方案采用 `WebSocket + 3 秒轮询兜底`：
  - 会话详情页继续使用 `/ws/cs/{conversation_id}` 接收实时消息
  - 菜单总气泡通过 `/api/cs/unread-summary` 每 3 秒轮询一次
  - 会话列表查询也同步调整为 3 秒轮询，保证非当前会话未读数在 3 秒内收敛
- 已读联动规则：
  - 用户点击进入会话时，前端立即本地清除对应会话气泡
  - 后端 `GET /api/cs/conversations/{id}/messages` 继续作为已读确认入口，服务端将消息 `is_read=true` 并清空会话 `unread_count`
  - 当前会话收到实时客户消息时，如果客服 WebSocket 已在线，服务端直接将该消息标记为已读并保持未读总数不增长

## 接口设计

### 1. 新增未读汇总接口

- 路径：`GET /api/cs/unread-summary`
- 权限：`customer_service:read`
- 响应：

```json
{
  "total_unread": 3,
  "unread_conversation_count": 2,
  "by_conversation": {
    "101": 2,
    "108": 1
  },
  "updated_at": "2026-05-12T10:00:00Z"
}
```

### 2. 已有接口联动点

- `GET /api/cs/conversations/{id}/messages`
  - 拉取消息时自动标记已读
  - 触发未读汇总缓存失效
- `POST /api/cs/conversations/{id}/messages`
  - 客户发消息且当前会话存在客服实时连接时，直接标记为已读
  - 否则递增 `conversation.unread_count`
  - 触发未读汇总缓存失效

## 性能优化策略

- 后端引入 Redis 缓存键 `cs:unread-summary`
- 汇总缓存内容包含：
  - 未读总数
  - 有未读的会话数
  - 会话维度未读映射
  - 更新时间
- 缓存 TTL 为 30 秒，但在以下场景立即失效，因此通常不会等待 TTL 自然过期：
  - 客户发送新消息
  - 客服查看会话并标记已读
- 前端本地缓存命中后可直接更新菜单角标，无需重复遍历会话列表做求和
- 轮询周期固定为 3 秒，满足实时性要求且避免高频全量计算

## 异常恢复策略

- 前端监听 `online`、`pageshow`、`visibilitychange`
- 当网络恢复或页面重新可见时，立即触发：
  - 会话列表刷新
  - 未读汇总刷新
  - 当前会话消息刷新
- WebSocket 断开后继续沿用指数退避重连
- 即使实时链路短暂失败，3 秒轮询也会完成状态补偿

## 测试覆盖

- 前端
  - `CustomerServicePage.test.tsx`
    - WebSocket 收发消息
    - 新消息后自动滚动
    - 网络恢复后自动同步未读状态
  - `customerServiceUnread.test.tsx`
    - 会话级未读缓存更新
    - 打开会话后即时清零
    - 菜单角标渲染
- 后端
  - `tests/test_customer_service.py`
    - 未读汇总接口返回正确统计
    - 查看会话后未读汇总归零
    - 客服实时在线查看时，客户新消息直接标记已读

## 关键文件

- `frontend/admin/src/customerServiceUnread.tsx`
- `frontend/admin/src/pages/CustomerServicePage.tsx`
- `frontend/admin/src/App.tsx`
- `frontend/admin/src/api.ts`
- `app/api/v1/customer_service.py`
- `app/services/customer_service.py`
- `tests/test_customer_service.py`

## 后续建议

- 如果后续需要进一步降低轮询压力，可增加“全局客服未读 WebSocket 通道”，让菜单总气泡也走服务端推送
- 如果需要按客服账号维度隔离未读统计，可在汇总接口增加 `assigned_to=me` 视图并单独缓存
