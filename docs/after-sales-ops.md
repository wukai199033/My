# 售后模块运维与联调手册

## 适用范围

- 后端 FastAPI 售后服务
- 管理端 `售后处理` 工作台
- C 端售后申请、详情、寄件、追加凭证

## 启动顺序

1. 执行数据库迁移：`alembic upgrade head`
2. 启动后端：`uvicorn app.main:app --reload`
3. 启动管理端：`cd frontend/admin && npm run dev`
4. 启动 H5 商城：`cd frontend/storefront && npm run dev:h5`

## 基础检查

- 打开 OpenAPI：`/docs`
- 检查用户端路由：`/api/after-sales`
- 检查管理端路由：`/api/admin/after-sales`
- 检查管理端页面：`/service/after-sales`
- 检查售后上传：`POST /api/store/uploads/after-sale-image`
- 检查物流回调：`POST /api/logistics/callbacks/tracking`

## 初始化数据

- 启动时会自动补种默认退货仓和售后原因
- 首次联调建议确认至少存在：
  - 已支付或已发货订单
  - 可登录买家账号
  - 可登录管理员账号
  - 已启用物流公司和发货地址

## 客服操作流程

1. 用户在 C 端提交售后申请并上传售后凭证。
2. 客服进入 `售后处理` 页面查看风险高亮、商品信息和历史售后。
3. 对单条售后执行 `通过` 或 `拒绝`。
4. 对同批次售后可在左侧勾选后使用 `批量通过` 或 `批量拒绝`。
5. 需要退货时打印退货面单，引导用户寄件。
6. 用户提交退货物流后，后台通过轮询或第三方回调同步轨迹并推进到签收/质检。
7. 质检通过后执行真实退款、补发或换货出库。
8. 若退款失败，系统记录失败原因并等待补偿重试。

## 常见联调路径

### 用户端闭环

1. 从订单详情点击 `申请售后`
2. 上传售后凭证
3. 提交售后申请
4. 在售后详情页追加凭证
5. 当状态为 `wait_return` 时提交寄件信息
6. 查看物流轨迹和退款记录

### 管理端闭环

1. 打开 `售后处理工作台`
2. 查看顶部指标卡与图表
3. 使用关键词、状态、类型、时间范围、处理人过滤
4. 选择售后单查看详情、凭证、时间线
5. 执行审核、退款、补发或强制关闭
6. 导出 CSV 做线下复核

## 上传接口说明

- 售后申请页和详情页都应使用 `after-sale-image` 专用上传接口
- 上传失败优先检查：
  - 登录态是否有效
  - 文件 MIME 是否为 `image/jpeg`、`image/png`、`image/webp`
  - 图片大小是否超过 `4 MB`
  - 对象存储驱动和公开访问路径是否正确

## 风控与异常排查

- 列表出现 `风险` 标签时，优先查看：
  - 同用户历史售后
  - 驳回记录
  - 风险摘要和系统备注
- 若售后停留在 `wait_return`：
  - 检查用户是否已提交退货物流
  - 检查物流轮询任务或第三方回调是否正常推进
- 若退款未完成：
  - 检查退款记录是否生成
  - 检查订单支付渠道与退款金额是否匹配
  - 检查 `last_error`、`retry_count` 与 `next_retry_at`

## 回归建议

- 后端回归：`pytest tests/test_after_sales.py tests/test_after_sales_integrations.py -q`
- 上传回归：`pytest tests/test_reviews_feedback.py -q`
- 管理端构建：`cd frontend/admin && npm run build`
- 商城 H5 构建：`cd frontend/storefront && npm run build:h5`

## 上线前确认

- 已执行最新 Alembic 迁移
- 默认退货仓存在且地址正确
- RBAC 权限已包含售后读写、退款、补发、看板权限
- 管理端可访问售后工作台
- C 端售后上传返回的图片 URL 可公网访问
- 物流回调密钥和物流查询商户配置已填写
- 退款补偿任务已纳入 Celery 调度
