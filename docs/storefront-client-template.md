# 客户端电商模板改造说明

## 目标

- 保持管理端 Puck、后端 `PageSchema`、UniApp 客户端运行时三端同构。
- 让首页、分类页、活动页不再依赖散落页面文件，而是收敛为可配置模板入口。
- 在后端新增装修组件但客户端未实现时，客户端能够显式告警，避免静默丢块。

## 当前模板结构

- `frontend/storefront/src/template/preset.ts`
  - 维护客户端模板元信息、主题 token、页面定义与默认兜底 schema。
- `frontend/storefront/src/template/useStoreTemplate.ts`
  - 把模板主题转换成页面级 CSS 变量，供 H5 与微信小程序统一消费。
- `frontend/storefront/src/components/TemplatePage.vue`
  - 提供统一页面入口，负责根据 `pageKey` 解析页面定义，并支持活动页 `slug` 覆盖。
- `frontend/storefront/src/components/SchemaPage.vue`
  - 统一承接模板主题、页面标题、本地兜底提示，再拉取后端已发布页面。
- `frontend/storefront/src/runtime/componentRegistry.ts`
  - 维护客户端已支持的装修组件注册表，作为前后端同步边界。

## 同步策略

- 管理端继续通过 Puck -> `PageSchema` 转换输出标准页面树。
- 后端继续以 `published_schema` + `navigation` 作为客户端唯一运行时输入。
- 客户端模板只维护：
  - 页面入口定义
  - 主题 token
  - 本地 fallback schema
  - 组件运行时注册表
- 当后端发布页可用时，客户端优先渲染远端 schema。
- 当远端不可用时，客户端自动回退到模板兜底 schema，保证 H5/小程序都可运行。
- 当收到未知组件类型时，客户端展示 `Unsupported component` 卡片并输出控制台告警，提醒补齐渲染器。

## 建议后续扩展

- 在后端 `terminal_type` 基础上增加客户端模板版本字段，支持多套主题模板并行发布。
- 在管理端增加“客户端模板预览”选项，区分 H5 和微信小程序安全区、导航栏与分享配置。
- 将 `componentRegistry` 与后端 `component_registry` 做自动比对，纳入 CI 保障同步。
