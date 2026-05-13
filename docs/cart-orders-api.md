# 购物车订单模块接口说明

本模块围绕“已加购物车但未完成交易”的后台管理闭环实现，完整 OpenAPI 以运行中的 `/openapi.json` 为准。

## 数据模型

- 表：`cart_items`
- 新增字段：
  - `status`: `cart | checked_out`
  - `checkout_order_id`: 关联已结算生成的标准订单
- 索引：
  - `idx_cart_items_customer_status_updated_at`
  - `idx_cart_items_customer_product_sku_status`
- 表：`favorite_items`
- 索引：
  - `idx_favorite_items_customer_updated_at`
  - `idx_favorite_items_customer_product_sku`

## REST API

### `GET /api/cart-orders`

后台分页查询购物车订单聚合列表。

查询参数：

- `customer_id`: 可选，按客户 ID 精确筛选
- `keyword`: 可选，按客户名称、商品名称、SKU 搜索
- `start_time`: 可选，更新时间起始
- `end_time`: 可选，更新时间结束
- `page`: 页码，最小为 `1`
- `page_size`: 每页条数，范围 `1-100`

返回字段：

- `customer_id`
- `status`
- `created_at`
- `updated_at`
- `total_quantity`
- `total_amount`
- `user`
  - `customer_id`
  - `customer_name`
  - `phone`：后台脱敏
  - `email`：后台脱敏
- `items`
  - `sku_code`
  - `quantity`
  - `unit_price`
  - `subtotal`
  - `specs`

权限：

- 需要 `customer:read`

### `POST /api/cart-orders/batch-delete`

批量删除选中的购物车订单。

请求体：

```json
{
  "customer_ids": [1, 2, 3]
}
```

权限：

- 需要 `customer:update`

### `POST /api/cart-orders/batch-checkout`

批量结算选中的购物车订单，生成标准 `pending` 订单，并把对应购物车项标记为 `checked_out`。

请求体：

```json
{
  "items": [
    {
      "customer_id": 1,
      "address_id": 10,
      "user_coupon_id": 1001,
      "remark": "后台代客结算"
    }
  ]
}
```

说明：

- `address_id` 可选，不传时自动使用默认收货地址
- `user_coupon_id` 可选，用于复用现有优惠券定价链路
- 成功后返回新生成的待支付订单号与应付金额

权限：

- 需要 `order:create`

### `POST /api/cart-orders/batch-move-to-favorites`

把选中的购物车订单批量移入收藏夹，并从购物车中删除对应项。

请求体：

```json
{
  "customer_ids": [1, 2, 3]
}
```

返回字段：

- `detail`
- `items`
  - `customer_id`
  - `moved_count`
  - `skipped_existing_count`

说明：

- 已存在于收藏夹的同客户同商品同 SKU 会跳过重复创建
- 被跳过的购物车项也会从购物车移除，避免重复堆积

权限：

- 需要 `customer:update`

### `GET /api/customers/{customer_id}/favorites`

查询指定客户当前收藏夹列表。

返回字段：

- `product_name`
- `sku_code`
- `price`
- `stock`
- `specs`
- `created_at`
- `updated_at`

权限：

- 需要 `customer:read`

### `GET /api/store/favorites`

当前登录用户查询自己的收藏夹列表。

返回字段：

- `product_id`
- `sku_id`
- `product_name`
- `sku_code`
- `price`
- `stock`
- `specs`
- `updated_at`

权限：

- 需要登录

### `POST /api/store/favorites`

当前登录用户新增收藏项。

请求体：

```json
{
  "product_id": 1,
  "sku_id": 1001
}
```

说明：

- 同用户同商品同 SKU 重复收藏时直接返回现有记录，不重复创建
- 仅允许收藏上架商品

权限：

- 需要登录

### `DELETE /api/store/favorites/{favorite_item_id}`

当前登录用户删除自己的收藏项。

权限：

- 需要登录
