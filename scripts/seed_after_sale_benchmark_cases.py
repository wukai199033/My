from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from app.models.entities import Order, OrderStatus, Payment, PaymentChannel, PaymentStatus, ShippingStatus
from app.db.session import SessionLocal
from app.core.config import settings


def _request_json(method: str, url: str, *, payload: dict | None = None, headers: dict[str, str] | None = None) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8") if payload is not None else None,
        headers={"Content-Type": "application/json", **(headers or {})},
        method=method,
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:  # pragma: no cover - script path
        detail = exc.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"{method} {url} failed: HTTP {exc.code} {detail}") from exc


def _login_admin(base_url: str) -> str:
    payload = _request_json(
        "POST",
        f"{base_url.rstrip('/')}/api/auth/login",
        payload={"username": settings.default_admin_email, "password": settings.default_admin_password},
    )
    return str(payload["access_token"])


def _create_product(base_url: str, admin_token: str, suffix: str) -> dict:
    headers = {"Authorization": f"Bearer {admin_token}"}
    category = _request_json(
        "POST",
        f"{base_url.rstrip('/')}/api/product-categories",
        payload={"name": f"售后压测分类-{suffix}", "code": f"after-sale-bench-cat-{suffix}"},
        headers=headers,
    )
    product = _request_json(
        "POST",
        f"{base_url.rstrip('/')}/api/products",
        payload={
            "category_id": category["id"],
            "name": f"售后压测商品-{suffix}",
            "slug": f"after-sale-benchmark-product-{suffix}",
            "price": "129.00",
            "stock": 500,
            "cover_image": "/uploads/products/after-sale-benchmark.png",
            "images": ["/uploads/products/after-sale-benchmark.png"],
            "status": "active",
        },
        headers=headers,
    )
    return product


def _register_and_login_buyer(base_url: str, index: int, suffix: str) -> tuple[str, str]:
    username = f"after-sale-bench-{suffix}-{index}"
    email = f"{username}@example.com"
    numeric_suffix = int(suffix, 16) % 1000000
    phone = f"13{numeric_suffix:06d}{index:03d}"
    password = "Admin12345"
    _request_json(
        "POST",
        f"{base_url.rstrip('/')}/api/auth/register",
        payload={"username": username, "email": email, "phone": phone, "password": password},
    )
    token_payload = _request_json(
        "POST",
        f"{base_url.rstrip('/')}/api/auth/login",
        payload={"username": username, "password": password},
    )
    return str(token_payload["access_token"]), phone


def _create_address(base_url: str, buyer_token: str, phone: str, index: int) -> int:
    payload = _request_json(
        "POST",
        f"{base_url.rstrip('/')}/api/user/address",
        payload={
            "contact": f"压测用户{index}",
            "phone": phone,
            "province_code": "310000",
            "city_code": "310100",
            "district_code": "310112",
            "province": "上海市",
            "city": "市辖区",
            "district": "闵行区",
            "detail": f"申虹路 {100 + index} 号",
            "is_default": True,
        },
        headers={"Authorization": f"Bearer {buyer_token}"},
    )
    return int(payload["data"]["id"])


def _create_order(base_url: str, buyer_token: str, address_id: int, product: dict) -> dict:
    return _request_json(
        "POST",
        f"{base_url.rstrip('/')}/api/store/orders",
        payload={
            "address_id": address_id,
            "items": [{"product_id": product["id"], "sku_id": product["skus"][0]["id"], "quantity": 1}],
        },
        headers={"Authorization": f"Bearer {buyer_token}"},
    )


def _mark_order_paid_and_shipped(order_id: int, transaction_id: str) -> None:
    with SessionLocal() as db:
        order = db.get(Order, order_id)
        if order is None:
            raise RuntimeError(f"Order {order_id} not found")
        order.payment_status = PaymentStatus.success
        order.status = OrderStatus.shipped
        order.shipping_status = ShippingStatus.shipped
        order.paid_at = datetime.now(timezone.utc)
        order.shipped_at = datetime.now(timezone.utc)
        db.add(
            Payment(
                order_id=order.id,
                channel=PaymentChannel.wechat_pay,
                amount=Decimal(str(order.payable_amount)),
                transaction_id=transaction_id,
                status=PaymentStatus.success,
                paid_at=datetime.now(timezone.utc),
            )
        )
        db.commit()


def _create_after_sale(base_url: str, buyer_token: str, order: dict, index: int) -> dict:
    return _request_json(
        "POST",
        f"{base_url.rstrip('/')}/api/after-sales",
        payload={
            "order_id": order["id"],
            "order_item_id": order["items"][0]["id"],
            "type": "return_refund",
            "reason": "物流异常",
            "description": f"压测样本 {index}",
            "images": ["/uploads/after-sales/benchmark-evidence.png"],
        },
        headers={
            "Authorization": f"Bearer {buyer_token}",
            "X-Idempotency-Key": f"after-sale-bench-create-{index}-{int(time.time() * 1000)}",
        },
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed wait_return after-sale cases for return-ship benchmark.")
    parser.add_argument("--base-url", default="http://localhost:8000", help="API base URL")
    parser.add_argument("--count", type=int, default=20, help="Number of wait_return after-sale cases to create")
    parser.add_argument(
        "--output",
        default="artifacts/after_sale_benchmark_cases.json",
        help="Output JSON file path relative to project root",
    )
    args = parser.parse_args()

    suffix = uuid4().hex[:8]
    admin_token = _login_admin(args.base_url)
    product = _create_product(args.base_url, admin_token, suffix)

    cases: list[dict[str, object]] = []
    for index in range(1, args.count + 1):
        buyer_token, phone = _register_and_login_buyer(args.base_url, index=index, suffix=suffix)
        address_id = _create_address(args.base_url, buyer_token, phone, index)
        order = _create_order(args.base_url, buyer_token, address_id, product)
        _mark_order_paid_and_shipped(order["id"], transaction_id=f"WX-BENCH-{suffix}-{index:04d}")
        after_sale = _create_after_sale(args.base_url, buyer_token, order, index)
        if after_sale.get("status") != "wait_return":
            raise RuntimeError(f"After-sale {after_sale.get('id')} status is {after_sale.get('status')}, expected wait_return")
        cases.append(
            {
                "buyer_token": buyer_token,
                "after_sale_id": after_sale["id"],
                "return_address_token": after_sale["return_address_token"],
                "company": "SF",
            }
        )

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "base_url": args.base_url,
        "count": len(cases),
        "product_id": product["id"],
        "admin_token": admin_token,
        "cases": cases,
    }
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"output": str(output_path), "count": len(cases), "product_id": product["id"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
