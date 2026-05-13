from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import AuditLog, Customer, Order, OrderStatus, PaymentStatus
from app.services.order_fulfillment import auto_confirm_shipped_orders, update_order_fulfillment_settings


def admin_headers(client: TestClient) -> dict[str, str]:
    register_resp = client.post(
        "/api/auth/register",
        json={
            "username": "fulfillment-admin",
            "email": "fulfillment-admin@example.com",
            "phone": "13800001001",
            "password": "Admin12345",
        },
    )
    assert register_resp.status_code == 200
    login_resp = client.post("/api/auth/login", json={"username": "fulfillment-admin", "password": "Admin12345"})
    assert login_resp.status_code == 200
    return {"Authorization": f"Bearer {login_resp.json()['access_token']}"}


def member_headers(client: TestClient, *, username: str, email: str, phone: str) -> dict[str, str]:
    register_resp = client.post(
        "/api/auth/register",
        json={
            "username": username,
            "email": email,
            "phone": phone,
            "password": "Admin12345",
        },
    )
    assert register_resp.status_code == 200
    login_resp = client.post("/api/auth/login", json={"username": username, "password": "Admin12345"})
    assert login_resp.status_code == 200
    return {"Authorization": f"Bearer {login_resp.json()['access_token']}"}


def create_default_address(client: TestClient, headers: dict[str, str], *, phone: str) -> None:
    resp = client.post(
        "/api/user/address",
        json={
            "contact": "张三",
            "phone": phone,
            "province": "浙江省",
            "city": "杭州市",
            "district": "西湖区",
            "detail": "文三路 100 号",
            "is_default": True,
        },
        headers=headers,
    )
    assert resp.status_code == 200


def create_product(client: TestClient, headers: dict[str, str], *, slug: str) -> dict:
    category_resp = client.post(
        "/api/product-categories",
        json={"name": f"{slug}-分类", "code": f"{slug}-cat"},
        headers=headers,
    )
    assert category_resp.status_code == 200
    category = category_resp.json()
    product_resp = client.post(
        "/api/products",
        json={
            "category_id": category["id"],
            "name": f"{slug}-商品",
            "slug": slug,
            "price": "88.00",
            "stock": 20,
            "images": [],
            "status": "active",
        },
        headers=headers,
    )
    assert product_resp.status_code == 200
    return product_resp.json()


@contextmanager
def get_db(client: TestClient):
    session_factory = client.app.state.testing_session_factory
    db = session_factory()
    try:
        yield db
    finally:
        db.close()


def get_customer_by_email(db: Session, email: str) -> Customer:
    customer = db.scalar(select(Customer).where(Customer.email == email))
    assert customer is not None
    return customer


def create_paid_order(client: TestClient, headers: dict[str, str], customer_id: int, product_id: int) -> dict:
    order_resp = client.post(
        "/api/orders",
        json={"customer_id": customer_id, "items": [{"product_id": product_id, "quantity": 1}]},
        headers=headers,
    )
    assert order_resp.status_code == 200
    order = order_resp.json()
    pay_resp = client.post(f"/api/orders/{order['id']}/pay", json={"channel": "wechat_pay"}, headers=headers)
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
    return client.get(f"/api/orders/{order['id']}", headers=headers).json()


def ship_order(client: TestClient, headers: dict[str, str], order_id: int) -> dict:
    company_code = f"SF{order_id}"
    company_resp = client.post(
        "/api/logistics/companies",
        json={"name": f"顺丰速运-{order_id}", "code": company_code, "phone": "95338", "enabled": True},
        headers=headers,
    )
    assert company_resp.status_code == 200
    company = company_resp.json()
    address_resp = client.post(
        "/api/ship-addresses",
        json={
            "contact": "仓库管理员",
            "phone": "02012345678",
            "province": "广东省",
            "city": "广州市",
            "district": "天河区",
            "detail": "体育西路 8 号",
            "is_default": True,
        },
        headers=headers,
    )
    assert address_resp.status_code == 200
    address = address_resp.json()
    resp = client.post(
        f"/api/orders/{order_id}/ship",
        json={"logistics_company_id": company["id"], "ship_address_id": address["id"], "tracking_number": "SF123456789CN"},
        headers=headers,
    )
    assert resp.status_code == 200
    return resp.json()


def test_storefront_pending_receipt_orders_are_paginated(client: TestClient) -> None:
    admin = admin_headers(client)
    member = member_headers(client, username="receipt-user", email="receipt@example.com", phone="13800001011")
    create_default_address(client, member, phone="13800001011")
    product = create_product(client, admin, slug="receipt-product")

    with get_db(client) as db:
        customer = get_customer_by_email(db, "receipt@example.com")
        customer_id = customer.id

    paid_order = create_paid_order(client, admin, customer_id, product["id"])
    shipped_order = create_paid_order(client, admin, customer_id, product["id"])
    ship_order(client, admin, shipped_order["id"])

    completed_order = create_paid_order(client, admin, customer_id, product["id"])
    ship_order(client, admin, completed_order["id"])
    confirm_resp = client.post(f"/api/store/orders/{completed_order['id']}/confirm-receipt", headers=member)
    assert confirm_resp.status_code == 200

    list_resp = client.get("/api/store/orders?status=pending_receipt&page=1&page_size=20", headers=member)
    assert list_resp.status_code == 200
    body = list_resp.json()
    assert body["page"] == 1
    assert body["page_size"] == 20
    assert body["total"] == 2
    returned_ids = {item["id"] for item in body["items"]}
    assert paid_order["id"] in returned_ids
    assert shipped_order["id"] in returned_ids
    assert completed_order["id"] not in returned_ids


def test_storefront_tracking_and_confirm_receipt_require_owner(client: TestClient) -> None:
    admin = admin_headers(client)
    owner_headers = member_headers(client, username="order-owner", email="owner@example.com", phone="13800001021")
    outsider_headers = member_headers(client, username="order-outsider", email="outsider@example.com", phone="13800001022")
    create_default_address(client, owner_headers, phone="13800001021")
    product = create_product(client, admin, slug="tracking-owner-product")

    with get_db(client) as db:
        owner = get_customer_by_email(db, "owner@example.com")
        owner_id = owner.id

    paid_order = create_paid_order(client, admin, owner_id, product["id"])
    ship_order(client, admin, paid_order["id"])

    tracking_resp = client.get(f"/api/store/orders/{paid_order['id']}/tracking", headers=owner_headers)
    assert tracking_resp.status_code == 200
    tracking = tracking_resp.json()
    assert tracking["tracking_number"] == "SF123456789CN"
    assert tracking["latest_status_text"] in {"运输中", "已签收"}
    assert tracking["tracks"]

    forbidden_tracking = client.get(f"/api/store/orders/{paid_order['id']}/tracking", headers=outsider_headers)
    assert forbidden_tracking.status_code == 404

    forbidden_confirm = client.post(f"/api/store/orders/{paid_order['id']}/confirm-receipt", headers=outsider_headers)
    assert forbidden_confirm.status_code == 404

    confirm_resp = client.post(f"/api/store/orders/{paid_order['id']}/confirm-receipt", headers=owner_headers)
    assert confirm_resp.status_code == 200
    assert confirm_resp.json()["status"] == "completed"

    second_confirm_resp = client.post(f"/api/store/orders/{paid_order['id']}/confirm-receipt", headers=owner_headers)
    assert second_confirm_resp.status_code == 200
    assert second_confirm_resp.json()["status"] == "completed"


def test_auto_confirm_task_uses_admin_setting_and_writes_audit_log(client: TestClient) -> None:
    admin = admin_headers(client)
    member = member_headers(client, username="auto-user", email="auto@example.com", phone="13800001031")
    create_default_address(client, member, phone="13800001031")
    product = create_product(client, admin, slug="auto-confirm-product")

    with get_db(client) as db:
        customer = get_customer_by_email(db, "auto@example.com")
        customer_id = customer.id

    order = create_paid_order(client, admin, customer_id, product["id"])
    ship_order(client, admin, order["id"])

    with get_db(client) as db:
        update_order_fulfillment_settings(db, auto_confirm_days=1)
        db_order = db.get(Order, order["id"])
        assert db_order is not None
        db_order.status = OrderStatus.shipped
        db_order.payment_status = PaymentStatus.success
        db_order.shipped_at = datetime.now(timezone.utc) - timedelta(days=2)
        db.commit()

    with get_db(client) as db:
        confirmed = auto_confirm_shipped_orders(db)
        assert confirmed == 1
        refreshed = db.get(Order, order["id"])
        assert refreshed is not None
        assert refreshed.status == OrderStatus.completed
        audit_log = db.scalar(
            select(AuditLog).where(
                AuditLog.target_type == "order",
                AuditLog.target_id == str(order["id"]),
                AuditLog.action == "order.auto_confirm_receipt",
            )
        )
        assert audit_log is not None
