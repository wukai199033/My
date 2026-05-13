# 售后模块回归验证记录

## 本轮目标

- 验证售后专用上传接口可用
- 验证售后主流程未被本轮改动破坏
- 验证管理端增强页面可正常构建
- 验证商城 H5 可正常构建
- 验证物流回调能推进签收
- 验证退款失败补偿重试可恢复成功

## 执行命令

```bash
pytest tests/test_reviews_feedback.py::test_feedback_submit_and_storefront_uploads tests/test_after_sales.py -q
pytest tests/test_after_sales_integrations.py -q
cd frontend/admin && npm run build
cd frontend/storefront && npm run build:h5
```

## 结果

- `pytest tests/test_reviews_feedback.py::test_feedback_submit_and_storefront_uploads tests/test_after_sales.py -q`
  - 结果：通过
  - 摘要：`2 passed, 1 warning`
- `pytest tests/test_after_sales_integrations.py -q`
  - 结果：通过
  - 摘要：`2 passed, 2 warnings`
- `cd frontend/admin && npm run build`
  - 结果：通过
- `cd frontend/storefront && npm run build:h5`
  - 结果：通过

## 本轮发现与修复

- 问题：公开上传图片在文件系统模式下误写入支付私密资产目录，测试沙箱禁止写该路径，导致上传用例失败
- 修复：将文件系统存储拆分为：
  - 公开资源目录：`PUBLIC_ASSET_STORAGE_ROOT`
  - 私密支付目录：`PAYMENT_ASSET_STORAGE_ROOT`
- 兼容：`/uploads/{object_key}` 读取时保留旧私密目录回退，避免历史公开链接立即失效

## 当前已验证能力

- 售后申请页上传售后专用凭证
- 售后详情页追加售后专用凭证
- 售后主链路申请、寄件、自动流转
- 物流回调推进退货签收与质检
- 退款失败记录补偿字段并可通过服务层重试恢复
- 管理端批量审核增强与图表看板代码可构建
- 商城 H5 售后页面代码可构建

## 待继续深化

- 物流和退款网关当前支持真实接口接入参数与回调/重试骨架，正式生产仍需填充真实商户配置
- 售后看板当前已支持时间范围和处理人筛选，后续可继续补更细客服时效分析
