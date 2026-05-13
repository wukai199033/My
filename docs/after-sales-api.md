# 售后模块 API 文档

## 范围

- 用户端售后申请、详情、寄件、举证、取消
- 管理端售后列表、审核、关闭、批量审核、退款、补发、看板
- C 端售后凭证专用上传
- 物流轨迹回调与退款补偿重试

## 用户端接口

### `GET /api/after-sales/meta`

- 权限：已登录用户
- 说明：返回售后原因选项

### `POST /api/after-sales`

- 权限：已登录用户
- 说明：提交售后申请，校验订单归属、订单商品、支付/发货状态、售后时效

### 请求体

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `order_id` | integer | 订单 ID |
| `order_item_id` | integer | 订单商品项 ID |
| `type` | string | `refund_only` / `return_refund` / `exchange` / `reship` / `repair` / `price_guarantee` / `compensation` |
| `reason` | string | 申请原因，1 到 255 字符 |
| `description` | string | 问题描述，可空 |
| `images` | string[] | 凭证图片 URL，最多 9 张 |
| `refund_amount` | number | 申请退款金额，可空 |

### `GET /api/after-sales`

- 权限：已登录用户
- 说明：我的售后列表，支持分页和状态/类型/时间筛选

### 查询参数

| 参数 | 类型 | 说明 |
| --- | --- | --- |
| `page` | integer | 页码，默认 `1` |
| `page_size` | integer | 每页条数，默认 `10`，最大 `100` |
| `status` | string | 售后状态，可空 |
| `type` | string | 售后类型，可空 |
| `start_time` | datetime | 开始时间，可空 |
| `end_time` | datetime | 结束时间，可空 |

### `GET /api/after-sales/{id}`

- 权限：已登录用户
- 说明：售后详情，返回日志、举证、退款记录、退货轨迹、预计到账提示

### `PUT /api/after-sales/{id}/return-ship`

- 权限：已登录用户
- 说明：提交退货物流并触发物流模拟同步

### 请求体

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `return_logistics_company` | string | 退货快递公司 |
| `return_tracking_no` | string | 退货运单号 |

### `POST /api/after-sales/{id}/evidence`

- 权限：已登录用户
- 说明：为售后单追加举证材料

### 请求体

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `type` | string | `image` / `video` |
| `url` | string | 凭证 URL |

### `POST /api/after-sales/{id}/cancel`

- 权限：已登录用户
- 说明：用户主动取消未完结售后

## 售后凭证上传

### `POST /api/store/uploads/after-sale-image`

- 权限：已登录用户
- 说明：上传售后凭证图片，供售后申请页和详情页追加凭证使用

### 上传限制

- 仅支持 `JPEG`、`PNG`、`WEBP`
- 单文件大小不超过 `4 MB`
- 成功后返回 `data.image_url`
- 文件对象存储前缀：`after-sales/`

## 管理端接口

### `GET /api/admin/after-sales/meta`

- 权限：管理员
- 说明：返回售后原因和退货仓库列表

### `GET /api/admin/after-sales/dashboard`

- 权限：`after_sale:dashboard`
- 说明：售后看板聚合数据

### 返回字段

- `summary`：顶部指标卡
- `reason_distribution`：售后原因分布
- `return_rate_trend`：近 7 天售后趋势
- `refund_efficiency`：状态/退款处理分布
- `staff_rankings`：客服处理量排名
- `export_url`：当前筛选条件下的导出地址

### `GET /api/admin/after-sales`

- 权限：`after_sale:read`
- 说明：售后列表，支持分页、状态、类型、处理人、时间范围、关键词过滤，支持 CSV 导出

### 查询参数

| 参数 | 类型 | 说明 |
| --- | --- | --- |
| `page` | integer | 页码，默认 `1` |
| `page_size` | integer | 每页条数，默认 `10`，最大 `200` |
| `status` | string | 售后状态 |
| `type` | string | 售后类型 |
| `handler_id` | integer | 处理人 ID |
| `keyword` | string | 搜索售后单号、订单号、商品、用户 |
| `start_time` | datetime | 开始时间 |
| `end_time` | datetime | 结束时间 |
| `export_csv` | boolean | 设为 `true` 时导出 CSV |

### `GET /api/admin/after-sales/{id}`

- 权限：`after_sale:read`
- 说明：售后详情

### `PUT /api/admin/after-sales/{id}/audit`

- 权限：`after_sale:update`
- 说明：审核单条售后

### 请求体

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `approved` | boolean | 是否通过 |
| `handler_note` | string | 处理备注 |
| `reject_reason` | string | 拒绝原因 |
| `return_warehouse_id` | integer | 退货仓库 ID |
| `compensation_amount` | number | 补偿金额 |
| `coupon_template_id` | integer | 补偿券模板 ID |

### `PUT /api/admin/after-sales/{id}/close`

- 权限：`after_sale:update`
- 说明：强制关闭售后

### `POST /api/admin/after-sales/batch-audit`

- 权限：`after_sale:update`
- 说明：批量通过或批量拒绝售后

### 请求体

```json
{
  "items": [
    {
      "after_sale_id": 1001,
      "approved": true,
      "handler_note": "统一通过并分配默认退货仓"
    }
  ]
}
```

### `POST /api/admin/after-sales/{id}/refund`

- 权限：`after_sale:refund`
- 说明：执行真实退款并生成退款记录；若网关失败会落失败状态与补偿重试信息

### `POST /api/admin/after-sales/{id}/reship`

- 权限：`after_sale:reship`
- 说明：补发或换货出库，支持关联物流公司、发货地址、换货 SKU

### `GET /api/admin/after-sales/{id}/return-label`

- 权限：`after_sale:read`
- 说明：生成退货面单 HTML 预览

## 物流回调接口

### `POST /api/logistics/callbacks/tracking`

- 权限：第三方物流系统
- 说明：接收物流轨迹回调，自动推进退货签收与订单签收状态
- 支持 JSON 直传和表单 `RequestData` 两种形式

## 退款补偿字段

- `retry_count`：当前已重试次数
- `max_retry_count`：最大重试次数
- `next_retry_at`：下次补偿执行时间
- `last_error`：最近一次失败原因

## 状态流转摘要

- `applied`：用户已提交，待审核
- `approved`：审核通过，可进入退款或后续处理
- `wait_return`：待用户寄回
- `returned`：已提交退货物流
- `checking`：仓库签收后质检中
- `finished`：退款、补偿、补发或换货已完成
- `rejected`：审核拒绝
- `closed`：人工关闭或用户取消

## 关键返回字段

- `is_highlighted`：异常或风险高亮
- `risk_summary`：风险摘要
- `return_tracks`：最新物流轨迹
- `refund_records`：退款流水
- `estimated_refund_arrival_text`：预计到账文案
- `handler_name`：当前处理人
