from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.config import settings


def auth_headers(client: TestClient) -> dict[str, str]:
    register_resp = client.post(
        "/api/auth/register",
        json={
            "username": "admin",
            "email": "admin@example.com",
            "phone": "13800000000",
            "password": "Admin12345",
        },
    )
    assert register_resp.status_code == 200

    login_resp = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "Admin12345"},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_default_admin_can_login_without_registration(client: TestClient) -> None:
    login_resp = client.post(
        "/api/auth/login",
        json={"username": settings.default_admin_email, "password": settings.default_admin_password},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    me_resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    profile = me_resp.json()
    assert profile["email"] == settings.default_admin_email
    assert profile["is_superuser"] is True
    assert any(role["code"] == "admin" for role in profile["roles"])


def test_default_admin_login_repairs_existing_admin_account(client: TestClient) -> None:
    register_resp = client.post(
        "/api/auth/register",
        json={
            "username": "admin",
            "email": "admin@example.com",
            "phone": "13800000000",
            "password": "Admin12345",
        },
    )
    assert register_resp.status_code == 200

    login_resp = client.post(
        "/api/auth/login",
        json={"username": settings.default_admin_email, "password": settings.default_admin_password},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    me_resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    profile = me_resp.json()
    assert profile["username"] == "admin"
    assert profile["email"] == settings.default_admin_email
    assert profile["is_superuser"] is True
    assert any(role["code"] == "admin" for role in profile["roles"])


def test_member_levels_and_customers_endpoints_can_render_admin_pages(client: TestClient) -> None:
    headers = auth_headers(client)

    member_levels_resp = client.get("/api/member-levels", headers=headers)
    assert member_levels_resp.status_code == 200
    member_levels = member_levels_resp.json()
    assert isinstance(member_levels, list)
    assert member_levels
    assert all(isinstance(item["created_at"], str) for item in member_levels if item["created_at"] is not None)
    assert all(isinstance(item["updated_at"], str) for item in member_levels if item["updated_at"] is not None)

    customers_resp = client.get("/api/customers?page=1&page_size=10", headers=headers)
    assert customers_resp.status_code == 200
    assert "items" in customers_resp.json()


def test_customer_and_promotion_management(client: TestClient) -> None:
    headers = auth_headers(client)

    customer_resp = client.post(
        "/api/customers",
        json={
            "name": "测试客户",
            "email": "customer@example.com",
            "phone": "13900000000",
            "tags": ["vip"],
        },
        headers=headers,
    )
    assert customer_resp.status_code == 200
    customer = customer_resp.json()

    customer_patch = client.patch(
        f"/api/customers/{customer['id']}",
        json={"tags": ["vip", "repeat"]},
        headers=headers,
    )
    assert customer_patch.status_code == 200
    assert customer_patch.json()["tags"] == ["vip", "repeat"]

    promotion_resp = client.post(
        "/api/promotions",
        json={
            "name": "新客立减",
            "code": "NEW10",
            "discount_type": "fixed",
            "discount_value": "10.00",
            "is_active": True,
        },
        headers=headers,
    )
    assert promotion_resp.status_code == 200
    promotion = promotion_resp.json()

    promotion_patch = client.patch(
        f"/api/promotions/{promotion['id']}",
        json={"discount_value": "20.00"},
        headers=headers,
    )
    assert promotion_patch.status_code == 200
    assert promotion_patch.json()["discount_value"] == "20.00"

    customer_list = client.get("/api/customers?page=1&page_size=10&sort_by=id&sort_order=desc", headers=headers)
    assert customer_list.status_code == 200
    assert customer_list.json()["total"] >= 1

    promotion_list = client.get("/api/promotions?page=1&page_size=10&is_active=true", headers=headers)
    assert promotion_list.status_code == 200
    assert promotion_list.json()["total"] >= 1


def test_payment_config_binding_management(client: TestClient) -> None:
    headers = auth_headers(client)

    config_resp = client.post(
        "/api/payment-configs",
        json={
            "channel": "wechat_pay",
            "merchant_name": "演示微信商户",
            "merchant_id": "wx-demo-001",
            "api_key": "demo-secret",
            "callback_url": "https://api.example.com/api/payment/callback/wechat_pay",
            "is_sandbox": True,
            "is_active": True,
        },
        headers=headers,
    )
    assert config_resp.status_code == 200
    config = config_resp.json()
    assert config["is_active"] is True

    list_resp = client.get("/api/payment-configs?page=1&page_size=10&channel=wechat_pay", headers=headers)
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 1

    active_resp = client.get("/api/payment-configs/binding/active", headers=headers)
    assert active_resp.status_code == 200
    assert len(active_resp.json()) == 1

    deactivate_resp = client.post(
        f"/api/payment-configs/{config['id']}/activate",
        json={"is_active": True},
        headers=headers,
    )
    assert deactivate_resp.status_code == 200
    assert deactivate_resp.json()["is_active"] is True


def test_main_business_flow(client: TestClient) -> None:
    headers = auth_headers(client)

    customer_resp = client.post(
        "/api/customers",
        json={"name": "测试客户", "phone": "13900000001", "tags": ["smoke"]},
        headers=headers,
    )
    assert customer_resp.status_code == 200
    customer = customer_resp.json()

    category_resp = client.post(
        "/api/product-categories",
        json={"name": "默认分类", "code": "default"},
        headers=headers,
    )
    assert category_resp.status_code == 200
    category = category_resp.json()

    product_resp = client.post(
        "/api/products",
        json={
            "category_id": category["id"],
            "name": "测试商品",
            "slug": "test-product",
            "price": "99.00",
            "stock": 20,
            "images": [],
            "status": "active",
        },
        headers=headers,
    )
    assert product_resp.status_code == 200
    product = product_resp.json()

    components_resp = client.get("/api/components")
    assert components_resp.status_code == 200
    assert any(item["type"] == "PaymentButton" for item in components_resp.json())

    page_schema = {
        "id": "page_root",
        "type": "Page",
        "props": {"title": "首页", "route": "/home"},
        "style": {"backgroundColor": "#ffffff"},
        "layout": {"width": "100%", "minHeight": "100vh"},
        "children": [
            {
                "id": "pay_btn_1",
                "type": "PaymentButton",
                "props": {
                    "text": "立即支付",
                    "paymentChannel": "wechat_pay",
                    "orderSource": {"mode": "current_order", "customAmount": None},
                    "successRedirect": "/pages/pay-success",
                },
                "style": {
                    "width": "100%",
                    "height": "44px",
                    "backgroundColor": "#07c160",
                    "color": "#ffffff",
                    "borderRadius": "8px",
                },
                "layout": {"x": 0, "y": 0, "w": 24, "h": 2},
                "children": [],
            }
        ],
    }
    page_resp = client.post(
        "/api/pages",
        json={"name": "首页", "slug": "home-page", "terminal_type": "web", "page_schema": page_schema},
        headers=headers,
    )
    assert page_resp.status_code == 200
    page = page_resp.json()

    publish_resp = client.post(f"/api/pages/{page['id']}/publish", headers=headers)
    assert publish_resp.status_code == 200
    assert publish_resp.json()["status"] == "published"

    published_resp = client.get(f"/api/pages/{page['id']}/published", headers=headers)
    assert published_resp.status_code == 200
    assert published_resp.json()["source"] == "cache"

    published_by_slug_resp = client.get("/api/pages/published/by-slug/home-page")
    assert published_by_slug_resp.status_code == 200
    assert published_by_slug_resp.json()["slug"] == "home-page"
    assert published_by_slug_resp.json()["source"] == "cache"

    page_by_slug_resp = client.get("/api/pages/by-slug", params={"slug": "home-page"}, headers=headers)
    assert page_by_slug_resp.status_code == 200
    assert page_by_slug_resp.json()["slug"] == "home-page"
    assert page_by_slug_resp.json()["page_schema"]["children"][0]["id"] == "pay_btn_1"

    order_resp = client.post(
        "/api/orders",
        json={"customer_id": customer["id"], "items": [{"product_id": product["id"], "quantity": 2}]},
        headers=headers,
    )
    assert order_resp.status_code == 200
    order = order_resp.json()
    assert order["status"] == "pending"
    assert order["customer_name"] == "测试客户"
    assert order["customer_account"] == "13900000001"
    assert order["items"][0]["sku_code"] is not None
    assert "sku_specs" in order["items"][0]

    pay_resp = client.post(
        f"/api/orders/{order['id']}/pay",
        json={"channel": "wechat_pay"},
        headers=headers,
    )
    assert pay_resp.status_code == 200
    payment = pay_resp.json()

    callback_resp = client.post(
        "/api/payment/callback/wechat_pay",
        json={
            "transaction_id": payment["credential"]["out_trade_no"],
            "status": "success",
            "signature": "demo",
        },
    )
    assert callback_resp.status_code == 200

    order_after_resp = client.get(f"/api/orders/{order['id']}", headers=headers)
    assert order_after_resp.status_code == 200
    order_after = order_after_resp.json()
    assert order_after["status"] == "paid"
    assert order_after["payment_status"] == "success"
    assert order_after["customer_name"] == "测试客户"
    assert order_after["customer_account"] == "13900000001"


def test_storefront_profile_and_order_flow(client: TestClient) -> None:
    headers = auth_headers(client)

    profile_resp = client.get("/api/store/me", headers=headers)
    assert profile_resp.status_code == 200
    profile = profile_resp.json()
    assert profile["username"] == "admin"
    assert profile["customer_id"] >= 1

    update_profile_resp = client.patch(
        "/api/store/me",
        json={"username": "shopper", "phone": "13800009999"},
        headers=headers,
    )
    assert update_profile_resp.status_code == 200
    assert update_profile_resp.json()["username"] == "shopper"

    category_resp = client.post(
        "/api/product-categories",
        json={"name": "Storefront分类", "code": "storefront-cat"},
        headers=headers,
    )
    assert category_resp.status_code == 200
    category = category_resp.json()

    template_resp = client.post(
        "/api/freight-templates",
        json={
            "name": "商城运费模板",
            "billing_type": "by_piece",
            "is_default": False,
            "rules": [
                {"regions": ["浙江省"], "first_piece": "1", "first_price": "8.00", "extra_piece": "1", "extra_price": "2.00", "free_shipping": False},
                {"regions": ["默认"], "free_shipping": True, "condition": "默认包邮"},
            ],
        },
        headers=headers,
    )
    assert template_resp.status_code == 200
    template = template_resp.json()

    product_resp = client.post(
        "/api/products",
        json={
            "category_id": category["id"],
            "name": "Storefront商品",
            "slug": "storefront-product",
            "price": "88.00",
            "stock": 8,
            "freight_template_id": template["id"],
            "weight": "1.20",
            "images": [],
            "status": "active",
        },
        headers=headers,
    )
    assert product_resp.status_code == 200
    product = product_resp.json()

    address_resp = client.post(
        "/api/user/address",
        json={"contact": "张三", "phone": "13800009999", "province": "浙江省", "city": "杭州市", "district": "西湖区", "detail": "文三路 1 号", "is_default": True},
        headers=headers,
    )
    assert address_resp.status_code == 200
    address = address_resp.json()["data"]

    order_resp = client.post(
        "/api/store/orders",
        json={"address_id": address["id"], "items": [{"product_id": product["id"], "quantity": 1}]},
        headers=headers,
    )
    assert order_resp.status_code == 200
    order = order_resp.json()
    assert order["customer_id"] == profile["customer_id"]
    assert order["customer_name"] == "shopper"
    assert order["customer_account"] == "admin@example.com"
    assert order["freight_amount"] == "8.00"
    assert order["payable_amount"] == "96.00"

    list_orders_resp = client.get("/api/store/orders", headers=headers)
    assert list_orders_resp.status_code == 200
    assert len(list_orders_resp.json()) == 1

    order_detail_resp = client.get(f"/api/store/orders/{order['id']}", headers=headers)
    assert order_detail_resp.status_code == 200
    assert order_detail_resp.json()["id"] == order["id"]

    coupons_resp = client.get("/api/store/coupons", headers=headers)
    assert coupons_resp.status_code == 200
    assert isinstance(coupons_resp.json(), list)


def test_payment_callback_rejects_amount_mismatch(client: TestClient) -> None:
    headers = auth_headers(client)

    customer_resp = client.post(
        "/api/customers",
        json={"name": "支付校验客户", "phone": "13900000088"},
        headers=headers,
    )
    assert customer_resp.status_code == 200
    customer = customer_resp.json()

    category_resp = client.post(
        "/api/product-categories",
        json={"name": "支付校验分类", "code": "payment-check"},
        headers=headers,
    )
    assert category_resp.status_code == 200
    category = category_resp.json()

    product_resp = client.post(
        "/api/products",
        json={
            "category_id": category["id"],
            "name": "支付校验商品",
            "slug": "payment-check-product",
            "price": "66.00",
            "stock": 3,
            "images": [],
            "status": "active",
        },
        headers=headers,
    )
    assert product_resp.status_code == 200
    product = product_resp.json()

    order_resp = client.post(
        "/api/orders",
        json={"customer_id": customer["id"], "items": [{"product_id": product["id"], "quantity": 1}]},
        headers=headers,
    )
    assert order_resp.status_code == 200
    order = order_resp.json()

    pay_resp = client.post(
        f"/api/orders/{order['id']}/pay",
        json={"channel": "wechat_pay"},
        headers=headers,
    )
    assert pay_resp.status_code == 200
    payment = pay_resp.json()

    callback_resp = client.post(
        "/api/payment/callback/wechat_pay",
        json={
            "transaction_id": payment["credential"]["out_trade_no"],
            "out_trade_no": payment["credential"]["out_trade_no"],
            "status": "success",
            "signature": "demo",
            "appid": settings.wechat_pay_app_id,
            "mchid": settings.wechat_pay_mch_id,
            "amount": {"total": 100},
        },
    )
    assert callback_resp.status_code == 400
    assert callback_resp.json()["detail"] == "Callback amount mismatch"

    order_after_resp = client.get(f"/api/orders/{order['id']}", headers=headers)
    assert order_after_resp.status_code == 200
    assert order_after_resp.json()["status"] == "pending"
    assert order_after_resp.json()["payment_status"] == "pending"


def test_order_guards_and_stock_recovery(client: TestClient) -> None:
    headers = auth_headers(client)

    missing_customer_order = client.post(
        "/api/orders",
        json={"customer_id": 9999, "items": [{"product_id": 1, "quantity": 1}]},
        headers=headers,
    )
    assert missing_customer_order.status_code == 404

    customer_resp = client.post(
        "/api/customers",
        json={"name": "库存测试客户", "phone": "13900000002"},
        headers=headers,
    )
    assert customer_resp.status_code == 200
    customer = customer_resp.json()

    category_resp = client.post(
        "/api/product-categories",
        json={"name": "库存分类", "code": "stock-default"},
        headers=headers,
    )
    assert category_resp.status_code == 200
    category = category_resp.json()

    product_resp = client.post(
        "/api/products",
        json={
            "category_id": category["id"],
            "name": "库存商品",
            "slug": "stock-product",
            "price": "50.00",
            "stock": 5,
            "images": [],
            "status": "active",
        },
        headers=headers,
    )
    assert product_resp.status_code == 200
    product = product_resp.json()

    order_resp = client.post(
        "/api/orders",
        json={"customer_id": customer["id"], "items": [{"product_id": product["id"], "quantity": 2}]},
        headers=headers,
    )
    assert order_resp.status_code == 200
    order = order_resp.json()

    product_after_order = client.get(f"/api/products/{product['id']}")
    assert product_after_order.status_code == 200
    assert product_after_order.json()["stock"] == 3

    first_pay_resp = client.post(
        f"/api/orders/{order['id']}/pay",
        json={"channel": "wechat_pay"},
        headers=headers,
    )
    assert first_pay_resp.status_code == 200

    duplicate_pay_resp = client.post(
        f"/api/orders/{order['id']}/pay",
        json={"channel": "wechat_pay"},
        headers=headers,
    )
    assert duplicate_pay_resp.status_code == 409

    unpaid_refund_resp = client.post(
        f"/api/orders/{order['id']}/refund",
        json={},
        headers=headers,
    )
    assert unpaid_refund_resp.status_code == 400

    close_resp = client.post(f"/api/orders/{order['id']}/close", headers=headers)
    assert close_resp.status_code == 200
    assert close_resp.json()["status"] == "closed"

    product_after_close = client.get(f"/api/products/{product['id']}")
    assert product_after_close.status_code == 200
    assert product_after_close.json()["stock"] == 5


def test_logistics_and_shipping_flow(client: TestClient) -> None:
    headers = auth_headers(client)

    company_resp = client.post(
        "/api/logistics/companies",
        json={"name": "顺丰速运", "code": "SF", "phone": "95338", "enabled": True},
        headers=headers,
    )
    assert company_resp.status_code == 200
    company = company_resp.json()

    address_resp = client.post(
        "/api/ship-addresses",
        json={
            "contact": "发货员A",
            "phone": "13888888888",
            "province": "广东",
            "city": "深圳",
            "district": "南山区",
            "detail": "科技园 1 号仓",
            "is_default": True,
        },
        headers=headers,
    )
    assert address_resp.status_code == 200
    address = address_resp.json()
    assert address["is_default"] is True

    template_resp = client.post(
        "/api/freight-templates",
        json={
            "name": "全国默认模板",
            "billing_type": "by_piece",
            "is_default": True,
            "rules": [
                {"regions": ["广东", "北京"], "first_piece": "1", "first_price": "8.00", "extra_piece": "1", "extra_price": "2.00", "free_shipping": False},
                {"regions": ["默认"], "free_shipping": True, "condition": "满99元包邮"},
            ],
        },
        headers=headers,
    )
    assert template_resp.status_code == 200
    template = template_resp.json()

    freight_resp = client.post(
        "/api/freight/calculate",
        json={"template_id": template["id"], "province": "广东", "total_piece": "3"},
        headers=headers,
    )
    assert freight_resp.status_code == 200
    assert freight_resp.json()["amount"] == "12.00"

    public_templates_resp = client.get("/api/freight-templates?page=1&page_size=10")
    assert public_templates_resp.status_code == 200
    assert public_templates_resp.json()["items"][0]["rules"]

    storefront_freight_resp = client.post(
        "/api/freight/calculate",
        json={
            "template_id": template["id"],
            "region": {"province": "广东", "city": "深圳", "district": "南山区"},
            "items": [{"product_id": 1, "quantity": 3, "weight": "0.50"}],
        },
    )
    assert storefront_freight_resp.status_code == 200
    assert storefront_freight_resp.json()["freight"] == "12.00"

    customer_resp = client.post(
        "/api/customers",
        json={"name": "物流测试客户", "phone": "13900000003"},
        headers=headers,
    )
    assert customer_resp.status_code == 200
    customer = customer_resp.json()

    category_resp = client.post(
        "/api/product-categories",
        json={"name": "物流分类", "code": "shipping-default"},
        headers=headers,
    )
    assert category_resp.status_code == 200
    category = category_resp.json()

    product_resp = client.post(
        "/api/products",
        json={
            "category_id": category["id"],
            "name": "物流商品",
            "slug": "shipping-product",
            "price": "88.00",
            "stock": 10,
            "images": [],
            "status": "active",
        },
        headers=headers,
    )
    assert product_resp.status_code == 200
    product = product_resp.json()

    order_resp = client.post(
        "/api/orders",
        json={"customer_id": customer["id"], "items": [{"product_id": product["id"], "quantity": 1}]},
        headers=headers,
    )
    assert order_resp.status_code == 200
    order = order_resp.json()

    pay_resp = client.post(
        f"/api/orders/{order['id']}/pay",
        json={"channel": "wechat_pay"},
        headers=headers,
    )
    assert pay_resp.status_code == 200
    payment = pay_resp.json()

    callback_resp = client.post(
        "/api/payment/callback/wechat_pay",
        json={
            "transaction_id": payment["credential"]["out_trade_no"],
            "status": "success",
            "signature": "demo",
        },
    )
    assert callback_resp.status_code == 200

    ship_resp = client.post(
        f"/api/orders/{order['id']}/ship",
        json={
            "logistics_company_id": company["id"],
            "ship_address_id": address["id"],
            "tracking_number": "SF123456789CN",
        },
        headers=headers,
    )
    assert ship_resp.status_code == 200
    shipped_order = ship_resp.json()
    assert shipped_order["status"] == "shipped"
    assert shipped_order["shipping_status"] == "shipped"
    assert shipped_order["tracking_number"] == "SF123456789CN"
    assert shipped_order["logistics_company"]["code"] == "SF"
    assert shipped_order["ship_address"]["province"] == "广东"

    duplicate_ship_resp = client.post(
        f"/api/orders/{order['id']}/ship",
        json={
            "logistics_company_id": company["id"],
            "ship_address_id": address["id"],
            "tracking_number": "SF123456789CN",
        },
        headers=headers,
    )
    assert duplicate_ship_resp.status_code == 409
