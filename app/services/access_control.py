from __future__ import annotations

import re
from dataclasses import dataclass


USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_\-\u4e00-\u9fa5]{3,50}$")


@dataclass(frozen=True)
class PermissionDefinition:
    code: str
    name: str
    resource_type: str
    module: str
    description: str


@dataclass(frozen=True)
class PasswordStrengthReport:
    score: int
    label: str
    suggestions: list[str]


PERMISSION_DEFINITIONS: list[PermissionDefinition] = [
    PermissionDefinition("menu:system:user-management", "用户管理菜单", "menu", "system", "访问管理端用户管理模块"),
    PermissionDefinition("button:user:update-username", "修改用户名按钮", "button", "user", "显示并允许提交用户名修改"),
    PermissionDefinition("button:user:batch-bind-roles", "批量绑定角色按钮", "button", "user", "显示并允许批量绑定角色"),
    PermissionDefinition("button:user:batch-unbind-roles", "批量解绑角色按钮", "button", "user", "显示并允许批量解绑角色"),
    PermissionDefinition("button:user:force-password-expire", "强制密码过期按钮", "button", "user", "显示并允许强制用户密码立即过期"),
    PermissionDefinition("button:role:create", "创建角色按钮", "button", "role", "显示并允许创建角色"),
    PermissionDefinition("button:role:update", "编辑角色按钮", "button", "role", "显示并允许编辑角色"),
    PermissionDefinition("button:role:delete", "删除角色按钮", "button", "role", "显示并允许删除角色"),
    PermissionDefinition("button:role:assign-permissions", "分配权限按钮", "button", "role", "显示并允许配置角色权限"),
    PermissionDefinition("user:read", "查看用户", "api", "user", "读取用户列表与详情"),
    PermissionDefinition("user:assign_role", "分配角色", "api", "user", "为用户分配角色"),
    PermissionDefinition("user:update_username", "修改用户名", "api", "user", "修改用户用户名"),
    PermissionDefinition("user:force_password_expire", "强制密码过期", "api", "user", "将指定用户密码立即标记为过期"),
    PermissionDefinition("user:read_audit", "查看用户审计", "api", "user", "查看用户相关操作审计记录"),
    PermissionDefinition("role:read", "查看角色", "api", "role", "读取角色列表与详情"),
    PermissionDefinition("role:create", "创建角色", "api", "role", "创建角色"),
    PermissionDefinition("role:update", "更新角色", "api", "role", "编辑角色"),
    PermissionDefinition("role:delete", "删除角色", "api", "role", "删除角色"),
    PermissionDefinition("role:assign_permission", "分配角色权限", "api", "role", "为角色分配菜单、按钮和接口权限"),
    PermissionDefinition("permission:read", "查看权限", "api", "permission", "读取权限目录与分组"),
    PermissionDefinition("audit_log:read", "查看审计日志", "api", "audit", "读取用户、角色和权限变更审计日志"),
    PermissionDefinition("customer:read", "查看客户", "api", "customer", "读取客户列表与详情"),
    PermissionDefinition("customer:create", "创建客户", "api", "customer", "创建客户档案"),
    PermissionDefinition("customer:update", "更新客户", "api", "customer", "编辑客户档案"),
    PermissionDefinition("customer:delete", "删除客户", "api", "customer", "删除客户档案"),
    PermissionDefinition("product:read", "查看商品", "api", "product", "读取商品列表与详情"),
    PermissionDefinition("product:create", "创建商品", "api", "product", "创建商品"),
    PermissionDefinition("product:update", "更新商品", "api", "product", "编辑商品"),
    PermissionDefinition("product:delete", "删除商品", "api", "product", "删除商品"),
    PermissionDefinition("product_category:read", "查看分类", "api", "product_category", "读取商品分类"),
    PermissionDefinition("product_category:create", "创建分类", "api", "product_category", "创建商品分类"),
    PermissionDefinition("product_category:update", "更新分类", "api", "product_category", "编辑商品分类"),
    PermissionDefinition("product_category:delete", "删除分类", "api", "product_category", "删除商品分类"),
    PermissionDefinition("promotion:read", "查看营销", "api", "promotion", "读取营销活动"),
    PermissionDefinition("promotion:create", "创建营销", "api", "promotion", "创建营销活动"),
    PermissionDefinition("promotion:update", "更新营销", "api", "promotion", "编辑营销活动"),
    PermissionDefinition("promotion:delete", "删除营销", "api", "promotion", "删除营销活动"),
    PermissionDefinition("marketing:coupon_template:read", "查看优惠券模板", "api", "marketing", "读取优惠券模板"),
    PermissionDefinition("marketing:coupon_template:create", "创建优惠券模板", "api", "marketing", "创建优惠券模板"),
    PermissionDefinition("marketing:coupon_template:update", "更新优惠券模板", "api", "marketing", "编辑优惠券模板"),
    PermissionDefinition("marketing:coupon_template:delete", "删除优惠券模板", "api", "marketing", "删除优惠券模板"),
    PermissionDefinition("marketing:coupon_template:issue", "发放优惠券模板", "api", "marketing", "批量发放优惠券"),
    PermissionDefinition("marketing:seckill:read", "查看秒杀", "api", "marketing", "读取秒杀活动"),
    PermissionDefinition("marketing:seckill:create", "创建秒杀", "api", "marketing", "创建秒杀活动"),
    PermissionDefinition("marketing:seckill:update", "更新秒杀", "api", "marketing", "编辑秒杀活动"),
    PermissionDefinition("marketing:seckill:delete", "删除秒杀", "api", "marketing", "删除秒杀活动"),
    PermissionDefinition("order:read", "查看订单", "api", "order", "读取订单列表与详情"),
    PermissionDefinition("order:create", "创建订单", "api", "order", "创建订单"),
    PermissionDefinition("order:update", "更新订单", "api", "order", "处理订单状态"),
    PermissionDefinition("logistics:read", "查看物流", "api", "logistics", "读取物流配置"),
    PermissionDefinition("logistics:create", "创建物流", "api", "logistics", "创建物流配置"),
    PermissionDefinition("logistics:update", "更新物流", "api", "logistics", "编辑物流配置"),
    PermissionDefinition("logistics:delete", "删除物流", "api", "logistics", "删除物流配置"),
    PermissionDefinition("payment:read", "查看支付", "api", "payment", "读取支付记录"),
    PermissionDefinition("payment:update", "更新支付", "api", "payment", "处理支付回调与状态"),
    PermissionDefinition("payment_config:read", "查看支付配置", "api", "payment_config", "读取支付配置"),
    PermissionDefinition("payment_config:create", "创建支付配置", "api", "payment_config", "创建支付配置"),
    PermissionDefinition("payment_config:update", "更新支付配置", "api", "payment_config", "编辑支付配置"),
    PermissionDefinition("payment_config:delete", "删除支付配置", "api", "payment_config", "删除支付配置"),
    PermissionDefinition("page:read", "查看页面", "api", "page", "读取页面数据"),
    PermissionDefinition("page:create", "创建页面", "api", "page", "创建页面"),
    PermissionDefinition("page:update", "更新页面", "api", "page", "编辑页面"),
    PermissionDefinition("page:publish", "发布页面", "api", "page", "发布页面"),
    PermissionDefinition("announcement:read", "查看公告", "api", "announcement", "读取公告"),
    PermissionDefinition("announcement:create", "创建公告", "api", "announcement", "创建公告"),
    PermissionDefinition("announcement:update", "更新公告", "api", "announcement", "编辑公告"),
    PermissionDefinition("announcement:delete", "删除公告", "api", "announcement", "删除公告"),
    PermissionDefinition("tag:read", "查看标签", "api", "tag", "读取标签库"),
    PermissionDefinition("tag:create", "创建标签", "api", "tag", "创建标签"),
    PermissionDefinition("tag:update", "更新标签", "api", "tag", "编辑标签"),
    PermissionDefinition("tag:delete", "删除标签", "api", "tag", "删除标签"),
    PermissionDefinition("customer_service:read", "查看客服", "api", "customer_service", "读取客服会话"),
    PermissionDefinition("customer_service:update", "更新客服", "api", "customer_service", "处理客服会话"),
    PermissionDefinition("after_sale:read", "查看售后", "api", "after_sale", "读取售后列表与详情"),
    PermissionDefinition("after_sale:update", "处理售后", "api", "after_sale", "审核、关闭与推进售后流程"),
    PermissionDefinition("after_sale:refund", "执行售后退款", "api", "after_sale", "执行售后退款并写入退款记录"),
    PermissionDefinition("after_sale:reship", "执行补发换货", "api", "after_sale", "执行补发/换货出库"),
    PermissionDefinition("after_sale:dashboard", "查看售后看板", "api", "after_sale", "读取售后聚合看板数据"),
    PermissionDefinition("asset:read", "查看资产", "api", "asset", "读取资产审计与引用关系"),
    PermissionDefinition("asset:delete", "删除资产", "api", "asset", "删除资产"),
]


PERMISSION_DEFINITION_MAP = {item.code: item for item in PERMISSION_DEFINITIONS}
DEFAULT_PERMISSION_CODES = [item.code for item in PERMISSION_DEFINITIONS]


def collect_permission_codes(user) -> set[str]:
    permission_codes: set[str] = set()
    for role in getattr(user, "roles", []) or []:
        for permission in getattr(role, "permissions", []) or []:
            code = getattr(permission, "code", None)
            if isinstance(code, str) and code:
                permission_codes.add(code)
    return permission_codes


def validate_username(username: str) -> str:
    normalized = username.strip()
    if not USERNAME_PATTERN.fullmatch(normalized):
        raise ValueError("用户名需为 3-50 位，可包含中文、字母、数字、下划线或中划线")
    return normalized


def evaluate_password_strength(password: str) -> PasswordStrengthReport:
    suggestions: list[str] = []
    score = 0
    if len(password) >= 8:
        score += 1
    else:
        suggestions.append("至少 8 位")
    if re.search(r"[A-Z]", password):
        score += 1
    else:
        suggestions.append("包含大写字母")
    if re.search(r"[a-z]", password):
        score += 1
    else:
        suggestions.append("包含小写字母")
    if re.search(r"\d", password):
        score += 1
    else:
        suggestions.append("包含数字")
    if re.search(r"[^A-Za-z0-9]", password):
        score += 1
    else:
        suggestions.append("包含符号")

    label = "weak"
    if score >= 5:
        label = "strong"
    elif score >= 4:
        label = "medium"
    return PasswordStrengthReport(score=score, label=label, suggestions=suggestions)


def validate_password_strength(password: str) -> PasswordStrengthReport:
    report = evaluate_password_strength(password)
    if report.score < 4:
        detail = "、".join(report.suggestions) if report.suggestions else "请提升密码复杂度"
        raise ValueError(f"新密码强度不足：{detail}")
    return report


def permission_metadata(code: str) -> PermissionDefinition:
    definition = PERMISSION_DEFINITION_MAP.get(code)
    if definition is not None:
        return definition
    prefix = code.split(":", 1)[0]
    resource_type = "api"
    if prefix in {"menu", "button"}:
        resource_type = prefix
    module = code.split(":", 1)[0]
    return PermissionDefinition(
        code=code,
        name=code.replace(":", " ").title(),
        resource_type=resource_type,
        module=module,
        description="系统扩展权限",
    )
