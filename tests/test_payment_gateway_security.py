from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app.models.entities import PaymentChannel
from app.services.payment_crypto import rsa_sha256_sign
from app.services.payment_gateways import AlipayGateway, PaymentRuntimeConfig, WechatPayGateway


def generate_rsa_pair() -> tuple[str, str]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("utf-8")
    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")
    return private_pem, public_pem


def test_wechat_callback_signature_and_replay(monkeypatch) -> None:
    private_pem, public_pem = generate_rsa_pair()
    seen: set[str] = set()

    def fake_remember_once(key: str, value: str = "1", ttl_seconds: int = 600) -> bool:
        del value, ttl_seconds
        if key in seen:
            return False
        seen.add(key)
        return True

    monkeypatch.setattr("app.services.payment_gateways.remember_once", fake_remember_once)

    gateway = WechatPayGateway(
        PaymentRuntimeConfig(
            channel=PaymentChannel.wechat_pay,
            merchant_id="wx-merchant",
            app_id="wx-app",
            api_key=None,
            private_key=private_pem,
            private_key_path=None,
            public_key=public_pem,
            public_key_path=None,
            callback_url="https://api.example.com/callback",
            is_sandbox=False,
            merchant_serial_no="merchant-serial",
            callback_tolerance_seconds=300,
            callback_replay_ttl_seconds=600,
            extra_config={},
        )
    )

    payload = {"out_trade_no": "WX-ORDER-001", "transaction_id": "420000001", "trade_state": "SUCCESS"}
    raw_body = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    timestamp = str(int(datetime.now(timezone.utc).timestamp()))
    nonce = "nonce-001"
    signature = rsa_sha256_sign(f"{timestamp}\n{nonce}\n{raw_body.decode('utf-8')}\n", private_pem)
    headers = {"Wechatpay-Timestamp": timestamp, "Wechatpay-Nonce": nonce, "Wechatpay-Signature": signature}

    first = gateway.handle_callback(payload, headers, raw_body)
    assert first["verified"] is True
    assert first["out_trade_no"] == "WX-ORDER-001"

    second = gateway.handle_callback(payload, headers, raw_body)
    assert second["verified"] is True
    assert second["replayed"] is True


def test_alipay_callback_signature_verification(monkeypatch) -> None:
    private_pem, public_pem = generate_rsa_pair()
    monkeypatch.setattr("app.services.payment_gateways.remember_once", lambda *args, **kwargs: True)

    gateway = AlipayGateway(
        PaymentRuntimeConfig(
            channel=PaymentChannel.alipay,
            merchant_id="ali-store",
            app_id="ali-app",
            api_key=None,
            private_key=private_pem,
            private_key_path=None,
            public_key=public_pem,
            public_key_path=None,
            callback_url="https://api.example.com/callback",
            is_sandbox=False,
            sign_type="RSA2",
            callback_tolerance_seconds=300,
            callback_replay_ttl_seconds=600,
            extra_config={},
        )
    )

    payload = {
        "notify_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "notify_id": "notify-001",
        "out_trade_no": "ALI-ORDER-001",
        "trade_no": "202605090001",
        "trade_status": "TRADE_SUCCESS",
    }
    signature = rsa_sha256_sign(gateway._build_canonical_payload(payload), private_pem)
    payload["sign"] = signature
    payload["sign_type"] = "RSA2"

    result = gateway.handle_callback(payload, {}, json.dumps(payload).encode("utf-8"))
    assert result["verified"] is True
    assert result["out_trade_no"] == "ALI-ORDER-001"


def test_wechat_callback_fails_closed_when_replay_protection_is_unavailable(monkeypatch) -> None:
    private_pem, public_pem = generate_rsa_pair()
    monkeypatch.setattr("app.services.payment_gateways.remember_once", lambda *args, **kwargs: None)

    gateway = WechatPayGateway(
        PaymentRuntimeConfig(
            channel=PaymentChannel.wechat_pay,
            merchant_id="wx-merchant",
            app_id="wx-app",
            api_key=None,
            private_key=private_pem,
            private_key_path=None,
            public_key=public_pem,
            public_key_path=None,
            callback_url="https://api.example.com/callback",
            is_sandbox=False,
            merchant_serial_no="merchant-serial",
            callback_tolerance_seconds=300,
            callback_replay_ttl_seconds=600,
            extra_config={},
        )
    )

    payload = {"out_trade_no": "WX-ORDER-002", "transaction_id": "420000002", "trade_state": "SUCCESS"}
    raw_body = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    timestamp = str(int(datetime.now(timezone.utc).timestamp()))
    nonce = "nonce-002"
    signature = rsa_sha256_sign(f"{timestamp}\n{nonce}\n{raw_body.decode('utf-8')}\n", private_pem)
    headers = {"Wechatpay-Timestamp": timestamp, "Wechatpay-Nonce": nonce, "Wechatpay-Signature": signature}

    with pytest.raises(RuntimeError, match="replay protection is unavailable"):
        gateway.handle_callback(payload, headers, raw_body)
