# Input Example: Backend 500 Error

User request:

```text
后端接口报 500：
GET /api/orders/123 500

日志：
TypeError: Cannot read properties of null (reading 'status')
    at getOrderDetail (src/services/order.service.ts:42:19)

相关代码：
export async function getOrderDetail(id: string) {
  const order = await db.order.findUnique({ where: { id } });
  return {
    id: order.id,
    status: order.status,
  };
}
```

Expected skill behavior:

- 识别数据库未查到记录时 `order` 为 `null`
- 给出最小必要修复和合理的接口返回策略
- 提醒补充“订单不存在”测试用例
