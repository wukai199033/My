# Output Example: React Runtime Error

问题原因：

`UserList` 在渲染时直接调用了 `users.map(...)`，但从报错看，首屏进入组件时 `users` 可能为 `undefined`。这通常发生在接口数据尚未返回、父组件漏传 props，或默认值未设置时。

修复代码：

文件：`src/components/UserList.tsx`

```tsx
type User = {
  id: string;
  name: string;
};

export function UserList({ users = [] }: { users?: User[] }) {
  return (
    <ul>
      {users.map((user) => (
        <li key={user.id}>{user.name}</li>
      ))}
    </ul>
  );
}
```

修改理由：

给 `users` 设置默认空数组可以避免组件在数据未就绪时崩溃，同时不改变已有渲染逻辑。这个修复是最小改动，风险低，也便于验证。

验证步骤：

1. 刷新页面并确认白屏消失。
2. 在接口未返回前检查组件是否正常渲染空列表。
3. 补一条组件测试，覆盖 `users` 为 `undefined` 的场景。
