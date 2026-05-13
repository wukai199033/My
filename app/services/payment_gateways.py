from __future__ import annotations

import atexit
from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
from dataclasses import dataclass
from threading import Lock
from typing import Any
from uuid import uuid4

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.cache import remember_once
from app.core.config import settings
from app.models.entities import Order, Payment, PaymentChannel, PaymentProviderConfig
from app.services.payment_crypto import decrypt_aes_gcm_resource, decrypt_sensitive_mapping, load_secret_value, rsa_sha256_sign, rsa_sha256_verify


@dataclass
class PaymentRuntimeConfig:
    channel: PaymentChannel
    merchant_id: str
    app_id: str | None
    api_key: str | None
    private_key: str | None
    private_key_path: str | None
    public_key: str | None
    public_key_path: str | None
    callback_url: str
    is_sandbox: bool = True
    gateway_base_url: str | None = None
    merchant_serial_no: str | None = None
    platform_serial_no: str | None = None
    api_v3_key: str | None = None
    sign_type: str = "RSA2"
    request_timeout_seconds: int = 15
    callback_tolerance_seconds: int = 300
    callback_replay_ttl_seconds: int = 600
    extra_config: dict[str, Any] | None = None

    @property
    def resolved_private_key(self) -> str | None:
        return load_secret_value(self.private_key, self.private_key_path)

    @property
    def resolved_public_key(self) -> str | None:
        return load_secret_value(self.public_key, self.public_key_path)


class PaymentGateway(ABC):
    channel: PaymentChannel

    def __init__(self, config: PaymentRuntimeConfig) -> None:
        self.config = config

    @abstractmethod
    def create_order(self, order: Order, amount: Decimal, *, client_ip: str | None = None) -> dict[str, Any]:
        """Create a remote payment order and return frontend-facing credentials."""

    @abstractmethod
    def query_order(self, payment: Payment) -> dict[str, Any]:
        """Query remote order state and normalize it to a generic response."""

    @abstractmethod
    def handle_callback(self, payload: dict[str, Any], headers: dict[str, str], raw_body: bytes = b"") -> dict[str, Any]:
        """Validate the callback signature and normalize the callback result."""

    @abstractmethod
    def refund(self, payment: Payment, amount: Decimal | None = None) -> dict[str, Any]:
        """Trigger a remote refund and return a normalized refund result."""

    @abstractmethod
    def close_order(self, payment: Payment) -> dict[str, Any]:
        """Close a remote unpaid order and return a normalized response."""

    def _build_canonical_payload(self, payload: dict[str, Any], *, exclude: set[str] | None = None) -> str:
        filtered = {
            key: value
            for key, value in payload.items()
            if (exclude is None or key not in exclude) and value not in (None, "")
        }
        return "&".join(f"{key}={filtered[key]}" for key in sorted(filtered))

    def _json_payload(self, payload: dict[str, Any]) -> str:
        return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

    def _mark_callback_once(self, fingerprint: str) -> bool:
        key = f"payment_callback:{self.channel.value}:{fingerprint}"
        remembered = remember_once(key, ttl_seconds=self.config.callback_replay_ttl_seconds)
        if remembered is None:
            raise RuntimeError("Payment callback replay protection is unavailable")
        return remembered

    def _header_value(self, headers: dict[str, str], *candidate_names: str) -> str | None:
        normalized = {key.lower(): value for key, value in headers.items()}
        for name in candidate_names:
            value = normalized.get(name.lower())
            if value:
                return value
        return None

    def _ensure_timestamp_fresh(self, timestamp_value: str | None, *, default_timezone: timezone = timezone.utc) -> None:
        if not timestamp_value:
            return
        parsed: datetime | None = None
        if timestamp_value.isdigit():
            parsed = datetime.fromtimestamp(int(timestamp_value), tz=timezone.utc)
        else:
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S"):
                try:
                    parsed = datetime.strptime(timestamp_value, fmt)
                    if parsed.tzinfo is None:
                        parsed = parsed.replace(tzinfo=default_timezone)
                    else:
                        parsed = parsed.astimezone(timezone.utc)
                    break
                except ValueError:
                    continue
        if parsed is None:
            raise ValueError("Unsupported callback timestamp")
        delta = abs((datetime.now(timezone.utc) - parsed).total_seconds())
        if delta > self.config.callback_tolerance_seconds:
            raise ValueError("Callback timestamp outside allowed window")

    def _http_client_cache_key(self) -> tuple[str, str, int, int, int]:
        return (
            self.channel.value,
            (self.config.gateway_base_url or "").rstrip("/"),
            self.config.request_timeout_seconds,
            settings.payment_http_max_connections,
            settings.payment_http_max_keepalive_connections,
        )

    def _http_client(self) -> httpx.Client:
        return _get_shared_http_client(
            self._http_client_cache_key(),
            timeout=self.config.request_timeout_seconds,
        )

    def _cents(self, amount: Decimal | float | int) -> int:
        return int(Decimal(str(amount)) * 100)


class WechatPayGateway(PaymentGateway):
    channel = PaymentChannel.wechat_pay

    def create_order(self, order: Order, amount: Decimal, *, client_ip: str | None = None) -> dict[str, Any]:
        out_trade_no = f"WX-{order.order_no}-{uuid4().hex[:8]}"
        payload = {
            "appid": self.config.app_id or self.config.extra_config.get("appid") if self.config.extra_config else self.config.app_id,
            "mchid": self.config.merchant_id,
            "description": f"Order {order.order_no}",
            "out_trade_no": out_trade_no,
            "notify_url": self.config.callback_url,
            "amount": {"total": self._cents(amount), "currency": "CNY"},
        }
        if client_ip:
            payload["scene_info"] = {"payer_client_ip": client_ip}
        if self.config.is_sandbox or not self.config.resolved_private_key or not self.config.merchant_serial_no:
            return {
                "gateway": self.channel.value,
                "out_trade_no": out_trade_no,
                "mch_id": self.config.merchant_id,
                "amount": str(amount),
                "client_ip": client_ip,
                "callback_url": self.config.callback_url,
                "prepay_id": f"prepay_{uuid4().hex}",
                "request_payload": payload,
            }

        body = self._json_payload(payload)
        timestamp = str(int(datetime.now(timezone.utc).timestamp()))
        nonce = uuid4().hex
        signature_message = f"POST\n/v3/pay/transactions/native\n{timestamp}\n{nonce}\n{body}\n"
        signature = rsa_sha256_sign(signature_message, self.config.resolved_private_key)
        authorization = (
            'WECHATPAY2-SHA256-RSA2048 '
            f'mchid="{self.config.merchant_id}",'
            f'nonce_str="{nonce}",'
            f'signature="{signature}",'
            f'timestamp="{timestamp}",'
            f'serial_no="{self.config.merchant_serial_no}"'
        )
        client = self._http_client()
        response = client.post(
            f"{self.config.gateway_base_url.rstrip('/')}/v3/pay/transactions/native",
            content=body.encode("utf-8"),
            headers={
                "Authorization": authorization,
                "Accept": "application/json",
                "Content-Type": "application/json",
                "Wechatpay-Serial": self.config.platform_serial_no or "",
            },
        )
        response.raise_for_status()
        remote = response.json()
        return {
            "gateway": self.channel.value,
            "out_trade_no": out_trade_no,
            "mch_id": self.config.merchant_id,
            "amount": str(amount),
            "callback_url": self.config.callback_url,
            "code_url": remote.get("code_url"),
            "prepay_id": remote.get("prepay_id"),
            "response": remote,
        }

    def query_order(self, payment: Payment) -> dict[str, Any]:
        if self.config.is_sandbox or not self.config.resolved_private_key or not self.config.merchant_serial_no:
            return {"status": payment.status, "detail": "Wechat sandbox query stub"}
        path = f"/v3/pay/transactions/out-trade-no/{payment.transaction_id}?mchid={self.config.merchant_id}"
        timestamp = str(int(datetime.now(timezone.utc).timestamp()))
        nonce = uuid4().hex
        signature = rsa_sha256_sign(f"GET\n{path}\n{timestamp}\n{nonce}\n\n", self.config.resolved_private_key)
        authorization = (
            'WECHATPAY2-SHA256-RSA2048 '
            f'mchid="{self.config.merchant_id}",nonce_str="{nonce}",signature="{signature}",timestamp="{timestamp}",serial_no="{self.config.merchant_serial_no}"'
        )
        client = self._http_client()
        response = client.get(
            f"{self.config.gateway_base_url.rstrip('/')}{path}",
            headers={"Authorization": authorization, "Accept": "application/json"},
        )
        response.raise_for_status()
        remote = response.json()
        return {
            "status": remote.get("trade_state", payment.status),
            "detail": "Wechat query executed",
            "raw": remote,
        }

    def handle_callback(self, payload: dict[str, Any], headers: dict[str, str], raw_body: bytes = b"") -> dict[str, Any]:
        signature = self._header_value(headers, "Wechatpay-Signature") or payload.get("signature")
        if not signature:
            return {"verified": False, "status": "failed", "detail": "Missing signature"}
        timestamp = self._header_value(headers, "Wechatpay-Timestamp") or str(payload.get("timestamp", ""))
        nonce = self._header_value(headers, "Wechatpay-Nonce") or str(payload.get("nonce", ""))
        allow_demo_signature = signature == "demo" and (
            self.config.is_sandbox or not self.config.resolved_public_key or not self.config.api_v3_key
        )
        try:
            self._ensure_timestamp_fresh(timestamp)
        except ValueError as exc:
            return {"verified": False, "status": "failed", "detail": str(exc)}
        if timestamp or nonce or not allow_demo_signature:
            replay_key = f"{timestamp}:{nonce}:{signature}"
        else:
            # Sandbox callbacks often omit provider headers. Fall back to
            # order-specific fields so different demo payments don't collide.
            replay_key = ":".join(
                [
                    "demo",
                    str(payload.get("out_trade_no") or payload.get("transaction_id") or ""),
                    str(payload.get("status") or payload.get("trade_state") or ""),
                    str(signature),
                ]
            )
        if not allow_demo_signature:
            if not raw_body:
                raw_body = self._json_payload(payload).encode("utf-8")
            message = f"{timestamp}\n{nonce}\n{raw_body.decode('utf-8')}\n"
            public_key = self.config.resolved_public_key
            if not public_key or not rsa_sha256_verify(message, signature, public_key):
                return {"verified": False, "status": "failed", "detail": "Invalid WeChat callback signature"}
        resource_payload = payload
        if payload.get("resource") and self.config.api_v3_key:
            resource = payload["resource"]
            try:
                decrypted = decrypt_aes_gcm_resource(
                    self.config.api_v3_key,
                    resource["nonce"],
                    resource["ciphertext"],
                    resource.get("associated_data"),
                )
                resource_payload = json.loads(decrypted)
            except Exception as exc:
                return {"verified": False, "status": "failed", "detail": f"Failed to decrypt callback resource: {exc}"}
        if not self._mark_callback_once(replay_key):
            return {"verified": True, "replayed": True, "detail": "duplicate callback"}
        return {
            "verified": True,
            "status": resource_payload.get("trade_state")
            or ("SUCCESS" if str(payload.get("status", "")).lower() == "success" else payload.get("status", "SUCCESS")),
            "transaction_id": resource_payload.get("transaction_id") or f"wx_{uuid4().hex}",
            "out_trade_no": resource_payload.get("out_trade_no") or payload.get("out_trade_no"),
            "amount": (
                f"{Decimal(str(resource_payload['amount']['total'])) / Decimal('100'):.2f}"
                if isinstance(resource_payload.get("amount"), dict) and resource_payload["amount"].get("total") is not None
                else None
            ),
            "merchant_id": resource_payload.get("mchid") or payload.get("mchid"),
            "app_id": resource_payload.get("appid") or payload.get("appid"),
            "paid_at": datetime.now(timezone.utc).isoformat(),
            "raw": {"headers": headers, "payload": payload, "resource": resource_payload},
        }

    def refund(self, payment: Payment, amount: Decimal | None = None) -> dict[str, Any]:
        refund_amount = Decimal(str(amount or payment.amount))
        if self.config.is_sandbox or not self.config.resolved_private_key or not self.config.merchant_serial_no:
            return {"status": "refund", "refund_id": f"wx_refund_{uuid4().hex[:16]}", "amount": str(refund_amount)}
        payload = {
            "out_trade_no": payment.transaction_id,
            "out_refund_no": f"REF-{uuid4().hex[:18]}",
            "reason": "Backend refund",
            "notify_url": self.config.callback_url,
            "amount": {"refund": self._cents(refund_amount), "total": self._cents(payment.amount), "currency": "CNY"},
        }
        body = self._json_payload(payload)
        timestamp = str(int(datetime.now(timezone.utc).timestamp()))
        nonce = uuid4().hex
        signature = rsa_sha256_sign(f"POST\n/v3/refund/domestic/refunds\n{timestamp}\n{nonce}\n{body}\n", self.config.resolved_private_key)
        authorization = (
            'WECHATPAY2-SHA256-RSA2048 '
            f'mchid="{self.config.merchant_id}",nonce_str="{nonce}",signature="{signature}",timestamp="{timestamp}",serial_no="{self.config.merchant_serial_no}"'
        )
        client = self._http_client()
        response = client.post(
            f"{self.config.gateway_base_url.rstrip('/')}/v3/refund/domestic/refunds",
            content=body.encode("utf-8"),
            headers={"Authorization": authorization, "Accept": "application/json", "Content-Type": "application/json"},
        )
        response.raise_for_status()
        remote = response.json()
        return {"status": "refund", "refund_id": remote.get("refund_id"), "amount": str(refund_amount), "response": remote}

    def close_order(self, payment: Payment) -> dict[str, Any]:
        if self.config.is_sandbox or not self.config.resolved_private_key or not self.config.merchant_serial_no:
            return {"status": "closed", "detail": "Wechat sandbox close stub"}
        path = f"/v3/pay/transactions/out-trade-no/{payment.transaction_id}/close"
        body = self._json_payload({"mchid": self.config.merchant_id})
        timestamp = str(int(datetime.now(timezone.utc).timestamp()))
        nonce = uuid4().hex
        signature = rsa_sha256_sign(f"POST\n{path}\n{timestamp}\n{nonce}\n{body}\n", self.config.resolved_private_key)
        authorization = (
            'WECHATPAY2-SHA256-RSA2048 '
            f'mchid="{self.config.merchant_id}",nonce_str="{nonce}",signature="{signature}",timestamp="{timestamp}",serial_no="{self.config.merchant_serial_no}"'
        )
        client = self._http_client()
        response = client.post(
            f"{self.config.gateway_base_url.rstrip('/')}{path}",
            content=body.encode("utf-8"),
            headers={"Authorization": authorization, "Accept": "application/json", "Content-Type": "application/json"},
        )
        response.raise_for_status()
        return {"status": "closed", "detail": "Wechat order closed"}


class AlipayGateway(PaymentGateway):
    channel = PaymentChannel.alipay

    def create_order(self, order: Order, amount: Decimal, *, client_ip: str | None = None) -> dict[str, Any]:
        out_trade_no = f"ALI-{order.order_no}-{uuid4().hex[:8]}"
        params = {
            "app_id": self.config.app_id,
            "method": "alipay.trade.precreate",
            "format": "JSON",
            "charset": "utf-8",
            "sign_type": self.config.sign_type,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "version": "1.0",
            "notify_url": self.config.callback_url,
            "biz_content": self._json_payload(
                {
                    "out_trade_no": out_trade_no,
                    "total_amount": f"{Decimal(str(amount)):.2f}",
                    "subject": f"Order {order.order_no}",
                    "store_id": self.config.merchant_id,
                    "buyer_id": self.config.extra_config.get("buyer_id") if self.config.extra_config else None,
                }
            ),
        }
        private_key = self.config.resolved_private_key
        if self.config.is_sandbox or not private_key:
            return {
                "gateway": self.channel.value,
                "out_trade_no": out_trade_no,
                "app_id": self.config.app_id,
                "amount": str(amount),
                "notify_url": self.config.callback_url,
                "pay_url": f"{self.config.gateway_base_url}?out_trade_no={out_trade_no}",
                "client_ip": client_ip,
                "request_payload": params,
            }
        sign_content = self._build_canonical_payload(params)
        params["sign"] = rsa_sha256_sign(sign_content, private_key)
        client = self._http_client()
        response = client.post(self.config.gateway_base_url, data=params)
        response.raise_for_status()
        remote = response.json()
        precreate_response = remote.get("alipay_trade_precreate_response", remote)
        return {
            "gateway": self.channel.value,
            "out_trade_no": out_trade_no,
            "app_id": self.config.app_id,
            "amount": str(amount),
            "notify_url": self.config.callback_url,
            "qr_code": precreate_response.get("qr_code"),
            "pay_url": self.config.gateway_base_url,
            "form_params": params,
            "response": remote,
        }

    def query_order(self, payment: Payment) -> dict[str, Any]:
        if self.config.is_sandbox or not self.config.resolved_private_key:
            return {"status": payment.status, "detail": "Alipay sandbox query stub"}
        params = {
            "app_id": self.config.app_id,
            "method": "alipay.trade.query",
            "format": "JSON",
            "charset": "utf-8",
            "sign_type": self.config.sign_type,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "version": "1.0",
            "biz_content": self._json_payload({"out_trade_no": payment.transaction_id}),
        }
        params["sign"] = rsa_sha256_sign(self._build_canonical_payload(params), self.config.resolved_private_key)
        client = self._http_client()
        response = client.post(self.config.gateway_base_url, data=params)
        response.raise_for_status()
        remote = response.json()
        query_response = remote.get("alipay_trade_query_response", remote)
        return {"status": query_response.get("trade_status", payment.status), "detail": "Alipay query executed", "raw": remote}

    def handle_callback(self, payload: dict[str, Any], headers: dict[str, str], raw_body: bytes = b"") -> dict[str, Any]:
        signature = payload.get("sign") or self._header_value(headers, "X-Alipay-Signature")
        if not signature:
            return {"verified": False, "status": "failed", "detail": "Missing signature"}
        allow_demo_signature = signature == "demo" and (self.config.is_sandbox or not self.config.resolved_public_key)
        try:
            self._ensure_timestamp_fresh(payload.get("notify_time"), default_timezone=timezone(timedelta(hours=8)))
        except ValueError as exc:
            return {"verified": False, "status": "failed", "detail": str(exc)}
        notify_id = payload.get("notify_id")
        if notify_id or not allow_demo_signature:
            replay_key = f"{notify_id}:{signature}"
        else:
            replay_key = ":".join(
                [
                    "demo",
                    str(payload.get("out_trade_no") or payload.get("trade_no") or ""),
                    str(payload.get("trade_status") or payload.get("status") or ""),
                    str(signature),
                ]
            )
        if not allow_demo_signature:
            public_key = self.config.resolved_public_key
            if not public_key:
                return {"verified": False, "status": "failed", "detail": "Missing Alipay public key"}
            canonical = self._build_canonical_payload(payload, exclude={"sign", "sign_type"})
            if not rsa_sha256_verify(canonical, signature, public_key):
                return {"verified": False, "status": "failed", "detail": "Invalid Alipay callback signature"}
        if not self._mark_callback_once(replay_key):
            return {"verified": True, "replayed": True, "detail": "duplicate callback"}
        return {
            "verified": True,
            "status": payload.get("trade_status")
            or ("TRADE_SUCCESS" if str(payload.get("status", "")).lower() == "success" else payload.get("status", "TRADE_SUCCESS")),
            "transaction_id": payload.get("trade_no") or f"ali_{uuid4().hex}",
            "out_trade_no": payload.get("out_trade_no"),
            "amount": payload.get("total_amount"),
            "merchant_id": payload.get("seller_id") or payload.get("store_id"),
            "app_id": payload.get("app_id"),
            "paid_at": datetime.now(timezone.utc).isoformat(),
            "raw": {"headers": headers, "payload": payload, "raw_body": raw_body.decode("utf-8", errors="ignore")},
        }

    def refund(self, payment: Payment, amount: Decimal | None = None) -> dict[str, Any]:
        refund_amount = Decimal(str(amount or payment.amount))
        if self.config.is_sandbox or not self.config.resolved_private_key:
            return {"status": "refund", "refund_id": f"ali_refund_{uuid4().hex[:16]}", "amount": str(refund_amount)}
        params = {
            "app_id": self.config.app_id,
            "method": "alipay.trade.refund",
            "format": "JSON",
            "charset": "utf-8",
            "sign_type": self.config.sign_type,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "version": "1.0",
            "biz_content": self._json_payload({"out_trade_no": payment.transaction_id, "refund_amount": f"{refund_amount:.2f}"}),
        }
        params["sign"] = rsa_sha256_sign(self._build_canonical_payload(params), self.config.resolved_private_key)
        client = self._http_client()
        response = client.post(self.config.gateway_base_url, data=params)
        response.raise_for_status()
        remote = response.json()
        refund_response = remote.get("alipay_trade_refund_response", remote)
        return {"status": "refund", "refund_id": refund_response.get("trade_no"), "amount": str(refund_amount), "response": remote}

    def close_order(self, payment: Payment) -> dict[str, Any]:
        if self.config.is_sandbox or not self.config.resolved_private_key:
            return {"status": "closed", "detail": "Alipay sandbox close stub"}
        params = {
            "app_id": self.config.app_id,
            "method": "alipay.trade.close",
            "format": "JSON",
            "charset": "utf-8",
            "sign_type": self.config.sign_type,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "version": "1.0",
            "biz_content": self._json_payload({"out_trade_no": payment.transaction_id}),
        }
        params["sign"] = rsa_sha256_sign(self._build_canonical_payload(params), self.config.resolved_private_key)
        client = self._http_client()
        response = client.post(self.config.gateway_base_url, data=params)
        response.raise_for_status()
        remote = response.json()
        return {"status": "closed", "detail": "Alipay order closed", "response": remote}


_http_client_lock = Lock()
_http_client_cache: dict[tuple[str, str, int, int, int], httpx.Client] = {}


def _get_shared_http_client(cache_key: tuple[str, str, int, int, int], *, timeout: int) -> httpx.Client:
    client = _http_client_cache.get(cache_key)
    if client is not None:
        return client
    with _http_client_lock:
        client = _http_client_cache.get(cache_key)
        if client is not None:
            return client
        client = httpx.Client(
            timeout=timeout,
            limits=httpx.Limits(
                max_connections=settings.payment_http_max_connections,
                max_keepalive_connections=settings.payment_http_max_keepalive_connections,
            ),
        )
        _http_client_cache[cache_key] = client
        return client


@atexit.register
def _close_shared_http_clients() -> None:
    for client in list(_http_client_cache.values()):
        try:
            client.close()
        except Exception:
            continue
    _http_client_cache.clear()


def _load_payment_runtime_config(channel: PaymentChannel, db: Session | None = None) -> PaymentRuntimeConfig:
    if settings.payment_dynamic_config_enabled and db is not None:
        dynamic_config = db.scalar(
            select(PaymentProviderConfig)
            .where(PaymentProviderConfig.channel == channel, PaymentProviderConfig.is_active.is_(True))
            .order_by(PaymentProviderConfig.id.desc())
        )
        if dynamic_config is not None:
            extra = decrypt_sensitive_mapping(dynamic_config.extra_config) or {}
            return PaymentRuntimeConfig(
                channel=channel,
                merchant_id=dynamic_config.merchant_id,
                app_id=dynamic_config.app_id or extra.get("app_id"),
                api_key=dynamic_config.api_key,
                private_key=dynamic_config.private_key or extra.get("private_key"),
                private_key_path=extra.get("private_key_path"),
                public_key=dynamic_config.public_key or extra.get("public_key"),
                public_key_path=extra.get("public_key_path"),
                callback_url=dynamic_config.callback_url
                or (
                    settings.wechat_pay_callback_url
                    if channel == PaymentChannel.wechat_pay
                    else settings.alipay_callback_url
                ),
                is_sandbox=dynamic_config.is_sandbox,
                gateway_base_url=extra.get("gateway_base_url")
                or (
                    settings.wechat_pay_gateway_base_url
                    if channel == PaymentChannel.wechat_pay
                    else settings.alipay_gateway_url
                ),
                merchant_serial_no=extra.get("merchant_serial_no"),
                platform_serial_no=extra.get("platform_serial_no"),
                api_v3_key=extra.get("api_v3_key"),
                sign_type=extra.get("sign_type", settings.alipay_sign_type),
                request_timeout_seconds=extra.get("request_timeout_seconds", settings.payment_request_timeout_seconds),
                callback_tolerance_seconds=extra.get("callback_tolerance_seconds", settings.payment_callback_tolerance_seconds),
                callback_replay_ttl_seconds=extra.get("callback_replay_ttl_seconds", settings.payment_callback_replay_ttl_seconds),
                extra_config=extra,
            )

    if channel == PaymentChannel.wechat_pay:
        return PaymentRuntimeConfig(
            channel=channel,
            merchant_id=settings.wechat_pay_mch_id,
            app_id=settings.wechat_pay_app_id,
            api_key=settings.wechat_pay_api_key,
            private_key=settings.wechat_pay_private_key,
            private_key_path=settings.wechat_pay_private_key_path,
            public_key=settings.wechat_pay_platform_public_key,
            public_key_path=settings.wechat_pay_platform_public_key_path,
            callback_url=settings.wechat_pay_callback_url,
            is_sandbox=settings.app_env != "production",
            gateway_base_url=settings.wechat_pay_gateway_base_url,
            merchant_serial_no=settings.wechat_pay_merchant_serial_no,
            platform_serial_no=settings.wechat_pay_platform_serial_no,
            api_v3_key=settings.wechat_pay_api_v3_key,
            request_timeout_seconds=settings.payment_request_timeout_seconds,
            callback_tolerance_seconds=settings.payment_callback_tolerance_seconds,
            callback_replay_ttl_seconds=settings.payment_callback_replay_ttl_seconds,
            extra_config={},
        )
    return PaymentRuntimeConfig(
        channel=channel,
        merchant_id=settings.alipay_app_id,
        app_id=settings.alipay_app_id,
        api_key=None,
        private_key=settings.alipay_private_key,
        private_key_path=settings.alipay_private_key_path,
        public_key=settings.alipay_public_key,
        public_key_path=settings.alipay_public_key_path,
        callback_url=settings.alipay_callback_url,
        is_sandbox=settings.app_env != "production",
        gateway_base_url=settings.alipay_gateway_url,
        sign_type=settings.alipay_sign_type,
        request_timeout_seconds=settings.payment_request_timeout_seconds,
        callback_tolerance_seconds=settings.payment_callback_tolerance_seconds,
        callback_replay_ttl_seconds=settings.payment_callback_replay_ttl_seconds,
        extra_config={},
    )


def get_payment_gateway(channel: PaymentChannel, db: Session | None = None) -> PaymentGateway:
    runtime_config = _load_payment_runtime_config(channel, db)
    if channel == PaymentChannel.wechat_pay:
        return WechatPayGateway(runtime_config)
    return AlipayGateway(runtime_config)
