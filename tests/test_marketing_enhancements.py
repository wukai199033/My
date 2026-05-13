from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient


def auth_headers(client: TestClient) -> dict[str, str]:
    register_resp = client.post(
        "/api/auth/register",
        json={
            "username": "marketing-admin",
            "email": "marketing-admin@example.com",
            "phone": "13800000111",
            "password": "Admin12345",
        },
    )
    assert register_resp.status_code == 200

    login_resp = client.post(
        "/api/auth/login",
        json={"username": "marketing-admin", "password": "Admin12345"},
    )
    assert login_resp.status_code == 200
    return {"Authorization": f"Bearer {login_resp.json()['access_token']}"}


def create_customer(client: TestClient, headers: dict[str, str], *, name: str = "秒杀客户", phone: str = "13900000111") -> dict:
    resp = client.post(
        "/api/customers",
        json={"name": name, "phone": phone, "tags": ["seckill"]},
        headers=headers,
    )
    assert resp.status_code == 200
    return resp.json()


def create_product_category(client: TestClient, headers: dict[str, str]) -> dict:
    resp = client.post(
        "/api/product-categories",
        json={"name": "营销分类", "code": "marketing-cat"},
        headers=headers,
    )
    assert resp.status_code == 200
    return resp.json()


def create_product(client: TestClient, headers: dict[str, str], category_id: int) -> dict:
    resp = client.post(
        "/api/products",
        json={
            "category_id": category_id,
            "name": "秒杀测试商品",
            "slug": "seckill-product",
            "price": "99.00",
            "stock": 10,
            "images": [],
            "status": "active",
        },
        headers=headers,
    )
    assert resp.status_code == 200
    return resp.json()


def test_coupon_template_crud_and_issue(client: TestClient) -> None:
    headers = auth_headers(client)
    category = create_product_category(client, headers)
    customer1 = create_customer(client, headers, name="领券客户1", phone="13900000121")
    customer2 = create_customer(client, headers, name="领券客户2", phone="13900000122")

    create_resp = client.post(
        "/api/marketing/coupon-templates",
        json={
            "name": "分类满减券",
            "type": "discount",
            "value": "10.00",
            "min_order_amount": "100.00",
            "valid_days": 7,
            "total_quantity": 100,
            "per_user_limit": 2,
            "goods_scope": "category",
            "scope_detail": {"ids": [category["id"]]},
            "description": "满100减10",
            "enabled": True,
        },
        headers=headers,
    )
    assert create_resp.status_code == 201
    template = create_resp.json()
    assert template["goods_scope"] == "category"

    list_resp = client.get("/api/marketing/coupon-templates?page=1&page_size=10&keyword=分类", headers=headers)
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 1

    update_resp = client.put(
        f"/api/marketing/coupon-templates/{template['id']}",
        json={"value": "15.00", "goods_scope": "all", "scope_detail": None},
        headers=headers,
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["value"] == "15.00"
    assert update_resp.json()["goods_scope"] == "all"

    issue_resp = client.post(
        f"/api/marketing/coupon-templates/{template['id']}/issue",
        json={"customer_ids": [customer1["id"], customer2["id"]], "quantity_per_user": 2},
        headers=headers,
    )
    assert issue_resp.status_code == 200
    assert issue_resp.json()["issued_increment"] == 4

    customer_coupons_resp = client.get(f"/api/marketing/customers/{customer1['id']}/coupons", headers=headers)
    assert customer_coupons_resp.status_code == 200
    assert len(customer_coupons_resp.json()) == 2

    delete_resp = client.delete(f"/api/marketing/coupon-templates/{template['id']}", headers=headers)
    assert delete_resp.status_code == 409


def test_seckill_order_limit_and_listing(client: TestClient) -> None:
    headers = auth_headers(client)
    customer = create_customer(client, headers)
    category = create_product_category(client, headers)
    product = create_product(client, headers, category["id"])

    now = datetime.now(timezone.utc)
    create_resp = client.post(
        "/api/marketing/seckill",
        json={
            "product_id": product["id"],
            "sku_id": product["skus"][0]["id"],
            "seckill_price": "59.90",
            "stock": 3,
            "limit_per_user": 2,
            "start_time": (now - timedelta(minutes=5)).isoformat(),
            "end_time": (now + timedelta(minutes=30)).isoformat(),
            "enabled": True,
        },
        headers=headers,
    )
    assert create_resp.status_code == 201
    seckill = create_resp.json()
    assert seckill["status"] == "ongoing"

    list_resp = client.get("/api/marketing/seckill?page=1&page_size=10", headers=headers)
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 1

    public_list_resp = client.get("/api/seckill/list")
    assert public_list_resp.status_code == 200
    assert len(public_list_resp.json()) == 1

    order_resp = client.post(
        f"/api/seckill/{seckill['id']}/order",
        json={"customer_id": customer["id"], "quantity": 1},
        headers=headers,
    )
    assert order_resp.status_code == 201

    second_order_resp = client.post(
        f"/api/seckill/{seckill['id']}/order",
        json={"customer_id": customer["id"], "quantity": 2},
        headers=headers,
    )
    assert second_order_resp.status_code == 400
    assert second_order_resp.json()["detail"] == "Purchase quantity exceeds per-user limit"

    finish_resp = client.post(f"/api/marketing/seckill/{seckill['id']}/finish", headers=headers)
    assert finish_resp.status_code == 200
    assert finish_resp.json()["status"] == "ended"

    detail_resp = client.get(f"/api/marketing/seckill/{seckill['id']}", headers=headers)
    assert detail_resp.status_code == 200
    assert detail_resp.json()["sold"] == 1


def test_coupon_issue_and_order_redemption(client: TestClient) -> None:
    headers = auth_headers(client)
    customer = create_customer(client, headers, name="用券客户", phone="13900000131")
    category = create_product_category(client, headers)
    product = create_product(client, headers, category["id"])

    template_resp = client.post(
        "/api/marketing/coupon-templates",
        json={
            "name": "分类满减券",
            "type": "discount",
            "value": "20.00",
            "min_order_amount": "100.00",
            "valid_days": 7,
            "total_quantity": 10,
            "per_user_limit": 1,
            "goods_scope": "category",
            "scope_detail": {"ids": [category["id"]]},
            "description": "分类满100减20",
            "enabled": True,
        },
        headers=headers,
    )
    assert template_resp.status_code == 201
    template = template_resp.json()

    issue_resp = client.post(
        f"/api/marketing/coupon-templates/{template['id']}/issue",
        json={"customer_ids": [customer["id"]], "quantity_per_user": 1},
        headers=headers,
    )
    assert issue_resp.status_code == 200
    assert issue_resp.json()["issued_increment"] == 1

    customer_coupons_resp = client.get(f"/api/marketing/customers/{customer['id']}/coupons", headers=headers)
    assert customer_coupons_resp.status_code == 200
    user_coupon = customer_coupons_resp.json()[0]
    assert user_coupon["status"] == "available"

    order_resp = client.post(
        "/api/orders",
        json={
            "customer_id": customer["id"],
            "user_coupon_id": user_coupon["id"],
            "items": [{"product_id": product["id"], "sku_id": product["skus"][0]["id"], "quantity": 2}],
        },
        headers=headers,
    )
    assert order_resp.status_code == 200
    order = order_resp.json()
    assert order["user_coupon_id"] == user_coupon["id"]
    assert order["total_amount"] == "198.00"
    assert order["discount_amount"] == "20.00"
    assert order["payable_amount"] == "178.00"

    customer_coupons_after_order = client.get(f"/api/marketing/customers/{customer['id']}/coupons", headers=headers)
    assert customer_coupons_after_order.status_code == 200
    assert customer_coupons_after_order.json()[0]["status"] == "used"

    close_resp = client.post(f"/api/orders/{order['id']}/close", headers=headers)
    assert close_resp.status_code == 200

    customer_coupons_after_close = client.get(f"/api/marketing/customers/{customer['id']}/coupons", headers=headers)
    assert customer_coupons_after_close.status_code == 200
    assert customer_coupons_after_close.json()[0]["status"] == "available"

    template_detail_resp = client.get(f"/api/marketing/coupon-templates/{template['id']}", headers=headers)
    assert template_detail_resp.status_code == 200
    assert template_detail_resp.json()["issued_quantity"] == 1
    assert template_detail_resp.json()["used_quantity"] == 0
