# 购物车订单测试报告

## 本次验证范围

- Repository 层：购物车订单聚合查询、关键字/客户/状态过滤
- Service 层：购物车结算生成待支付订单、购物车状态回写
- API 层：分页参数边界、负数数量校验、用户快照脱敏、批量移入收藏夹
- 集成链路：批量结算时的库存扣减、优惠券核销、价格一致性
- 收藏夹链路：重复移入去重、购物车清空、客户收藏夹查询
- 用户侧收藏夹：登录用户新增、列表、删除
- 前端：管理端构建、storefront 类型检查与 H5 构建

## 已执行命令

```bash
python -m pytest tests/test_cart_orders.py -q
npm run build
npm run type-check
npm run build:h5
```

## 当前结果

- `tests/test_cart_orders.py`: `7 passed`
- `frontend/admin`: 构建通过
- `frontend/storefront`: 类型检查和 H5 构建通过

## 覆盖重点

- 仅统计 `status=cart` 的购物车项参与列表查询
- 同客户购物车结算后转为 `checked_out`
- 后台列表返回脱敏后的手机号与邮箱
- 非法分页参数返回 `422`
- 负数数量请求返回 `422`
- 优惠券结算后订单金额、库存与优惠券状态保持一致
- 批量移入收藏夹支持去重并同步清空购物车项
- 用户侧收藏夹支持新增、列表和删除
