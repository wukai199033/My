from __future__ import annotations

from datetime import datetime, timedelta, timezone
from io import BytesIO

from fastapi.testclient import TestClient

from app.api.v1 import payment_configs
from app.models.entities import Order, OrderStatus, Payment, PaymentProviderConfig, PaymentStatus, Product
from app.services.payment_crypto import ENCRYPTED_PREFIX, OBJECT_URI_PREFIX, resolve_object_asset_path
from app.tasks import payment_tasks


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


def test_payment_config_encrypts_sensitive_fields_and_uploads_credentials(client: TestClient) -> None:
    headers = auth_headers(client)
    create_resp = client.post(
        "/api/payment-configs",
        json={
            "channel": "wechat_pay",
            "merchant_name": "加密商户",
            "merchant_id": "wx-encrypted-001",
            "api_key": "plain-api-key",
            "private_key": "plain-private-key",
            "callback_url": "https://api.example.com/api/payment/callback/wechat_pay",
            "is_sandbox": True,
            "extra_config": {"api_v3_key": "plain-v3-key", "gateway_base_url": "https://sandbox.example.com"},
        },
        headers=headers,
    )
    assert create_resp.status_code == 200
    config_id = create_resp.json()["id"]
    assert create_resp.json()["extra_config"]["api_v3_key"] == "***masked***"

    session = client.app.state.testing_session_factory()
    try:
        stored = session.get(PaymentProviderConfig, config_id)
        assert stored is not None
        assert stored.api_key.startswith(ENCRYPTED_PREFIX)
        assert stored.private_key.startswith(ENCRYPTED_PREFIX)
        assert stored.extra_config["api_v3_key"].startswith(ENCRYPTED_PREFIX)
    finally:
        session.close()

    upload_resp = client.post(
        f"/api/payment-configs/{config_id}/credentials",
        data={"field_name": "public_key"},
        files={"secret_file": ("wechat_public.pem", BytesIO(b"public-pem-content"), "application/x-pem-file")},
        headers=headers,
    )
    assert upload_resp.status_code == 200
    assert upload_resp.json()["updated_field"] == "public_key"

    session = client.app.state.testing_session_factory()
    try:
        stored = session.get(PaymentProviderConfig, config_id)
        assert stored.public_key.startswith(ENCRYPTED_PREFIX)
    finally:
        session.close()

    object_upload_resp = client.post(
        f"/api/payment-configs/{config_id}/credentials",
        data={"field_name": "private_key", "storage_mode": "object"},
        files={"secret_file": ("wechat_private.pem", BytesIO(b"private-pem-content"), "application/x-pem-file")},
        headers=headers,
    )
    assert object_upload_resp.status_code == 200
    body = object_upload_resp.json()
    assert body["storage_mode"] == "object"
    assert body["object_uri"].startswith(OBJECT_URI_PREFIX)

    session = client.app.state.testing_session_factory()
    try:
        stored = session.get(PaymentProviderConfig, config_id)
        assert stored.private_key is None
        assert stored.extra_config["private_key_path"].startswith(OBJECT_URI_PREFIX)
        asset_path = resolve_object_asset_path(stored.extra_config["private_key_path"])
        assert asset_path.exists()
        assert asset_path.read_text(encoding="utf-8").startswith(ENCRYPTED_PREFIX)
    finally:
        session.close()


def test_payment_config_reserve_upload_and_bind_object_asset(client: TestClient) -> None:
    headers = auth_headers(client)
    create_resp = client.post(
        "/api/payment-configs",
        json={
            "channel": "wechat_pay",
            "merchant_name": "预签名商户",
            "merchant_id": "wx-presign-001",
            "callback_url": "https://api.example.com/api/payment/callback/wechat_pay",
            "is_sandbox": True,
        },
        headers=headers,
    )
    assert create_resp.status_code == 200
    config_id = create_resp.json()["id"]

    reserve_resp = client.post(
        f"/api/payment-configs/{config_id}/credentials/reserve-upload",
        json={"field_name": "wechat_private_key_path", "file_name": "merchant_private.pem"},
        headers=headers,
    )
    assert reserve_resp.status_code == 200
    reserve_body = reserve_resp.json()
    assert reserve_body["upload_method"] == "PUT"
    assert reserve_body["object_uri"].startswith(OBJECT_URI_PREFIX)

    upload_resp = client.put(
        reserve_body["upload_url"].replace("?presigned=true", ""),
        content=b"merchant-private-key-content",
        headers={"Content-Type": "application/x-pem-file"},
    )
    assert upload_resp.status_code == 200

    bind_resp = client.post(
        f"/api/payment-configs/{config_id}/credentials/bind-upload",
        json={"field_name": "wechat_private_key_path", "upload_token": reserve_body["upload_token"]},
        headers=headers,
    )
    assert bind_resp.status_code == 200
    bind_body = bind_resp.json()
    assert bind_body["storage_mode"] == "object"
    assert bind_body["object_uri"] == reserve_body["object_uri"]

    session = client.app.state.testing_session_factory()
    try:
        stored = session.get(PaymentProviderConfig, config_id)
        assert stored is not None
        assert stored.extra_config["private_key_path"] == reserve_body["object_uri"]
        asset_path = resolve_object_asset_path(stored.extra_config["private_key_path"])
        assert asset_path.exists()
        assert asset_path.read_text(encoding="utf-8").startswith(ENCRYPTED_PREFIX)
    finally:
        session.close()


def test_payment_config_rotate_and_delete_object_asset(client: TestClient) -> None:
    headers = auth_headers(client)
    create_resp = client.post(
        "/api/payment-configs",
        json={
            "channel": "wechat_pay",
            "merchant_name": "轮换商户",
            "merchant_id": "wx-rotate-001",
            "callback_url": "https://api.example.com/api/payment/callback/wechat_pay",
            "is_sandbox": True,
        },
        headers=headers,
    )
    assert create_resp.status_code == 200
    config_id = create_resp.json()["id"]

    first_upload = client.post(
        f"/api/payment-configs/{config_id}/credentials",
        data={"field_name": "private_key", "storage_mode": "object"},
        files={"secret_file": ("merchant_v1.pem", BytesIO(b"private-v1"), "application/x-pem-file")},
        headers=headers,
    )
    assert first_upload.status_code == 200
    first_uri = first_upload.json()["object_uri"]
    first_path = resolve_object_asset_path(first_uri)
    assert first_path.exists()

    second_upload = client.post(
        f"/api/payment-configs/{config_id}/credentials",
        data={"field_name": "private_key", "storage_mode": "object"},
        files={"secret_file": ("merchant_v2.pem", BytesIO(b"private-v2"), "application/x-pem-file")},
        headers=headers,
    )
    assert second_upload.status_code == 200
    second_uri = second_upload.json()["object_uri"]
    second_path = resolve_object_asset_path(second_uri)
    assert second_path.exists()
    assert second_uri != first_uri

    list_resp = client.get(f"/api/payment-configs/{config_id}/credentials/assets", headers=headers)
    assert list_resp.status_code == 200
    assets = list_resp.json()["assets"]
    private_key_asset = next(item for item in assets if item["field_name"] == "private_key")
    assert private_key_asset["current_object_uri"] == second_uri
    assert len(private_key_asset["versions"]) == 2
    assert private_key_asset["versions"][0]["is_active"] is False
    assert private_key_asset["versions"][1]["is_active"] is True

    delete_resp = client.delete(
        f"/api/payment-configs/{config_id}/credentials/assets/private_key?delete_file=true",
        headers=headers,
    )
    assert delete_resp.status_code == 200
    assert delete_resp.json()["deleted_object_uri"] == second_uri
    assert delete_resp.json()["deleted_file"] is True
    assert not second_path.exists()
    assert first_path.exists()

    session = client.app.state.testing_session_factory()
    try:
        stored = session.get(PaymentProviderConfig, config_id)
        assert stored is not None
        assert stored.private_key is None
        assert "private_key_path" not in (stored.extra_config or {})
    finally:
        session.close()

    list_after_delete = client.get(f"/api/payment-configs/{config_id}/credentials/assets", headers=headers)
    assert list_after_delete.status_code == 200
    assets_after_delete = list_after_delete.json()["assets"]
    private_key_after_delete = next(item for item in assets_after_delete if item["field_name"] == "private_key")
    assert private_key_after_delete["current_object_uri"] is None
    assert all(version["is_active"] is False for version in private_key_after_delete["versions"])


def test_payment_config_reserve_upload_uses_minio_presigned_url(client: TestClient, monkeypatch) -> None:
    headers = auth_headers(client)
    create_resp = client.post(
        "/api/payment-configs",
        json={
            "channel": "wechat_pay",
            "merchant_name": "MinIO 商户",
            "merchant_id": "wx-minio-001",
            "callback_url": "https://api.example.com/api/payment/callback/wechat_pay",
            "is_sandbox": True,
        },
        headers=headers,
    )
    assert create_resp.status_code == 200
    config_id = create_resp.json()["id"]

    monkeypatch.setattr(payment_configs, "get_object_storage_driver", lambda: "minio")
    monkeypatch.setattr(
        payment_configs,
        "build_presigned_put_url",
        lambda object_key, expires_seconds=None: f"https://storage.example.com/uploads/{object_key}?X-Amz-Signature=fake",
    )
    monkeypatch.setattr(payment_configs, "get_text_object", lambda object_key: "merchant-private-key-content")

    reserve_resp = client.post(
        f"/api/payment-configs/{config_id}/credentials/reserve-upload",
        json={"field_name": "wechat_private_key_path", "file_name": "merchant_private.pem"},
        headers=headers,
    )
    assert reserve_resp.status_code == 200
    reserve_body = reserve_resp.json()
    assert reserve_body["upload_url"].startswith("https://storage.example.com/uploads/")
    assert "X-Amz-Signature" in reserve_body["upload_url"]

    bind_resp = client.post(
        f"/api/payment-configs/{config_id}/credentials/bind-upload",
        json={"field_name": "wechat_private_key_path", "upload_token": reserve_body["upload_token"]},
        headers=headers,
    )
    assert bind_resp.status_code == 200
    assert bind_resp.json()["object_uri"] == reserve_body["object_uri"]

    session = client.app.state.testing_session_factory()
    try:
        stored = session.get(PaymentProviderConfig, config_id)
        assert stored is not None
        assert stored.extra_config["private_key_path"] == reserve_body["object_uri"]
        asset_path = resolve_object_asset_path(stored.extra_config["private_key_path"])
        assert asset_path.exists()
        assert asset_path.read_text(encoding="utf-8").startswith(ENCRYPTED_PREFIX)
    finally:
        session.close()


def test_payment_tasks_query_and_close_expired_orders(client: TestClient, monkeypatch) -> None:
    headers = auth_headers(client)

    customer_resp = client.post(
        "/api/customers",
        json={"name": "任务客户", "phone": "13900007777"},
        headers=headers,
    )
    assert customer_resp.status_code == 200
    customer = customer_resp.json()

    category_resp = client.post(
        "/api/product-categories",
        json={"name": "任务分类", "code": "task-category"},
        headers=headers,
    )
    assert category_resp.status_code == 200
    category = category_resp.json()

    product_resp = client.post(
        "/api/products",
        json={
            "category_id": category["id"],
            "name": "任务商品",
            "slug": "task-product",
            "price": "39.00",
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

    class FakeGateway:
        def query_order(self, payment: Payment):
            return {"status": "trade_success", "detail": "paid remotely"}

        def close_order(self, payment: Payment):
            return {"status": "closed", "detail": f"closed {payment.transaction_id}"}

    monkeypatch.setattr(payment_tasks, "SessionLocal", client.app.state.testing_session_factory)
    monkeypatch.setattr(payment_tasks, "get_payment_gateway", lambda channel, db: FakeGateway())

    checked = payment_tasks.query_pending_payments()
    assert checked >= 1

    session = client.app.state.testing_session_factory()
    try:
        db_order = session.get(Order, order["id"])
        assert db_order.status.value == "paid"
        assert db_order.payment_status.value == "success"
        db_payment = session.query(Payment).filter(Payment.order_id == order["id"]).first()
        assert db_payment.status == PaymentStatus.success

        db_order.status = OrderStatus.pending
        db_order.payment_status = PaymentStatus.pending
        db_payment.status = PaymentStatus.pending
        db_order.created_at = datetime.now(timezone.utc) - timedelta(minutes=31)
        session.commit()
    finally:
        session.close()

    closed = payment_tasks.close_expired_orders()
    assert closed >= 1

    session = client.app.state.testing_session_factory()
    try:
        db_order = session.get(Order, order["id"])
        db_payment = session.query(Payment).filter(Payment.order_id == order["id"]).first()
        db_product = session.get(Product, product["id"])
        assert db_order.status.value == "closed"
        assert db_order.payment_status.value == "failed"
        assert db_payment.status == PaymentStatus.failed
        assert db_product.stock == 5
        assert db_payment.callback_payload["status"] == "closed"
    finally:
        session.close()
