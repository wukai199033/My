from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from fastapi.testclient import TestClient

from app.core.config import settings
from app.models.entities import AfterSale, AfterSaleStatus, Order, OrderStatus, Payment, PaymentChannel, PaymentStatus, RefundRecordStatus, ShippingStatus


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
            "username": "after-sale-integrations-buyer",
            "email": "after-sale-integrations-buyer@example.com",
            "phone": "13800000888",
            "password": "Admin12345",
        },
    )
    assert register_resp.status_code == 200
    login_resp = client.post("/api/auth/login", json={"username": "after-sale-integrations-buyer", "password": "Admin12345"})
    assert login_resp.status_code == 200
    return {"Authorization": f"Bearer {login_resp.json()['access_token']}"}


def with_idempotency(headers: dict[str, str], seed: str) -> dict[str, str]:
    return {**headers, "X-Idempotency-Key": seed}


def create_product(client: TestClient, headers: dict[str, str]) -> dict:
    category_resp = client.post("/api/product-categories", json={"name": "售后联调分类", "code": "after-sale-integrations-cat"}, headers=headers)
    assert category_resp.status_code == 200
    product_resp = client.post(
        "/api/products",
        json={
            "category_id": category_resp.json()["id"],
            "name": "售后联调商品",
            "slug": "after-sale-integrations-product",
            "price": "129.00",
            "stock": 20,
            "cover_image": "/uploads/products/after-sale-integrations.png",
            "images": ["/uploads/products/after-sale-integrations.png"],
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
            "contact": "联调用户",
            "phone": "13800000888",
            "province_code": "310000",
            "city_code": "310100",
            "district_code": "310115",
            "province": "上海市",
            "city": "市辖区",
            "district": "浦东新区",
            "detail": "张江路 88 号",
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
                transaction_id="WX-TEST-RETRY-0001",
                status=PaymentStatus.success,
                paid_at=datetime.now(timezone.utc),
            )
        )
        db.commit()
    return order


def _create_case(client: TestClient) -> tuple[dict[str, str], dict[str, str], dict]:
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
            "reason": "物流损坏",
            "description": "外包装破损",
            "images": ["/uploads/after-sales/evidence.png"],
        },
        headers=with_idempotency(buyer_auth, "after-sale-integrations-create"),
    )
    assert create_resp.status_code == 200
    return admin_auth, buyer_auth, create_resp.json()


def test_logistics_callback_marks_after_sale_signed(client: TestClient, monkeypatch) -> None:
    _, buyer_auth, after_sale = _create_case(client)
    submit_resp = client.put(
        f"/api/after-sales/{after_sale['id']}/return-ship",
        json={
            "return_logistics_company": "SF",
            "return_tracking_no": "SF-CALLBACK-001",
            "return_address_token": after_sale["return_address_token"],
        },
        headers=with_idempotency(buyer_auth, "after-sale-integrations-return-ship"),
    )
    assert submit_resp.status_code == 200

    monkeypatch.setattr("app.services.logistics_tracking.remember_once", lambda *args, **kwargs: True)
    callback_resp = client.post(
        "/api/logistics/callbacks/tracking",
        json={
            "company_code": "SF",
            "tracking_no": "SF-CALLBACK-001",
            "traces": [
                {"time": "2026-05-11T10:00:00+00:00", "status": "in_transit", "content": "运输中"},
                {"time": "2026-05-11T11:00:00+00:00", "status": "signed", "content": "仓库已签收"},
            ],
            "event_id": "evt-001",
        },
        headers={"X-Logistics-Signature": settings.logistics_tracking_callback_secret or ""},
    )
    assert callback_resp.status_code == 200

    detail_resp = client.get(f"/api/after-sales/{after_sale['id']}", headers=buyer_auth)
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["return_status"] == "signed"
    assert detail["status"] in {"checking", "finished"}


def test_admin_can_query_transaction_traces(client: TestClient) -> None:
    admin_auth, _, after_sale = _create_case(client)

    list_resp = client.get(
        "/api/admin/after-sales/transaction-traces",
        params={"after_sale_id": after_sale["id"], "page": 1, "page_size": 20},
        headers=admin_auth,
    )
    assert list_resp.status_code == 200
    payload = list_resp.json()
    assert payload["total"] >= 1
    assert any(item["after_sale_id"] == after_sale["id"] for item in payload["items"])

    detail_resp = client.get(f"/api/admin/after-sales/{after_sale['id']}/transaction-traces", headers=admin_auth)
    assert detail_resp.status_code == 200
    detail_items = detail_resp.json()
    assert len(detail_items) >= 1
    assert all(item["trace_id"] for item in detail_items)


def test_refund_failure_can_be_retried(client: TestClient, monkeypatch) -> None:
    admin_auth, _, _ = _create_case(client)
    session_factory = client.app.state.testing_session_factory
    after_sale_id: int
    with session_factory() as db:
        after_sale = db.query(AfterSale).order_by(AfterSale.id.desc()).first()
        assert after_sale is not None
        after_sale_id = after_sale.id
        after_sale.status = AfterSaleStatus.approved
        order = db.get(Order, after_sale.order_id)
        assert order is not None
        order.payment_status = PaymentStatus.success
        order.status = OrderStatus.shipped
        payment = db.query(Payment).filter(Payment.order_id == order.id).order_by(Payment.id.desc()).first()
        assert payment is not None
        payment.status = PaymentStatus.success
        payment.transaction_id = "WX-RETRY-001"
        db.commit()

    def fail_refund(*args, **kwargs):
        raise RuntimeError("temporary refund failure")

    monkeypatch.setattr("app.services.after_sales.get_payment_gateway", lambda *args, **kwargs: type("Gateway", (), {"refund": fail_refund})())
    refund_resp = client.post(
        f"/api/admin/after-sales/{after_sale_id}/refund",
        json={"amount": 10},
        headers=with_idempotency(admin_auth, "after-sale-integrations-refund"),
    )
    assert refund_resp.status_code == 502

    with session_factory() as db:
        refreshed = db.get(AfterSale, after_sale_id)
        assert refreshed is not None
        record = refreshed.refund_records[0]
        assert record.status == RefundRecordStatus.failed
        assert record.retry_count == 1
        assert record.next_retry_at is not None

    with session_factory() as db:
        monkeypatch.setattr(
            "app.services.after_sales.get_payment_gateway",
            lambda *args, **kwargs: type("Gateway", (), {"refund": lambda self, payment, amount=None: {"status": "refund", "refund_id": "retry-ok", "amount": str(amount or payment.amount)}})(),
        )
        from app.services.after_sales import retry_failed_refund

        refreshed = db.get(AfterSale, after_sale_id)
        assert refreshed is not None
        retry_failed_refund(db, refreshed.refund_records[0])
        db.commit()

    with session_factory() as db:
        refreshed = db.get(AfterSale, after_sale_id)
        assert refreshed is not None
        record = refreshed.refund_records[0]
        assert record.status == RefundRecordStatus.success
        assert record.last_error is None
