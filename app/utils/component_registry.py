COMPONENT_REGISTRY = [
    {
        "type": "Banner",
        "label": "Banner",
        "schema": {"props": {"autoplay": True, "interval": 3000, "slides": []}, "style": {"marginTop": "12px"}, "layout": {"x": 0, "y": 0, "w": 24, "h": 6}},
    },
    {
        "type": "Carousel",
        "label": "Carousel",
        "schema": {"props": {"autoplay": True, "interval": 3000, "slides": []}, "style": {"marginTop": "12px"}, "layout": {"x": 0, "y": 0, "w": 24, "h": 6}},
    },
    {
        "type": "ActivityFloorNav",
        "label": "Activity Floor Nav",
        "schema": {
            "props": {
                "title": "活动楼层",
                "items": [
                    {"label": "优惠专区", "targetId": "activity_promotion_zone"},
                    {"label": "秒杀专区", "targetId": "activity_seckill_zone"},
                ],
            },
            "style": {"marginTop": "12px"},
            "layout": {"x": 0, "y": 4, "w": 24, "h": 2},
        },
    },
    {
        "type": "ProductList",
        "label": "Product List",
        "schema": {
            "props": {
                "title": "Popular Products",
                "limit": 8,
                "dataSource": "newest",
                "displayStyle": "card",
                "badgeDisplay": "auto",
                "priceDisplay": "best",
            },
            "style": {"padding": "12px"},
            "layout": {"x": 0, "y": 6, "w": 24, "h": 8},
        },
    },
    {
        "type": "PromotionZone",
        "label": "Promotion Zone",
        "schema": {
            "props": {
                "title": "活动优惠专区",
                "subtitle": "自动承接后台指定商品优惠，展示优惠标签、划线价与优惠价。",
                "coverImage": "https://images.unsplash.com/photo-1520607162513-77705c0f0d4a?auto=format&fit=crop&w=1200&q=80",
                "coverAlt": "优惠专区头图",
                "moreText": "查看更多",
                "moreLink": {"type": "page", "value": "/goods/list?marketing=promotion"},
                "limit": 8,
                "columns": 2,
                "displayStyle": "card",
                "badgeDisplay": "promotion",
                "priceDisplay": "promotion",
            },
            "style": {"marginTop": "12px", "padding": "12px", "backgroundColor": "#ffffff", "borderRadius": "18px"},
            "layout": {"x": 0, "y": 8, "w": 24, "h": 10},
        },
    },
    {
        "type": "SeckillZone",
        "label": "Seckill Zone",
        "schema": {
            "props": {
                "title": "活动秒杀专区",
                "subtitle": "自动聚合后台秒杀活动，商品卡展示秒杀标签、原价和秒杀价。",
                "coverImage": "https://images.unsplash.com/photo-1512436991641-6745cdb1723f?auto=format&fit=crop&w=1200&q=80",
                "coverAlt": "秒杀专区头图",
                "moreText": "查看更多",
                "moreLink": {"type": "page", "value": "/goods/list?marketing=seckill"},
                "limit": 8,
                "columns": 2,
                "displayStyle": "card",
                "badgeDisplay": "seckill",
                "priceDisplay": "seckill",
            },
            "style": {"marginTop": "12px", "padding": "12px", "backgroundColor": "#fff7f7", "borderRadius": "18px"},
            "layout": {"x": 0, "y": 18, "w": 24, "h": 10},
        },
    },
    {
        "type": "Text",
        "label": "Text",
        "schema": {"props": {"text": "Hello world"}, "style": {"fontSize": "16px", "color": "#111111"}, "layout": {"x": 0, "y": 0, "w": 24, "h": 2}},
    },
    {
        "type": "Image",
        "label": "Image",
        "schema": {"props": {"src": "https://example.com/banner.png", "alt": "Banner"}, "style": {"width": "100%", "borderRadius": "8px"}, "layout": {"x": 0, "y": 0, "w": 24, "h": 6}},
    },
    {
        "type": "Tag",
        "label": "Tag",
        "schema": {"props": {"text": "新品", "color": "blue", "size": "middle", "shape": "default", "tagSource": "manual", "libraryTagId": None}, "style": {"marginTop": "8px"}, "layout": {"x": 0, "y": 0, "w": 8, "h": 1}},
    },
    {
        "type": "ScrollNotice",
        "label": "Scroll Notice",
        "schema": {
            "props": {
                "source": "manual",
                "messages": [
                    {"text": "欢迎来到店铺首页", "link": {"type": "page", "value": "/pages/home"}},
                    {"text": "新品上架，限时优惠", "link": {"type": "page", "value": "/pages/activity"}},
                ],
                "speed": 30,
                "direction": "left",
                "backgroundColor": "#fffbe6",
                "textColor": "#d48806",
                "fontSize": 14,
                "showIcon": True,
                "gap": 32,
            },
            "style": {"marginTop": "12px"},
            "layout": {"x": 0, "y": 0, "w": 24, "h": 2},
        },
    },
    {
        "type": "BottomNavigation",
        "label": "Bottom Navigation",
        "schema": {
            "props": {
                "source": "manual",
                "pageId": None,
                "tabs": [
                    {"label": "首页", "icon": "home", "link": {"type": "page", "value": "/"}},
                    {"label": "分类", "icon": "appstore", "link": {"type": "page", "value": "/category"}},
                ],
                "activeColor": "#1677ff",
                "inactiveColor": "#8c8c8c",
                "defaultActive": 0,
                "backgroundColor": "#ffffff",
            },
            "style": {"marginTop": "12px"},
            "layout": {"x": 0, "y": 0, "w": 24, "h": 2},
        },
    },
    {
        "type": "SearchBar",
        "label": "Search Bar",
        "schema": {"props": {"placeholder": "Search products"}, "style": {"padding": "12px", "backgroundColor": "#f5f5f5", "borderRadius": "8px"}, "layout": {"x": 0, "y": 0, "w": 24, "h": 2}},
    },
    {
        "type": "Spacer",
        "label": "Spacer",
        "schema": {"props": {"height": "16px"}, "style": {"height": "16px"}, "layout": {"x": 0, "y": 0, "w": 24, "h": 1}},
    },
    {
        "type": "Grid",
        "label": "Grid",
        "schema": {"props": {"columns": 2}, "style": {"display": "grid", "gap": "12px"}, "layout": {"x": 0, "y": 0, "w": 24, "h": 6}},
    },
    {
        "type": "QuickEntryGrid",
        "label": "Quick Entry Grid",
        "schema": {
            "props": {
                "title": "快捷入口",
                "variant": "card",
                "columns": 4,
                "items": [
                    {"label": "全部订单", "subtitle": "查看全部订单", "icon": "order", "unreadCount": 2, "link": {"type": "page", "value": "/pages/order/list"}},
                    {"label": "我的优惠券", "subtitle": "优惠与权益", "icon": "coupon", "badgeText": "HOT", "badgeTone": "gold", "link": {"type": "page", "value": "/pages/user/coupons"}},
                ],
            },
            "style": {"marginTop": "12px"},
            "layout": {"x": 0, "y": 0, "w": 24, "h": 4},
        },
    },
    {
        "type": "ServiceGuaranteeBar",
        "label": "Service Guarantee Bar",
        "schema": {
            "props": {
                "title": "服务保障",
                "variant": "card",
                "columns": 4,
                "items": [
                    {"title": "正品保障", "description": "官方正品", "icon": "shield", "action": "modal", "modalTitle": "正品保障", "modalContent": "平台精选官方正品，支持质检与售后保障。"},
                    {"title": "极速发货", "description": "24小时出库", "icon": "truck", "action": "modal", "modalTitle": "极速发货", "modalContent": "工作日付款后优先配货，最快当天发出。"},
                ],
            },
            "style": {"marginTop": "12px"},
            "layout": {"x": 0, "y": 0, "w": 24, "h": 3},
        },
    },
    {
        "type": "CouponBanner",
        "label": "Coupon Banner",
        "schema": {"props": {"couponCode": "WELCOME10", "title": "New user discount"}, "style": {"padding": "12px", "backgroundColor": "#fff7e6", "borderRadius": "8px"}, "layout": {"x": 0, "y": 0, "w": 24, "h": 3}},
    },
    {
        "type": "CouponCard",
        "label": "Coupon Card",
        "schema": {
            "props": {"couponTemplateId": 1, "title": "Starter Coupon", "subtitle": "Claim and use at checkout"},
            "style": {"padding": "12px", "backgroundColor": "#fff7e6", "borderRadius": "8px"},
            "layout": {"x": 0, "y": 0, "w": 24, "h": 3},
        },
    },
    {
        "type": "CountdownTimer",
        "label": "Countdown Timer",
        "schema": {
            "props": {"title": "Campaign Countdown", "endTime": "2026-12-31T23:59:59Z"},
            "style": {"padding": "12px", "backgroundColor": "#fff1f2", "borderRadius": "8px"},
            "layout": {"x": 0, "y": 0, "w": 24, "h": 2},
        },
    },
    {
        "type": "PaymentButton",
        "label": "Payment Button",
        "doc": "props: paymentChannel, orderSource, successRedirect. Frontends call POST /api/orders/{order_id}/pay on click.",
        "schema": {
            "props": {"text": "Pay now", "paymentChannel": "wechat_pay", "orderSource": {"mode": "current_order", "customAmount": None}, "successRedirect": "/pages/pay-success"},
            "style": {"width": "100%", "height": "44px", "backgroundColor": "#07c160", "color": "#ffffff", "borderRadius": "8px"},
            "layout": {"x": 0, "y": 0, "w": 24, "h": 2},
            "events": [{"name": "onClick", "action": "launchPayment"}],
        },
    },
    {
        "type": "PointsMallCore",
        "label": "Points Mall Core",
        "schema": {
            "props": {"title": "积分商城", "subtitle": "支持积分商品浏览、筛选、推荐与兑换入口。"},
            "style": {"marginTop": "12px"},
            "layout": {"x": 0, "y": 0, "w": 24, "h": 8},
        },
    },
    {
        "type": "PointsProductDetailCore",
        "label": "Points Product Detail Core",
        "schema": {
            "props": {"buyButtonText": "立即兑换"},
            "style": {"marginTop": "12px"},
            "layout": {"x": 0, "y": 0, "w": 24, "h": 8},
        },
    },
    {
        "type": "PointsCheckoutCore",
        "label": "Points Checkout Core",
        "schema": {
            "props": {"submitText": "提交兑换订单"},
            "style": {"marginTop": "12px"},
            "layout": {"x": 0, "y": 0, "w": 24, "h": 8},
        },
    },
    {
        "type": "PointsRecordsCore",
        "label": "Points Records Core",
        "schema": {
            "props": {"title": "积分明细", "emptyText": "暂无积分记录"},
            "style": {"marginTop": "12px"},
            "layout": {"x": 0, "y": 0, "w": 24, "h": 6},
        },
    },
    {
        "type": "FreightCalculator",
        "label": "Freight Calculator",
        "doc": "props: templateId, defaultProvince, totalPiece, totalWeight. Frontends call POST /api/freight/calculate to preview freight.",
        "schema": {
            "props": {
                "templateId": 1,
                "defaultProvince": "广东",
                "city": "深圳",
                "district": "南山区",
                "totalPiece": 1,
                "totalWeight": 1,
                "displayLabel": "运费",
            },
            "style": {"width": "100%", "backgroundColor": "#ffffff", "borderRadius": "8px", "padding": "12px"},
            "layout": {"x": 0, "y": 0, "w": 24, "h": 3},
        },
    },
    {
        "type": "FormImageUpload",
        "label": "Image Upload",
        "schema": {"props": {"label": "上传图片", "name": "images", "required": False, "maxImages": 6}, "style": {}, "layout": {"x": 0, "y": 0, "w": 24, "h": 3}},
    },
    {
        "type": "ProductImages",
        "label": "Product Images",
        "schema": {"props": {"productSource": "current", "productId": None}, "style": {}, "layout": {"x": 0, "y": 0, "w": 24, "h": 6}},
    },
    {
        "type": "ProductPrice",
        "label": "Product Price",
        "schema": {
            "props": {
                "productSource": "current",
                "productId": None,
                "cardStyle": {"backgroundColor": "#ffffff", "borderRadius": 12},
            },
            "style": {},
            "layout": {"x": 0, "y": 0, "w": 24, "h": 3},
        },
    },
    {
        "type": "ProductSpecSelector",
        "label": "Product Spec Selector",
        "schema": {
            "props": {
                "productSource": "current",
                "productId": None,
                "cardStyle": {"backgroundColor": "#ffffff", "borderRadius": 12},
            },
            "style": {},
            "layout": {"x": 0, "y": 0, "w": 24, "h": 4},
        },
    },
    {
        "type": "AddToCartButton",
        "label": "Add To Cart Button",
        "schema": {
            "props": {
                "productSource": "current",
                "productId": None,
                "buttonText": "加入购物车",
                "action": "add_to_cart",
            },
            "style": {},
            "layout": {"x": 0, "y": 0, "w": 24, "h": 2},
        },
    },
    {
        "type": "ProductReviews",
        "label": "Product Reviews",
        "schema": {
            "props": {
                "title": "商品评价",
                "productSource": "current",
                "productId": None,
                "showRatingSummary": True,
                "sortBy": "newest",
                "pageSize": 10,
                "showLoadMore": True,
                "cardStyle": {"backgroundColor": "#ffffff", "borderRadius": 12},
            },
            "style": {},
            "layout": {"x": 0, "y": 0, "w": 24, "h": 8},
        },
    },
    {
        "type": "ReviewSubmitForm",
        "label": "Review Submit Form",
        "schema": {
            "props": {
                "title": "发表评价",
                "productSource": "current",
                "productId": None,
                "showAnonymousOption": True,
                "maxImages": 6,
                "submitText": "发表评价",
                "successRedirect": {"type": "page", "value": "/pages/order/list"},
                "cardStyle": {"backgroundColor": "#ffffff", "borderRadius": 12},
            },
            "style": {},
            "layout": {"x": 0, "y": 0, "w": 24, "h": 8},
        },
    },
    {
        "type": "FeedbackForm",
        "label": "Feedback Form",
        "schema": {
            "props": {
                "title": "意见反馈",
                "feedbackTypes": [{"label": "建议", "value": "suggestion"}, {"label": "问题反馈", "value": "bug"}, {"label": "其他", "value": "other"}],
                "showContactField": True,
                "showImageUpload": True,
                "maxImages": 6,
                "submitText": "提交反馈",
                "cardStyle": {"backgroundColor": "#ffffff", "borderRadius": 12},
            },
            "style": {},
            "layout": {"x": 0, "y": 0, "w": 24, "h": 8},
        },
    },
    {
        "type": "LoginPanel",
        "label": "Login Panel",
        "schema": {
            "props": {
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
            "style": {},
            "layout": {"x": 0, "y": 0, "w": 24, "h": 10},
        },
    },
    {
        "type": "LikeButton",
        "label": "Like Button",
        "schema": {
            "props": {"targetType": "review", "targetId": None, "icon": "heart", "showCount": True, "initialLiked": False, "count": 12},
            "style": {},
            "layout": {"x": 0, "y": 0, "w": 8, "h": 2},
        },
    },
]
