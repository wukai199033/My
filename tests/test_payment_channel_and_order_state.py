from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import Customer, Order, OrderItem, OrderStatus, PaymentStatus, Product, ShippingStatus


def admin_headers(client: TestClient, *, username: str = "admin-state") -> dict[str, str]:
    phone = f"138{abs(hash(username)) % 100000000:08d}"
    register_resp = client.post(
        "/api/auth/register",
        json={
            "username": username,
            "email": f"{username}@example.com",
            "phone": phone,
            "password": "Admin12345",
        },
    )
    assert register_resp.status_code == 200
    login_resp = client.post("/api/auth/login", json={"username": username, "password": "Admin12345"})
    assert login_resp.status_code == 200
    return {"Authorization": f"Bearer {login_resp.json()['access_token']}"}


def member_headers(client: TestClient, *, username: str, email: str, phone: str) -> dict[str, str]:
    register_resp = client.post(
        "/api/auth/register",
        json={"username": username, "email": email, "phone": phone, "password": "Admin12345"},
    )
    assert register_resp.status_code == 200
    login_resp = client.post("/api/auth/login", json={"username": username, "password": "Admin12345"})
    assert login_resp.status_code == 200
    return {"Authorization": f"Bearer {login_resp.json()['access_token']}"}


def ensure_storefront_customer(client: TestClient, headers: dict[str, str]) -> dict:
    response = client.get("/api/store/me", headers=headers)
    assert response.status_code == 200
    return response.json()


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


def create_product(client: TestClient, headers: dict[str, str], *, slug: str, stock: int = 80) -> dict:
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
            "stock": stock,
            "images": [],
            "status": "active",
        },
        headers=headers,
    )
    assert product_resp.status_code == 200
    return product_resp.json()


def create_pending_order(client: TestClient, headers: dict[str, str], customer_id: int, product_id: int, *, quantity: int = 2) -> dict:
    response = client.post(
        "/api/orders",
        json={"customer_id": customer_id, "items": [{"product_id": product_id, "quantity": quantity}]},
        headers=headers,
    )
    assert response.status_code == 200
    return response.json()


def create_payment_config(client: TestClient, headers: dict[str, str], *, channel: str, merchant_id: str, merchant_name: str) -> dict:
    response = client.post(
        "/api/payment-configs",
        json={
            "channel": channel,
            "merchant_name": merchant_name,
            "merchant_id": merchant_id,
            "callback_url": f"https://api.example.com/api/payment/callback/{channel}",
            "is_sandbox": True,
            "is_active": False,
        },
        headers=headers,
    )
    assert response.status_code == 200
    return response.json()


def set_payment_config_active(client: TestClient, headers: dict[str, str], config_id: int, *, is_active: bool) -> dict:
    response = client.post(f"/api/payment-configs/{config_id}/activate", json={"is_active": is_active}, headers=headers)
    assert response.status_code == 200
    return response.json()


def create_order_row(
    db: Session,
    *,
    customer_id: int,
    user_id: int | None,
    product: Product,
    order_no: str,
    status: OrderStatus,
    payment_status: PaymentStatus,
    shipping_status: ShippingStatus,
    created_at: datetime,
) -> Order:
    order = Order(
        order_no=order_no,
        customer_id=customer_id,
        user_id=user_id,
        status=status,
        payment_status=payment_status,
        shipping_status=shipping_status,
        total_amount=Decimal("88.00"),
        freight_amount=Decimal("0"),
        discount_amount=Decimal("0"),
        payable_amount=Decimal("88.00"),
        created_at=created_at,
        updated_at=created_at,
        items=[
            OrderItem(
                product_id=product.id,
                product_name=product.name,
                sku_code=f"SKU-{order_no}",
                quantity=1,
                subtotal=Decimal("88.00"),
                unit_price=Decimal("88.00"),
            )
        ],
    )
    db.add(order)
    db.flush()
    return order


def test_payment_channel_activation_switching_and_storefront_pay_channel_guard(client: TestClient) -> None:
    admin = admin_headers(client, username="admin-payment-switch")
    member = member_headers(client, username="buyer-pay", email="buyer-pay@example.com", phone="13800002001")
    product = create_product(client, admin, slug="payment-switch-product")
    profile = ensure_storefront_customer(client, member)

    with get_db(client) as db:
        customer = get_customer_by_email(db, "buyer-pay@example.com")
        customer_id = customer.id

    assert customer_id == profile["customer_id"]
    first_order = create_pending_order(client, admin, customer_id, product["id"])
    second_order = create_pending_order(client, admin, customer_id, product["id"])

    wechat_config = create_payment_config(client, admin, channel="wechat_pay", merchant_id="wx-switch-001", merchant_name="微信测试商户")
    alipay_config = create_payment_config(client, admin, channel="alipay", merchant_id="ali-switch-001", merchant_name="支付宝测试商户")

    set_payment_config_active(client, admin, wechat_config["id"], is_active=True)
    active_first = client.get("/api/payment-configs/binding/active", headers=member)
    assert active_first.status_code == 200
    assert [item["channel"] for item in active_first.json()] == ["wechat_pay"]

    pay_first = client.post(f"/api/store/orders/{first_order['id']}/pay", json={"channel": "wechat_pay"}, headers=member)
    assert pay_first.status_code == 200
    assert pay_first.json()["channel"] == "wechat_pay"

    set_payment_config_active(client, admin, wechat_config["id"], is_active=False)
    set_payment_config_active(client, admin, alipay_config["id"], is_active=True)
    active_second = client.get("/api/payment-configs/binding/active", headers=member)
    assert active_second.status_code == 200
    assert [item["channel"] for item in active_second.json()] == ["alipay"]

    pay_old_channel = client.post(f"/api/store/orders/{second_order['id']}/pay", json={"channel": "wechat_pay"}, headers=member)
    assert pay_old_channel.status_code == 409

    pay_second = client.post(f"/api/store/orders/{second_order['id']}/pay", json={"channel": "alipay"}, headers=member)
    assert pay_second.status_code == 200
    assert pay_second.json()["channel"] == "alipay"


def test_storefront_order_status_filters_search_and_sort_are_isolated(client: TestClient) -> None:
    admin = admin_headers(client, username="admin-order-state")
    member = member_headers(client, username="buyer-state", email="buyer-state@example.com", phone="13800002002")
    create_product_resp = create_product(client, admin, slug="order-state-product")
    profile = ensure_storefront_customer(client, member)

    with get_db(client) as db:
        customer = get_customer_by_email(db, "buyer-state@example.com")
        product = db.get(Product, create_product_resp["id"])
        assert product is not None
        now = datetime.now(timezone.utc)
        for index in range(10):
            create_order_row(
                db,
                customer_id=customer.id,
                user_id=profile["user_id"],
                product=product,
                order_no=f"COMPLETED-{index:02d}",
                status=OrderStatus.completed,
                payment_status=PaymentStatus.success,
                shipping_status=ShippingStatus.received,
                created_at=now - timedelta(minutes=index),
            )
            create_order_row(
                db,
                customer_id=customer.id,
                user_id=profile["user_id"],
                product=product,
                order_no=f"CANCELLED-{index:02d}",
                status=OrderStatus.closed,
                payment_status=PaymentStatus.pending,
                shipping_status=ShippingStatus.unshipped,
                created_at=now - timedelta(hours=1, minutes=index),
            )
            create_order_row(
                db,
                customer_id=customer.id,
                user_id=profile["user_id"],
                product=product,
                order_no=f"SHIPPED-{index:02d}",
                status=OrderStatus.shipped,
                payment_status=PaymentStatus.success,
                shipping_status=ShippingStatus.shipped,
                created_at=now - timedelta(hours=2, minutes=index),
            )
        db.commit()

    completed_resp = client.get(
        "/api/store/orders?status=pending_review&keyword=COMPLETED&page=1&page_size=20&sort_by=order_no&sort_order=asc",
        headers=member,
    )
    assert completed_resp.status_code == 200
    completed_body = completed_resp.json()
    assert completed_body["total"] == 10
    assert completed_body["items"][0]["order_no"] == "COMPLETED-00"
    assert all(item["status"] == "completed" for item in completed_body["items"])

    cancelled_resp = client.get(
        "/api/store/orders?status=cancelled&keyword=CANCELLED&page=1&page_size=20&sort_by=order_no&sort_order=desc",
        headers=member,
    )
    assert cancelled_resp.status_code == 200
    cancelled_body = cancelled_resp.json()
    assert cancelled_body["total"] == 10
    assert cancelled_body["items"][0]["order_no"] == "CANCELLED-09"
    assert all(item["status"] == "closed" for item in cancelled_body["items"])

    shipped_resp = client.get(
        "/api/store/orders?status=pending_receipt&keyword=SHIPPED&page=1&page_size=10&sort_by=created_at&sort_order=desc",
        headers=member,
    )
    assert shipped_resp.status_code == 200
    shipped_body = shipped_resp.json()
    assert shipped_body["total"] == 10
    assert shipped_body["page_size"] == 10
    assert all(item["status"] == "shipped" and item["payment_status"] == "success" for item in shipped_body["items"])


def test_storefront_cancel_order_is_idempotent_and_visible_to_admin_listing(client: TestClient) -> None:
    admin = admin_headers(client, username="admin-order-cancel")
    member = member_headers(client, username="buyer-cancel", email="buyer-cancel@example.com", phone="13800002003")
    product = create_product(client, admin, slug="cancel-product", stock=5)
    profile = ensure_storefront_customer(client, member)

    with get_db(client) as db:
        customer = get_customer_by_email(db, "buyer-cancel@example.com")
        customer_id = customer.id

    assert customer_id == profile["customer_id"]
    pending_order = create_pending_order(client, admin, customer_id, product["id"], quantity=2)

    first_cancel = client.post(f"/api/store/orders/{pending_order['id']}/cancel", headers=member)
    assert first_cancel.status_code == 200
    assert first_cancel.json()["status"] == "closed"

    second_cancel = client.post(f"/api/store/orders/{pending_order['id']}/cancel", headers=member)
    assert second_cancel.status_code == 200
    assert second_cancel.json()["status"] == "closed"

    pending_list = client.get("/api/store/orders?status=pending_payment&page=1&page_size=20", headers=member)
    assert pending_list.status_code == 200
    assert all(item["id"] != pending_order["id"] for item in pending_list.json()["items"])

    cancelled_list = client.get(
        f"/api/store/orders?status=cancelled&keyword={pending_order['order_no']}&page=1&page_size=20&sort_by=created_at&sort_order=desc",
        headers=member,
    )
    assert cancelled_list.status_code == 200
    assert cancelled_list.json()["items"][0]["id"] == pending_order["id"]

    admin_closed_list = client.get(
        f"/api/orders?status=closed&keyword={pending_order['order_no']}&page=1&page_size=20&sort_by=created_at&sort_order=desc",
        headers=admin,
    )
    assert admin_closed_list.status_code == 200
    assert admin_closed_list.json()["items"][0]["id"] == pending_order["id"]

    product_after_cancel = client.get(f"/api/products/{product['id']}")
    assert product_after_cancel.status_code == 200
    assert product_after_cancel.json()["stock"] == 5
