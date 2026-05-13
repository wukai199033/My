# Youzan Lite Admin

基于 `React 18 + TypeScript + Vite + Ant Design 5` 的电商管理端前端，面向当前仓库内已有的 FastAPI 后端接口。

## 技术栈

- React 18
- TypeScript
- Vite
- Ant Design 5
- React Router v6
- Axios
- @tanstack/react-query
- Zustand
- @measured/puck
- @ant-design/charts

## 快速启动

```bash
cd frontend/admin
cp .env.example .env
npm install
npm run dev
```

默认开发地址为 `http://localhost:5173`。

## 环境变量

前端通过 `VITE_*` 环境变量与后端对接：

```env
VITE_API_BASE_URL=/api
VITE_API_PROXY_TARGET=http://localhost:8000
```

说明：

- `VITE_API_BASE_URL`：浏览器请求使用的 API 前缀，开发环境建议保持 `/api`
- `VITE_API_PROXY_TARGET`：Vite 开发代理的后端目标地址

## 开发代理

`vite.config.ts` 已内置 `/api` 代理：

- 开发时访问 `/api/*`
- Vite 自动转发到 `VITE_API_PROXY_TARGET`
- 默认目标为 `http://localhost:8000`

## 与 FastAPI 对接注意事项

- 跨域：后端需要允许 `http://localhost:5173`，当前仓库根目录 `.env` 中的 `APP_CORS_ORIGINS` 可继续维护该地址
- 鉴权：前端登录调用 `/api/auth/login`，随后通过 `/api/auth/me` 获取角色并写入 `localStorage + Zustand`
- 菜单权限：`支付配置` 菜单仅管理员角色或 `is_superuser=true` 用户可见
- 上传：商品图片通过 `/api/products/uploads/product-image` 预留上传地址，再由浏览器直接 PUT 到对象存储
- 页面装修：编辑器保存前会把 Puck 数据转换为后端要求的 `page_schema` 树结构

## 已实现模块

- 登录页与 JWT 路由守卫
- 应用主布局、面包屑、用户下拉退出
- 数据看板
- 商品管理
- 订单管理
- 客户管理
- 营销活动
- 页面装修与 iframe 预览
- 支付配置

## 页面装修说明

当前内置了以下 Puck 组件：

- `Carousel`
- `ProductList`
- `Text`
- `Image`
- `PaymentButton`

新增自定义组件时，优先修改 `src/editor.tsx`：

1. 在 `puckConfig.components` 中新增组件配置
2. 定义 `defaultProps`、`fields` 与 `render`
3. 若组件保存格式涉及后端 schema，补充 `toBackendNode()` / `toPuckItem()` 映射

## 已知约束

- 客户积分字段后端暂未提供，前端以占位形式展示
- 营销活动当前基于通用 `promotions` 接口，尚未细分优惠券模板与秒杀库存能力
- 订单物流字段后端响应模型未返回完整物流结构，因此详情页暂以状态和时间线展示为主

## 常用命令

```bash
npm run dev
npm run build
npm run lint
```
