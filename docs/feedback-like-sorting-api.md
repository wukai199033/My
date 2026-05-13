# 意见反馈与评论点赞排序 API 文档

## 1. 意见反馈列表

- 接口：`GET /api/feedbacks`
- 权限：后台管理员
- 说明：支持单字段排序与多字段组合排序。

### 请求参数

| 参数 | 类型 | 说明 |
| --- | --- | --- |
| `page` | integer | 页码，默认 `1` |
| `page_size` | integer | 每页数量，默认 `10`，最大 `100` |
| `keyword` | string | 搜索反馈内容、用户姓名、邮箱、手机号 |
| `status` | string | `submitted` / `processing` / `resolved` |
| `feedback_type` | string | `suggestion` / `bug` / `other` |
| `sort_by` | string | 单字段排序，兼容旧调用 |
| `sort_order` | string | `asc` / `desc` |
| `sort` | string | 多字段排序，格式：`field:order,field:order` |

### 支持排序字段

- `created_at`：反馈时间
- `status`：处理状态
- `customer_id`：用户 ID
- `type`：反馈类型
- `id`：反馈记录 ID

### 示例

```http
GET /api/feedbacks?sort=status:asc,customer_id:desc,created_at:desc
```

## 2. 评论点赞列表

- 接口：`GET /api/review-likes`
- 权限：后台管理员
- 说明：返回每一条点赞记录，并支持评论聚合点赞数排序。

### 请求参数

| 参数 | 类型 | 说明 |
| --- | --- | --- |
| `page` | integer | 页码，默认 `1` |
| `page_size` | integer | 每页数量，默认 `10`，最大 `100` |
| `keyword` | string | 搜索评论内容、商品、SKU、规格、用户账号 |
| `sort_by` | string | 单字段排序，兼容旧调用 |
| `sort_order` | string | `asc` / `desc` |
| `sort` | string | 多字段排序，格式：`field:order,field:order` |

### 支持排序字段

- `created_at`：点赞时间
- `like_count`：评论总点赞数
- `review_id`：评论 ID
- `customer_id`：用户 ID
- `product`：商品名称
- `sku`：SKU 编码
- `spec`：规格快照文本
- `id`：点赞记录 ID

### 示例

```http
GET /api/review-likes?sort=like_count:desc,created_at:asc
```

## 3. 响应字段摘要

### 意见反馈列表项

- `id`
- `customer_id`
- `customer_name`
- `customer_account`
- `type`
- `content`
- `images`
- `contact`
- `status`
- `created_at`

### 评论点赞列表项

- `id`
- `review_id`
- `review_content`
- `like_count`
- `customer_id`
- `customer_name`
- `customer_account`
- `product_id`
- `product_name`
- `sku_id`
- `sku_code`
- `spec_summary`
- `created_at`
