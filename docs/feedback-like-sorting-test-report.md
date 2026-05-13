# 意见反馈与评论点赞排序测试报告

## 测试目标

- 验证意见反馈列表支持单字段排序和多字段组合排序
- 验证评论点赞列表支持单字段排序和多字段组合排序
- 验证后台排序界面能正确下发排序参数
- 验证新增页面和现有页面构建、单测、接口测试通过

## 测试范围

- 后端接口：
  - `GET /api/feedbacks`
  - `GET /api/review-likes`
- 前端页面：
  - `FeedbackHandlePage`
  - `ReviewLikeListPage`

## 执行项

- `pytest tests/test_reviews_feedback.py -q`
- `npm run test -- FeedbackHandlePage.test.tsx ReviewLikeListPage.test.tsx --run`
- `npm run build`
- `powershell -ExecutionPolicy Bypass -File .\scripts\benchmark_feedback_like_sorting.ps1`

## 覆盖点

### 后端

- 反馈列表按 `type` 单字段排序
- 反馈列表按 `status + customer_id + created_at` 多字段排序
- 点赞列表按 `like_count + created_at` 多字段排序
- 点赞列表按 `customer_id` 单字段排序
- 点赞列表按 `spec` 单字段排序

### 前端

- 反馈页默认下发 `created_at:desc`
- 反馈页追加第二排序字段后下发组合排序参数
- 点赞页默认下发 `created_at:desc`
- 点赞页追加第二排序字段后下发组合排序参数

## 结果记录

- `pytest tests/test_reviews_feedback.py -q`：`5 passed`
- `npm run test -- FeedbackHandlePage.test.tsx ReviewLikeListPage.test.tsx --run`：`4 passed`
- `npm run build`：通过
- 性能基准：
  - `feedback_sort_single`：平均 `8.2ms`，最大 `9.41ms`
  - `feedback_sort_multi`：平均 `7.98ms`，最大 `8.43ms`
  - `review_likes_sort_single`：平均 `16.98ms`，最大 `18.75ms`
  - `review_likes_sort_multi`：平均 `16.11ms`，最大 `16.77ms`
- 浏览器联调：
  - 反馈页成功加载并触发网络请求 `sort=created_at:desc,status:desc`、`sort=created_at:asc,status:desc`
  - 点赞页成功加载并触发网络请求 `sort=created_at:desc,like_count:desc`、`sort=created_at:asc,like_count:desc`
- 当前结果满足本次排序功能验收要求
