# 权限矩阵

## 角色定义
- `super_admin`：超级管理员，拥有全部菜单、按钮、接口权限，可访问用户管理模块
- `admin`：系统管理员，拥有业务配置能力，但不能进入“用户管理”模块
- `ops_manager`：运营角色样例，可按需配置页面、商品、营销等权限

## 用户管理模块权限

| 资源级别 | 权限码 | 说明 | super_admin | admin | ops_manager |
| --- | --- | --- | --- | --- | --- |
| 菜单 | `menu:system:user-management` | 显示用户管理菜单 | Y | N | N |
| 按钮 | `button:user:update-username` | 显示“修改用户名”按钮 | Y | N | N |
| 按钮 | `button:user:batch-bind-roles` | 显示“批量绑定角色”按钮 | Y | N | N |
| 按钮 | `button:user:batch-unbind-roles` | 显示“批量解绑角色”按钮 | Y | N | N |
| 按钮 | `button:user:force-password-expire` | 显示“强制密码过期”按钮 | Y | N | N |
| 按钮 | `button:role:create` | 显示“创建角色”按钮 | Y | N | N |
| 按钮 | `button:role:update` | 显示“编辑角色”按钮 | Y | N | N |
| 按钮 | `button:role:delete` | 显示“删除角色”按钮 | Y | N | N |
| 按钮 | `button:role:assign-permissions` | 显示“分配权限”按钮 | Y | N | N |
| 接口 | `user:read` | 查询用户列表 | Y | N | N |
| 接口 | `user:assign_role` | 给用户配置角色 | Y | N | N |
| 接口 | `user:update_username` | 修改用户名 | Y | N | N |
| 接口 | `user:force_password_expire` | 强制密码过期 | Y | N | N |
| 接口 | `user:read_audit` | 查看用户审计 | Y | N | N |
| 接口 | `role:read` | 查询角色列表 | Y | N | N |
| 接口 | `role:create` | 创建角色 | Y | N | N |
| 接口 | `role:update` | 修改角色 | Y | N | N |
| 接口 | `role:delete` | 删除角色 | Y | N | N |
| 接口 | `role:assign_permission` | 分配角色权限 | Y | N | N |
| 接口 | `permission:read` | 查询权限目录 | Y | N | N |
| 接口 | `audit_log:read` | 查询审计日志 | Y | N | N |

## 业务模块权限示例

| 模块 | 只读权限 | 编辑权限 | 删除权限 |
| --- | --- | --- | --- |
| 商品 | `product:read` | `product:create` / `product:update` | `product:delete` |
| 分类 | `product_category:read` | `product_category:create` / `product_category:update` | `product_category:delete` |
| 营销 | `promotion:read` | `promotion:create` / `promotion:update` | `promotion:delete` |
| 优惠券模板 | `marketing:coupon_template:read` | `marketing:coupon_template:create` / `marketing:coupon_template:update` / `marketing:coupon_template:issue` | `marketing:coupon_template:delete` |
| 秒杀 | `marketing:seckill:read` | `marketing:seckill:create` / `marketing:seckill:update` | `marketing:seckill:delete` |
| 订单 | `order:read` | `order:create` / `order:update` | - |
| 物流 | `logistics:read` | `logistics:create` / `logistics:update` | `logistics:delete` |
| 支付配置 | `payment_config:read` | `payment_config:create` / `payment_config:update` | `payment_config:delete` |
| 页面装修 | `page:read` | `page:create` / `page:update` / `page:publish` | - |
| 标签 | `tag:read` | `tag:create` / `tag:update` | `tag:delete` |
| 客服 | `customer_service:read` | `customer_service:update` | - |
| 资产审计 | `asset:read` | - | `asset:delete` |

## 使用说明
- 前端菜单和按钮根据当前用户权限集合控制显隐
- 后端接口使用权限码再次鉴权，避免前端绕过
- 超级管理员始终拥有全量权限，并可访问用户管理模块
- 若新增业务模块，应同步补充：
  - 权限种子
  - 接口鉴权
  - 前端按钮显隐
  - 本权限矩阵文档
