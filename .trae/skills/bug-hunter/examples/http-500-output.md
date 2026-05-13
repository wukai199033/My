# Output Example: Backend 500 Error

问题原因：

`getOrderDetail()` 假设数据库一定能查到订单，但 `findUnique()` 在记录不存在时会返回 `null`。随后代码继续读取 `order.status`，因此触发了空对象访问并导致接口返回 500。

修复代码：

文件：`src/services/order.service.ts`

```ts
export async function getOrderDetail(id: string) {
  const order = await db.order.findUnique({ where: { id } });

  if (!order) {
    throw new NotFoundError(`Order ${id} not found`);
  }

  return {
    id: order.id,
    status: order.status,
  };
}
```

修改理由：

这里的根因不是数据库查询失败，而是“未找到记录”没有被显式处理。将其转为明确的 404 语义比返回 500 更符合 REST 接口约定，也更利于前端处理。

验证步骤：

1. 请求存在的订单 ID，确认仍返回 200 和正确数据。
2. 请求不存在的订单 ID，确认返回 404 而不是 500。
3. 补一条服务层或接口测试，覆盖“订单不存在”场景。
