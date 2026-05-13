# Input Example: React Runtime Error

User request:

```text
页面白屏，控制台报错：
TypeError: Cannot read properties of undefined (reading 'map')
    at UserList (src/components/UserList.tsx:18:21)
    at renderWithHooks (...)

相关代码：
export function UserList({ users }) {
  return (
    <ul>
      {users.map((user) => (
        <li key={user.id}>{user.name}</li>
      ))}
    </ul>
  );
}
```

Expected skill behavior:

- 识别为 `users` 在首屏渲染时可能为 `undefined`
- 优先建议最小修复，而不是泛泛解释 React 原理
- 给出验证步骤，并建议补充空数组场景测试
