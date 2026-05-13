from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.models.entities import (
    Announcement,
    AfterSaleTypeConfig,
    CouponGoodsScope,
    CouponTemplate,
    CouponTemplateType,
    Customer,
    MemberLevel,
    Page,
    PageStatus,
    PageTemplate,
    Permission,
    Product,
    ProductCategory,
    ProductStatus,
    ReturnWarehouse,
    Role,
    Seckill,
    SeckillStatus,
    UserCoupon,
)
from app.schemas.product import ProductSkuPayload, ProductSpecPayload, ProductSpecValuePayload
from app.services.access_control import DEFAULT_PERMISSION_CODES, PERMISSION_DEFINITION_MAP
from app.services.coupons import issue_coupon_instances
from app.services.member_levels import sync_customer_member_level
from app.services.product_catalog import sync_product_catalog

DEFAULT_RETURN_WAREHOUSES = [
    {
        "name": "华东退货仓",
        "province_code": "310000",
        "city_code": "310100",
        "district_code": "310112",
        "province": "上海市",
        "city": "上海市",
        "district": "闵行区",
        "detail_address": "申虹路 88 号 1 幢",
        "address": "上海市闵行区申虹路 88 号 1 幢",
        "contact": "售后中心",
        "phone": "021-60000001",
        "is_default": True,
    },
    {
        "name": "华南退货仓",
        "province_code": "440000",
        "city_code": "440100",
        "district_code": "440111",
        "province": "广东省",
        "city": "广州市",
        "district": "白云区",
        "detail_address": "机场路 168 号",
        "address": "广东省广州市白云区机场路 168 号",
        "contact": "华南仓",
        "phone": "020-60000002",
        "is_default": False,
    },
    {
        "name": "华北退货仓",
        "province_code": "110000",
        "city_code": "110100",
        "district_code": "110112",
        "province": "北京市",
        "city": "北京市",
        "district": "通州区",
        "detail_address": "物流大道 66 号",
        "address": "北京市通州区物流大道 66 号",
        "contact": "华北仓",
        "phone": "010-60000003",
        "is_default": False,
    },
]

DEFAULT_AFTER_SALE_TYPE_CONFIGS = [
    {
        "code": "refund_only",
        "name": "仅退款",
        "applicable_categories": None,
        "validity_days": 7,
        "evidence_template": {"title": "仅退款举证", "tips": ["请上传问题照片", "补充退款原因"]},
        "status": True,
    },
    {
        "code": "return_refund",
        "name": "退货退款",
        "applicable_categories": None,
        "validity_days": 15,
        "evidence_template": {"title": "退货退款举证", "tips": ["拍摄商品整体图", "保留外包装照片"]},
        "status": True,
    },
    {
        "code": "exchange",
        "name": "换货",
        "applicable_categories": None,
        "validity_days": 15,
        "evidence_template": {"title": "换货举证", "tips": ["上传故障图", "说明希望更换的原因"]},
        "status": True,
    },
    {
        "code": "reship",
        "name": "补发",
        "applicable_categories": None,
        "validity_days": 15,
        "evidence_template": {"title": "补发举证", "tips": ["说明漏发或破损情况"]},
        "status": True,
    },
]

DEFAULT_AFTER_SALE_REASONS = [
    "商品质量问题",
    "少件漏发",
    "发错货/破损",
    "物流异常",
    "七天无理由",
    "价格保护",
    "补偿申请",
]

def seed_rbac(db: Session) -> None:
    existing_permissions = {item.code for item in db.scalars(select(Permission)).all()}
    missing = [{"code": code, "name": PERMISSION_DEFINITION_MAP[code].name} for code in DEFAULT_PERMISSION_CODES if code not in existing_permissions]
    if missing:
        stmt = pg_insert(Permission).values(missing).on_conflict_do_nothing(index_elements=["code"])
        db.execute(stmt)

    admin_role = db.scalar(select(Role).where(Role.code == "admin"))
    if admin_role is None:
        admin_role = Role(name="Administrator", code="admin", permissions=db.scalars(select(Permission)).all())
        db.add(admin_role)
        return

    permission_by_code = {permission.code: permission for permission in db.scalars(select(Permission)).all()}
    admin_permission_codes = {permission.code for permission in admin_role.permissions}
    for code in DEFAULT_PERMISSION_CODES:
        if code not in admin_permission_codes:
            admin_role.permissions.append(permission_by_code[code])


DEFAULT_PAGE_NAVIGATION = {
    "tabs": [
        {"label": "首页", "icon": "home", "link": {"type": "page", "value": "/"}},
        {"label": "分类", "icon": "appstore", "link": {"type": "page", "value": "/category"}},
        {"label": "购物车", "icon": "cart", "link": {"type": "page", "value": "/cart"}},
        {"label": "我的", "icon": "user", "link": {"type": "page", "value": "/user"}},
    ],
    "activeColor": "#ee0a24",
    "inactiveColor": "#999999",
    "defaultActive": 0,
    "backgroundColor": "#ffffff",
}


def make_node(node_id: str, node_type: str, props: dict | None = None, style: dict | None = None, children: list | None = None) -> dict:
    return {
        "id": node_id,
        "type": node_type,
        "props": props or {},
        "style": style or {},
        "layout": {"x": 0, "y": 0, "w": 24, "h": 2},
        "children": children or [],
    }


def make_page_schema(title: str, route: str, children: list[dict]) -> dict:
    return {
        "id": f"page_{route.replace('/', '_').strip('_') or 'root'}",
        "type": "Page",
        "props": {"title": title, "route": route},
        "style": {"backgroundColor": "#f7f8fa", "minHeight": "100vh"},
        "layout": {"width": "100%", "minHeight": "100vh"},
        "children": children,
    }


def build_home_schema() -> dict:
    return make_page_schema(
        "店铺首页",
        "/",
        [
            make_node(
                "home_notice",
                "ScrollNotice",
                {
                    "source": "manual",
                    "messages": [
                        {"text": "春季上新活动已开启，精选爆款限时直降", "link": {"type": "page", "value": "/activity?slug=activity"}},
                        {"text": "加入会员即可领取新人礼券", "link": {"type": "page", "value": "/user"}},
                    ],
                    "speed": 36,
                    "direction": "left",
                    "backgroundColor": "#fff1f0",
                    "textColor": "#cf1322",
                    "fontSize": 14,
                    "showIcon": True,
                    "gap": 24,
                },
                {"marginTop": "12px"},
            ),
            make_node(
                "home_banner",
                "Carousel",
                {
                    "autoplay": True,
                    "interval": 3000,
                    "slides": [
                        {
                            "title": "春季上新",
                            "image": "https://images.unsplash.com/photo-1523381210434-271e8be1f52b?auto=format&fit=crop&w=1200&q=80",
                            "link": {"type": "page", "value": "/activity?slug=activity"},
                        },
                        {
                            "title": "热卖数码",
                            "image": "https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?auto=format&fit=crop&w=1200&q=80",
                            "link": {"type": "page", "value": "/goods/list?keyword=数码"},
                        },
                    ],
                },
                {"marginTop": "12px", "borderRadius": "18px"},
            ),
            make_node(
                "home_tags",
                "Tag",
                {"text": "品质好物", "color": "red", "size": "middle", "shape": "round", "tagSource": "manual"},
                {"marginTop": "16px", "marginBottom": "8px"},
            ),
            make_node(
                "home_categories",
                "CategoryPage",
                {"title": "人气分类", "showMode": "grid", "limit": 8, "showProducts": False},
                {"padding": "12px", "backgroundColor": "#ffffff", "borderRadius": "18px"},
            ),
            make_node(
                "home_recommend_title",
                "Text",
                {"text": "热卖推荐", "fontSize": 18},
                {"marginTop": "16px", "fontSize": "18px", "fontWeight": 700, "color": "#1f2329"},
            ),
            make_node(
                "home_products",
                "ProductList",
                {"title": "猜你喜欢", "layout": "grid", "limit": 6, "showAddToCart": True},
                {"padding": "12px", "backgroundColor": "#ffffff", "borderRadius": "18px"},
            ),
            make_node(
                "home_service",
                "CustomerServiceButton",
                {"text": "客服", "position": "right-bottom"},
                {},
            ),
            make_node(
                "home_nav",
                "BottomNavigation",
                {"source": "manual", **DEFAULT_PAGE_NAVIGATION},
                {"marginTop": "16px"},
            ),
        ],
    )


def build_category_schema() -> dict:
    return make_page_schema(
        "分类页",
        "/category",
        [
            make_node(
                "category_title",
                "Text",
                {"text": "分类精选", "fontSize": 20},
                {"marginTop": "16px", "fontSize": "20px", "fontWeight": 700, "color": "#1f2329"},
            ),
            make_node(
                "category_body",
                "CategoryPage",
                {"title": "全部分类", "showMode": "tabs", "limit": 12, "showProducts": True},
                {"padding": "12px", "backgroundColor": "#ffffff", "borderRadius": "18px"},
            ),
            make_node(
                "category_products",
                "ProductList",
                {"title": "品牌推荐", "layout": "list", "limit": 8},
                {"padding": "12px", "backgroundColor": "#ffffff", "borderRadius": "18px", "marginTop": "16px"},
            ),
            make_node(
                "category_nav",
                "BottomNavigation",
                {"source": "manual", **{**DEFAULT_PAGE_NAVIGATION, "defaultActive": 1}},
                {"marginTop": "16px"},
            ),
        ],
    )


def build_activity_schema() -> dict:
    return make_page_schema(
        "春季上新",
        "/activity",
        [
            make_node(
                "activity_hero",
                "Image",
                {
                    "src": "https://images.unsplash.com/photo-1512436991641-6745cdb1723f?auto=format&fit=crop&w=1200&q=80",
                    "alt": "春季上新",
                },
                {"width": "100%", "borderRadius": "20px", "marginTop": "12px"},
            ),
            make_node(
                "activity_tag",
                "Tag",
                {"text": "限时活动", "color": "red", "size": "large", "shape": "round", "tagSource": "manual"},
                {"marginTop": "16px"},
            ),
            make_node(
                "activity_title",
                "Text",
                {"text": "春季上新专场", "fontSize": 22},
                {"marginTop": "8px", "fontSize": "22px", "fontWeight": 700, "color": "#1f2329"},
            ),
            make_node(
                "activity_desc",
                "Text",
                {"text": "精选服饰、数码与家居新品，部分商品叠加优惠券立减。", "fontSize": 14},
                {"marginTop": "8px", "fontSize": "14px", "color": "#666666"},
            ),
            make_node(
                "activity_cta",
                "Button",
                {"text": "立即逛活动", "type": "primary", "link": {"type": "page", "value": "/goods/list?scene=activity"}},
                {
                    "width": "100%",
                    "height": "44px",
                    "backgroundColor": "#ee0a24",
                    "color": "#ffffff",
                    "borderRadius": "999px",
                    "marginTop": "16px",
                },
            ),
            make_node(
                "activity_floor_nav",
                "ActivityFloorNav",
                {
                    "title": "活动楼层导航",
                    "items": [
                        {"label": "优惠专区", "subtitle": "领券立减", "targetId": "activity_promotion_zone"},
                        {"label": "秒杀专区", "subtitle": "限时直降", "targetId": "activity_seckill_zone"},
                    ],
                },
                {"marginTop": "12px"},
            ),
            make_node(
                "activity_promotion_zone",
                "PromotionZone",
                {
                    "title": "活动优惠专区",
                    "subtitle": "自动承接后台指定商品优惠，展示优惠标签、划线价与优惠价。",
                    "coverImage": "https://images.unsplash.com/photo-1520607162513-77705c0f0d4a?auto=format&fit=crop&w=1200&q=80",
                    "coverAlt": "活动优惠专区头图",
                    "moreText": "查看更多优惠商品",
                    "moreLink": {"type": "page", "value": "/goods/list?marketing=promotion"},
                    "limit": 6,
                    "columns": 2,
                    "sort": "sales",
                    "displayStyle": "card",
                    "badgeDisplay": "promotion",
                    "priceDisplay": "promotion",
                },
                {"padding": "12px", "backgroundColor": "#ffffff", "borderRadius": "18px", "marginTop": "16px"},
            ),
            make_node(
                "activity_seckill_zone",
                "SeckillZone",
                {
                    "title": "秒杀专区",
                    "subtitle": "自动聚合后台秒杀活动，商品卡展示秒杀标签、原价和秒杀价。",
                    "coverImage": "https://images.unsplash.com/photo-1512436991641-6745cdb1723f?auto=format&fit=crop&w=1200&q=80",
                    "coverAlt": "活动秒杀专区头图",
                    "moreText": "查看更多秒杀商品",
                    "moreLink": {"type": "page", "value": "/goods/list?marketing=seckill"},
                    "limit": 6,
                    "columns": 2,
                    "sort": "newest",
                    "displayStyle": "card",
                    "badgeDisplay": "seckill",
                    "priceDisplay": "seckill",
                },
                {"padding": "12px", "backgroundColor": "#fff7f7", "borderRadius": "18px", "marginTop": "16px"},
            ),
            make_node(
                "activity_nav",
                "BottomNavigation",
                {"source": "manual", **DEFAULT_PAGE_NAVIGATION},
                {"marginTop": "16px"},
            ),
        ],
    )


def build_product_detail_schema() -> dict:
    return make_page_schema(
        "商品详情",
        "/goods/detail",
        [
            make_node(
                "product_detail_tag",
                "Tag",
                {"text": "详情承接页", "color": "red", "size": "large", "shape": "round", "tagSource": "manual"},
                {"marginTop": "12px"},
            ),
            make_node(
                "product_detail_desc",
                "Text",
                {"text": "支持图文详情、购买转化、优惠券承接与售后服务入口组合装修。", "fontSize": 14},
                {"marginTop": "8px", "fontSize": "14px", "color": "#646a73", "lineHeight": 1.7},
            ),
            make_node(
                "product_detail_coupon",
                "CouponCard",
                {
                    "title": "详情页专享券",
                    "subtitle": "支持改成会员权益、服务卖点或关联活动入口。",
                    "buttonText": "立即领取",
                    "link": {"type": "page", "value": "/user/coupons"},
                },
                {"marginTop": "12px", "background": "linear-gradient(135deg, #fff7e6 0%, #ffffff 100%)", "borderRadius": "20px"},
            ),
            make_node(
                "product_detail_service_grid",
                "ServiceGuaranteeBar",
                {
                    "title": "服务保障",
                    "variant": "card",
                    "columns": 4,
                    "items": [
                        {"title": "正品保障", "description": "官方正品", "icon": "shield", "action": "modal", "modalTitle": "正品保障", "modalContent": "平台精选官方正品，支持质检与售后保障。"},
                        {"title": "极速发货", "description": "24小时出库", "icon": "truck", "action": "modal", "modalTitle": "极速发货", "modalContent": "工作日付款后优先配货，最快当天发出。"},
                        {"title": "7天无忧", "description": "售后保障", "icon": "refresh", "action": "modal", "modalTitle": "7天无忧", "modalContent": "支持退换与售后跟踪，问题订单快速处理。"},
                        {"title": "在线客服", "description": "专属服务", "icon": "service", "action": "contactService"},
                    ],
                },
                {"marginTop": "12px", "padding": "12px", "backgroundColor": "#ffffff", "borderRadius": "20px"},
            ),
            make_node(
                "product_detail_core",
                "ProductDetailCore",
                {
                    "productSource": "current",
                    "productId": "",
                    "showDescription": True,
                    "showReviews": True,
                    "showCartIcon": True,
                    "addToCartText": "加入购物车",
                    "buyNowText": "立即购买",
                    "reviewTitle": "用户评价",
                    "pageSize": 6,
                },
                {"marginTop": "12px"},
            ),
            make_node(
                "product_detail_related_title",
                "Text",
                {"text": "相关推荐", "fontSize": 18},
                {"marginTop": "12px", "fontSize": "18px", "fontWeight": 700, "color": "#1f2329"},
            ),
            make_node(
                "product_detail_related_products",
                "ProductList",
                {"title": "你可能还喜欢", "layout": "grid", "limit": 4, "showAddToCart": True, "sort": "sales"},
                {"padding": "12px", "backgroundColor": "#ffffff", "borderRadius": "18px", "marginTop": "12px"},
            ),
            make_node(
                "product_detail_after_sale",
                "AfterSaleEntry",
                {"title": "售后与客服入口", "icon": "service", "supportedTypes": ["refund", "return_refund", "exchange"]},
                {"marginTop": "12px"},
            ),
        ],
    )


def build_cart_schema() -> dict:
    return make_page_schema(
        "购物车",
        "/cart",
        [
            make_node(
                "cart_title",
                "Text",
                {"text": "待结算商品", "fontSize": 22},
                {"marginTop": "12px", "fontSize": "22px", "fontWeight": 800, "color": "#1f2329"},
            ),
            make_node(
                "cart_desc",
                "Text",
                {"text": "支持编辑凑单券、购物车主区与推荐商品模块。", "fontSize": 14},
                {"marginTop": "8px", "fontSize": "14px", "color": "#646a73", "lineHeight": 1.7},
            ),
            make_node(
                "cart_coupon",
                "CouponCard",
                {
                    "title": "购物车凑单券",
                    "subtitle": "可改成满减提示、活动提醒或换购入口。",
                    "buttonText": "去凑单",
                    "link": {"type": "page", "value": "/activity?slug=activity"},
                },
                {"marginTop": "12px", "background": "linear-gradient(135deg, #fff1f0 0%, #ffffff 100%)", "borderRadius": "20px"},
            ),
            make_node(
                "cart_empty_image",
                "Image",
                {"src": "https://images.unsplash.com/photo-1556740749-887f6717d7e4?auto=format&fit=crop&w=900&q=80", "alt": "空购物车引导"},
                {"marginTop": "12px", "borderRadius": "20px"},
            ),
            make_node(
                "cart_empty_text",
                "Text",
                {"text": "购物车为空时可展示推荐活动、热卖商品或新人引导文案。", "fontSize": 14},
                {"marginTop": "8px", "fontSize": "14px", "color": "#646a73", "lineHeight": 1.7, "textAlign": "center"},
            ),
            make_node(
                "cart_empty_button",
                "Button",
                {"text": "去首页逛逛", "type": "primary", "link": {"type": "page", "value": "/"}},
                {"marginTop": "12px"},
            ),
            make_node(
                "cart_core",
                "CartList",
                {"submitText": "去结算"},
                {"marginTop": "12px"},
            ),
            make_node(
                "cart_settlement_note",
                "Text",
                {"text": "结算说明：运费、优惠与赠品规则可在此处承接展示。", "fontSize": 13},
                {"marginTop": "12px", "padding": "12px", "backgroundColor": "#ffffff", "borderRadius": "16px", "color": "#646a73"},
            ),
            make_node(
                "cart_recommend",
                "ProductList",
                {"title": "凑单推荐", "layout": "grid", "limit": 4, "showAddToCart": True, "sort": "sales"},
                {"padding": "12px", "backgroundColor": "#ffffff", "borderRadius": "18px", "marginTop": "16px"},
            ),
            make_node(
                "cart_nav",
                "BottomNavigation",
                {"source": "manual", **{**DEFAULT_PAGE_NAVIGATION, "defaultActive": 2}},
                {"marginTop": "16px"},
            ),
        ],
    )


def build_user_schema() -> dict:
    return make_page_schema(
        "个人中心",
        "/user",
        [
            make_node(
                "user_tag",
                "Tag",
                {"text": "会员中心", "color": "red", "size": "large", "shape": "round", "tagSource": "manual"},
                {"marginTop": "12px"},
            ),
            make_node(
                "user_desc",
                "Text",
                {"text": "支持我的订单、优惠券、收藏、地址与售后入口组合装修。", "fontSize": 14},
                {"marginTop": "8px", "fontSize": "14px", "color": "#646a73", "lineHeight": 1.7},
            ),
            make_node(
                "user_coupon",
                "CouponCard",
                {
                    "title": "会员专享权益",
                    "subtitle": "支持改成券包、成长值、活动权益或会员说明。",
                    "buttonText": "查看权益",
                    "link": {"type": "page", "value": "/user/coupons"},
                },
                {"marginTop": "12px", "background": "linear-gradient(135deg, #fff7e6 0%, #ffffff 100%)", "borderRadius": "20px"},
            ),
            make_node(
                "user_member_banner",
                "Image",
                {"src": "https://images.unsplash.com/photo-1556742049-0cfed4f6a45d?auto=format&fit=crop&w=1200&q=80", "alt": "会员卡头部"},
                {"marginTop": "12px", "borderRadius": "20px"},
            ),
            make_node(
                "user_member_note",
                "Text",
                {"text": "可在这里展示会员等级、积分说明、生日礼与成长权益。", "fontSize": 14},
                {"marginTop": "8px", "fontSize": "14px", "color": "#646a73", "lineHeight": 1.7},
            ),
            make_node(
                "user_quick_grid",
                "QuickEntryGrid",
                {
                    "title": "快捷入口",
                    "variant": "card",
                    "columns": 4,
                    "items": [
                        {"label": "全部订单", "subtitle": "查看全部订单", "icon": "order", "unreadCount": 2, "link": {"type": "page", "value": "/pages/order/list"}},
                        {"label": "我的优惠券", "subtitle": "权益与优惠", "icon": "coupon", "badgeText": "HOT", "badgeTone": "gold", "link": {"type": "page", "value": "/pages/user/coupons"}},
                        {"label": "我的收藏", "subtitle": "商品与内容", "icon": "favorite", "badgeText": "NEW", "badgeTone": "red", "link": {"type": "page", "value": "/pages/user/favorites"}},
                        {"label": "地址管理", "subtitle": "收货地址维护", "icon": "address", "link": {"type": "page", "value": "/pages/user/address/list"}},
                    ],
                },
                {"marginTop": "12px", "padding": "12px", "backgroundColor": "#ffffff", "borderRadius": "20px"},
            ),
            make_node(
                "user_core",
                "UserMenu",
                {"showLoginButton": True},
                {"marginTop": "12px"},
            ),
            make_node(
                "user_orders",
                "OrderList",
                {"defaultStatus": ""},
                {"marginTop": "12px"},
            ),
            make_node(
                "user_after_sale",
                "AfterSaleEntry",
                {"title": "售后服务", "icon": "service", "supportedTypes": ["refund", "return_refund", "exchange"]},
                {"marginTop": "12px"},
            ),
            make_node(
                "user_nav",
                "BottomNavigation",
                {"source": "manual", **{**DEFAULT_PAGE_NAVIGATION, "defaultActive": 3}},
                {"marginTop": "16px"},
            ),
        ],
    )


def build_login_schema() -> dict:
    return make_page_schema(
        "登录",
        "/login",
        [
            make_node(
                "login_banner",
                "Image",
                {
                    "src": "https://images.unsplash.com/photo-1516321318423-f06f85e504b3?auto=format&fit=crop&w=1200&q=80",
                    "alt": "登录欢迎图",
                },
                {"marginTop": "12px", "borderRadius": "24px"},
            ),
            make_node(
                "login_tag",
                "Tag",
                {"text": "会员登录", "color": "red", "size": "large", "shape": "round", "tagSource": "manual"},
                {"marginTop": "12px"},
            ),
            make_node(
                "login_desc",
                "Text",
                {"text": "可单独编辑欢迎图、登录说明、协议提醒、第三方登录占位和登录核心表单。", "fontSize": 14},
                {"marginTop": "8px", "fontSize": "14px", "color": "#646a73", "lineHeight": 1.7},
            ),
            make_node(
                "login_panel_core",
                "LoginPanel",
                {
                    "badgeText": "会员中心",
                    "title": "欢迎登录商城",
                    "subtitle": "登录后即可同步订单、购物车、优惠券与会员资料。",
                    "tipText": "支持用户名或邮箱登录，认证成功后自动返回上一业务页。",
                    "submitText": "立即登录",
                    "loadingText": "登录中...",
                    "footerPrefix": "还没有账号？",
                    "footerActionText": "去注册",
                    "identifierPlaceholder": "请输入用户名或邮箱",
                    "passwordPlaceholder": "请输入密码",
                    "redirectPath": "/pages/user/index",
                    "registerPath": "/pages/register/index",
                },
                {"marginTop": "12px"},
            ),
            make_node(
                "login_agreement_note",
                "Text",
                {"text": "登录即表示你已阅读并同意《用户协议》《隐私政策》及平台服务条款。", "fontSize": 12},
                {"marginTop": "8px", "fontSize": "12px", "color": "#8c8c8c", "lineHeight": 1.7, "textAlign": "center"},
            ),
            make_node(
                "login_third_party_title",
                "Text",
                {"text": "第三方快捷登录", "fontSize": 14},
                {"marginTop": "12px", "fontSize": "14px", "fontWeight": 700, "color": "#1f2329", "textAlign": "center"},
            ),
            make_node(
                "login_third_party_grid",
                "Grid",
                {"columns": 3},
                {"marginTop": "12px", "padding": "12px", "backgroundColor": "#ffffff", "borderRadius": "20px", "gap": "8px"},
                [
                    make_node("login_third_party_wechat", "Button", {"text": "微信登录", "type": "default"}),
                    make_node("login_third_party_apple", "Button", {"text": "Apple 登录", "type": "default"}),
                    make_node("login_third_party_sms", "Button", {"text": "短信登录", "type": "default"}),
                ],
            ),
            make_node(
                "login_guest_button",
                "Button",
                {"text": "先逛逛商城", "type": "default", "link": {"type": "page", "value": "/"}},
                {"marginTop": "12px"},
            ),
        ],
    )


def seed_demo_storefront(db: Session) -> None:
    member_levels = [
        {"name": "普通会员", "code": "regular", "icon": "user", "min_points": 0, "sort_order": 10, "is_default": True},
        {"name": "银卡会员", "code": "silver", "icon": "star", "min_points": 100, "sort_order": 20, "is_default": False},
        {"name": "金卡会员", "code": "gold", "icon": "crown", "min_points": 300, "sort_order": 30, "is_default": False},
    ]
    for definition in member_levels:
        exists = db.scalar(select(MemberLevel).where(MemberLevel.code == definition["code"]))
        if exists is None:
            db.add(MemberLevel(enabled=True, **definition))
    db.flush()

    if db.scalar(select(ProductCategory.id).limit(1)) is None:
        fashion = ProductCategory(name="时尚女装", code="fashion", description="春夏流行单品", sort_order=10)
        digital = ProductCategory(name="数码潮玩", code="digital", description="热门数码与配件", sort_order=20)
        home = ProductCategory(name="家居生活", code="home", description="提升居家幸福感", sort_order=30)
        db.add_all([fashion, digital, home])
        db.flush()

        db.add_all(
            [
                ProductCategory(name="连衣裙", code="dress", parent_id=fashion.id, description="轻盈连衣裙", sort_order=11),
                ProductCategory(name="外套", code="coat", parent_id=fashion.id, description="通勤外套", sort_order=12),
                ProductCategory(name="手机", code="phone", parent_id=digital.id, description="旗舰手机", sort_order=21),
                ProductCategory(name="耳机", code="earphone", parent_id=digital.id, description="无线耳机", sort_order=22),
                ProductCategory(name="香薰", code="aroma", parent_id=home.id, description="香氛好物", sort_order=31),
                ProductCategory(name="收纳", code="storage", parent_id=home.id, description="收纳整理", sort_order=32),
            ]
        )
        db.flush()

    if db.scalar(select(Product.id).limit(1)) is None:
        category_by_code = {
            item.code: item for item in db.scalars(select(ProductCategory)).all()
        }
        products = [
            {
                "name": "云感连衣裙",
                "slug": "cloud-dress",
                "category": "dress",
                "price": Decimal("199.00"),
                "market_price": Decimal("259.00"),
                "stock": 66,
                "subtitle": "轻盈垂感，通勤约会两相宜",
                "cover_image": "https://images.unsplash.com/photo-1496747611176-843222e1e57c?auto=format&fit=crop&w=900&q=80",
            },
            {
                "name": "轻奢香薰礼盒",
                "slug": "aroma-gift-box",
                "category": "aroma",
                "price": Decimal("89.00"),
                "market_price": Decimal("129.00"),
                "stock": 120,
                "subtitle": "三款人气香型组合",
                "cover_image": "https://images.unsplash.com/photo-1616627561839-074385245ff6?auto=format&fit=crop&w=900&q=80",
            },
        ]
        for item in products:
            product = Product(
                category_id=category_by_code[item["category"]].id,
                name=item["name"],
                slug=item["slug"],
                subtitle=item["subtitle"],
                description=f"{item['name']} 演示商品描述",
                price=item["price"],
                market_price=item["market_price"],
                stock=item["stock"],
                cover_image=item["cover_image"],
                images=[item["cover_image"]],
                status=ProductStatus.active,
            )
            db.add(product)
            db.flush()
            sync_product_catalog(db, product, [], [])

        phone = Product(
            category_id=category_by_code["phone"].id,
            name="Aurora X 手机",
            slug="aurora-x-phone",
            subtitle="双配色多规格旗舰机",
            description="Aurora X 是用于前台联调的多规格演示商品。",
            price=Decimal("3999.00"),
            market_price=Decimal("4299.00"),
            stock=28,
            cover_image="https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?auto=format&fit=crop&w=900&q=80",
            images=[
                "https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?auto=format&fit=crop&w=900&q=80",
                "https://images.unsplash.com/photo-1510557880182-3d4d3cba35a5?auto=format&fit=crop&w=900&q=80",
            ],
            status=ProductStatus.active,
        )
        db.add(phone)
        db.flush()
        sync_product_catalog(
            db,
            phone,
            [
                ProductSpecPayload(
                    name="颜色",
                    values=[ProductSpecValuePayload(value="星空黑"), ProductSpecValuePayload(value="月光白")],
                ),
                ProductSpecPayload(
                    name="存储",
                    values=[ProductSpecValuePayload(value="256G"), ProductSpecValuePayload(value="512G")],
                ),
            ],
            [
                ProductSkuPayload(
                    sku_code="AURORA-BLACK-256",
                    title="星空黑 / 256G",
                    price=Decimal("3999.00"),
                    market_price=Decimal("4299.00"),
                    stock=10,
                    image=phone.images[0],
                    specs=[{"spec_name": "颜色", "spec_value": "星空黑"}, {"spec_name": "存储", "spec_value": "256G"}],
                ),
                ProductSkuPayload(
                    sku_code="AURORA-BLACK-512",
                    title="星空黑 / 512G",
                    price=Decimal("4399.00"),
                    market_price=Decimal("4699.00"),
                    stock=8,
                    image=phone.images[0],
                    specs=[{"spec_name": "颜色", "spec_value": "星空黑"}, {"spec_name": "存储", "spec_value": "512G"}],
                ),
                ProductSkuPayload(
                    sku_code="AURORA-WHITE-256",
                    title="月光白 / 256G",
                    price=Decimal("3999.00"),
                    market_price=Decimal("4299.00"),
                    stock=6,
                    image=phone.images[1],
                    specs=[{"spec_name": "颜色", "spec_value": "月光白"}, {"spec_name": "存储", "spec_value": "256G"}],
                ),
                ProductSkuPayload(
                    sku_code="AURORA-WHITE-512",
                    title="月光白 / 512G",
                    price=Decimal("4399.00"),
                    market_price=Decimal("4699.00"),
                    stock=4,
                    image=phone.images[1],
                    specs=[{"spec_name": "颜色", "spec_value": "月光白"}, {"spec_name": "存储", "spec_value": "512G"}],
                ),
            ],
        )

    customer = db.scalar(select(Customer).where(Customer.phone == "18800000001"))
    if customer is None:
        customer = Customer(
            name="演示会员",
            email="demo.customer@example.com",
            phone="18800000001",
            tags=["vip", "new"],
            points=128,
        )
        db.add(customer)
        db.flush()
    sync_customer_member_level(db, customer)

    if db.scalar(select(Announcement.id).limit(1)) is None:
        db.add_all(
            [
                Announcement(content="全场满 199 元包邮，会员券可叠加使用", sort_order=10, enabled=True),
                Announcement(content="春季上新专场今日 20:00 截止，先到先得", sort_order=20, enabled=True),
            ]
        )

    coupon_template = db.scalar(select(CouponTemplate).where(CouponTemplate.name == "新人立减券"))
    if coupon_template is None:
        coupon_template = CouponTemplate(
            name="新人立减券",
            type=CouponTemplateType.fixed,
            value=Decimal("20.00"),
            min_order_amount=Decimal("99.00"),
            valid_days=30,
            total_quantity=0,
            issued_quantity=0,
            used_quantity=0,
            per_user_limit=2,
            goods_scope=CouponGoodsScope.all,
            description="演示环境默认发放的新客优惠券",
            enabled=True,
        )
        db.add(coupon_template)
        db.flush()

    customer_coupon_exists = db.scalar(
        select(UserCoupon.id).where(UserCoupon.customer_id == customer.id, UserCoupon.template_id == coupon_template.id)
        .limit(1)
    )
    if customer_coupon_exists is None:
        issue_coupon_instances(db, template_id=coupon_template.id, customer_ids=[customer.id], quantity_per_user=1)

    pages_to_seed = {
        "home": ("首页", "mobile", build_home_schema(), "home", "default"),
        "category": ("分类页", "mobile", build_category_schema(), "category", "default"),
        "activity": ("春季上新", "mobile", build_activity_schema(), "activity", "default"),
        "product-detail": ("商品详情", "mobile", build_product_detail_schema(), "product-detail", "default"),
        "cart": ("购物车", "mobile", build_cart_schema(), "cart", "default"),
        "user": ("个人中心", "mobile", build_user_schema(), "user", "default"),
        "login": ("登录页", "mobile", build_login_schema(), "login", "default"),
    }
    published_at = datetime.now(timezone.utc)
    for slug, (name, terminal_type, schema, category, variant) in pages_to_seed.items():
        page = db.scalar(select(Page).where(Page.slug == slug))
        if page is None:
            page = Page(
                name=name,
                slug=slug,
                terminal_type=terminal_type,
                status=PageStatus.published,
                page_schema=schema,
                navigation=DEFAULT_PAGE_NAVIGATION,
                published_slug=slug,
                published_navigation=DEFAULT_PAGE_NAVIGATION,
                published_schema=schema,
                published_at=published_at,
            )
            db.add(page)
            db.flush()
        else:
            page.name = name
            page.terminal_type = terminal_type
            page.page_schema = schema
            page.navigation = DEFAULT_PAGE_NAVIGATION
            page.published_slug = slug
            page.published_navigation = DEFAULT_PAGE_NAVIGATION
            page.published_schema = schema
            page.status = PageStatus.published
            page.published_at = published_at

        template = db.scalar(select(PageTemplate).where(PageTemplate.name == f"{name}模板"))
        if template is None:
            template = PageTemplate(name=f"{name}模板")
            db.add(template)
        template.description = f"{name}默认模板，可一键复制为新页面。"
        template.source_page_id = page.id
        template.template_schema = schema
        template.template_navigation = DEFAULT_PAGE_NAVIGATION
        template.category = category
        template.variant = variant
        template.is_system = True

    demo_phone = db.scalar(select(Product).where(Product.slug == "aurora-x-phone"))
    if demo_phone is not None and demo_phone.skus and db.scalar(select(Seckill.id).limit(1)) is None:
        db.add(
            Seckill(
                product_id=demo_phone.id,
                sku_id=demo_phone.skus[0].id,
                seckill_price=Decimal("3599.00"),
                stock=5,
                sold=0,
                limit_per_user=1,
                start_time=datetime.now(timezone.utc) - timedelta(hours=1),
                end_time=datetime.now(timezone.utc) + timedelta(days=3),
                status=SeckillStatus.ongoing,
                enabled=True,
            )
        )


def seed_after_sale_basics(db: Session) -> None:
    for definition in DEFAULT_RETURN_WAREHOUSES:
        exists = db.scalar(select(ReturnWarehouse).where(ReturnWarehouse.name == definition["name"]))
        if exists is None:
            db.add(ReturnWarehouse(**definition))
    for definition in DEFAULT_AFTER_SALE_TYPE_CONFIGS:
        exists = db.scalar(select(AfterSaleTypeConfig).where(AfterSaleTypeConfig.code == definition["code"]))
        if exists is None:
            db.add(AfterSaleTypeConfig(**definition))
