from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from fastapi.testclient import TestClient

from app.core.config import settings
from app.models.entities import Order, OrderStatus, Payment, PaymentChannel, PaymentStatus, ShippingStatus


def admin_headers(client: TestClient) -> dict[str, str]:
    login_resp = client.post(
        "/api/auth/login",
        json={"username": settings.default_admin_email, "password": settings.default_admin_password},
    )
    assert login_resp.status_code == 200
    return {"Authorization": f"Bearer {login_resp.json()['access_token']}"}


def buyer_headers(client: TestClient) -> dict[str, str]:
    register_resp = client.post(
        "/api/auth/register",
        json={
            "username": "after-sale-buyer",
            "email": "after-sale-buyer@example.com",
            "phone": "13800000999",
            "password": "Admin12345",
        },
    )
    assert register_resp.status_code == 200
    login_resp = client.post("/api/auth/login", json={"username": "after-sale-buyer", "password": "Admin12345"})
    assert login_resp.status_code == 200
    return {"Authorization": f"Bearer {login_resp.json()['access_token']}"}


def with_idempotency(headers: dict[str, str], seed: str) -> dict[str, str]:
    return {**headers, "X-Idempotency-Key": seed}


def create_product(client: TestClient, headers: dict[str, str]) -> dict:
    category_resp = client.post("/api/product-categories", json={"name": "售后测试分类", "code": "after-sale-cat"}, headers=headers)
    assert category_resp.status_code == 200
    product_resp = client.post(
        "/api/products",
        json={
            "category_id": category_resp.json()["id"],
            "name": "售后测试商品",
            "slug": "after-sale-product",
            "price": "129.00",
            "stock": 20,
            "cover_image": "/uploads/products/after-sale.png",
            "images": ["/uploads/products/after-sale.png"],
            "status": "active",
        },
        headers=headers,
    )
    assert product_resp.status_code == 200
    return product_resp.json()


def create_paid_and_shipped_order(client: TestClient, buyer_auth: dict[str, str], product: dict) -> dict:
    address_resp = client.post(
        "/api/user/address",
        json={
            "contact": "测试用户",
            "phone": "13800000999",
            "province_code": "310000",
            "city_code": "310100",
            "district_code": "310112",
            "province": "上海市",
            "city": "市辖区",
            "district": "闵行区",
            "detail": "申虹路 99 号",
            "is_default": True,
        },
        headers=buyer_auth,
    )
    assert address_resp.status_code == 200
    order_resp = client.post(
        "/api/store/orders",
        json={"address_id": address_resp.json()["data"]["id"], "items": [{"product_id": product["id"], "sku_id": product["skus"][0]["id"], "quantity": 1}]},
        headers=buyer_auth,
    )
    assert order_resp.status_code == 200
    order = order_resp.json()
    session_factory = client.app.state.testing_session_factory
    with session_factory() as db:
        db_order = db.get(Order, order["id"])
        assert db_order is not None
        db_order.payment_status = PaymentStatus.success
        db_order.status = OrderStatus.shipped
        db_order.shipping_status = ShippingStatus.shipped
        db_order.paid_at = datetime.now(timezone.utc)
        db_order.shipped_at = datetime.now(timezone.utc)
        db.add(
            Payment(
                order_id=db_order.id,
                channel=PaymentChannel.wechat_pay,
                amount=Decimal(str(db_order.payable_amount)),
                transaction_id="WX-TEST-0001",
                status=PaymentStatus.success,
                paid_at=datetime.now(timezone.utc),
            )
        )
        db.commit()
    return order


def test_after_sale_return_refund_full_flow(client: TestClient) -> None:
    admin_auth = admin_headers(client)
    buyer_auth = buyer_headers(client)
    product = create_product(client, admin_auth)
    order = create_paid_and_shipped_order(client, buyer_auth, product)
    order_item_id = order["items"][0]["id"]

    create_resp = client.post(
        "/api/after-sales",
        json={
            "order_id": order["id"],
            "order_item_id": order_item_id,
            "type": "return_refund",
            "reason": "商品质量问题",
            "description": "屏幕有明显划痕",
            "images": ["/uploads/feedback/evidence.png"],
        },
        headers=with_idempotency(buyer_auth, "after-sale-create"),
    )
    assert create_resp.status_code == 200
    created_case = create_resp.json()
    assert created_case["status"] == "wait_return"
    assert created_case["return_warehouse"]["name"]

    submit_ship_resp = client.put(
        f"/api/after-sales/{created_case['id']}/return-ship",
        json={
            "return_logistics_company": "顺丰速运",
            "return_tracking_no": "SF123456OK",
            "return_address_token": created_case["return_address_token"],
        },
        headers=with_idempotency(buyer_auth, "after-sale-return-ship"),
    )
    assert submit_ship_resp.status_code == 200
    after_sale = submit_ship_resp.json()
    assert after_sale["status"] == "finished"
    assert after_sale["return_status"] == "signed"
    assert after_sale["return_tracking_no"] == "SF123456OK"

    admin_detail_resp = client.get(f"/api/admin/after-sales/{created_case['id']}", headers=admin_auth)
    assert admin_detail_resp.status_code == 200
    admin_detail = admin_detail_resp.json()
    assert admin_detail["status"] == "finished"
    assert len(admin_detail["refund_records"]) == 1
    assert admin_detail["refund_records"][0]["status"] == "success"
    assert any("自动分配退货仓" in item["content"] or "系统自动分配退货仓" in item["content"] for item in admin_detail["logs"])
