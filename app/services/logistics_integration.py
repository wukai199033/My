from __future__ import annotations

import base64
import hashlib
from datetime import datetime, timezone
from decimal import Decimal
from html import escape
from typing import Any

import httpx
from fastapi import HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import LogisticsApiConfig, LogisticsCompany, Order, OrderStatus, Product, ShipAddress, ShippingStatus, User
from app.schemas.logistics import LogisticsApiConfigUpdate
from app.services.audit_logs import write_audit_log


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def get_logistics_api_config(db: Session, provider: str | None = None) -> LogisticsApiConfig | None:
    stmt = select(LogisticsApiConfig)
    if provider:
        stmt = stmt.where(LogisticsApiConfig.provider == provider)
    else:
        stmt = stmt.order_by(LogisticsApiConfig.enabled.desc(), LogisticsApiConfig.updated_at.desc(), LogisticsApiConfig.id.desc())
    return db.scalar(stmt.limit(1))


def get_enabled_logistics_api_config(db: Session) -> LogisticsApiConfig | None:
    return db.scalar(
        select(LogisticsApiConfig)
        .where(LogisticsApiConfig.enabled.is_(True))
        .order_by(LogisticsApiConfig.updated_at.desc(), LogisticsApiConfig.id.desc())
        .limit(1)
    )


def upsert_logistics_api_config(
    db: Session,
    *,
    payload: LogisticsApiConfigUpdate,
    updated_by: int | None,
) -> LogisticsApiConfig:
    config = db.scalar(select(LogisticsApiConfig).where(LogisticsApiConfig.provider == payload.provider))
    if config is None:
        config = LogisticsApiConfig(provider=payload.provider)
        db.add(config)
    config.merchant_id = payload.merchant_id
    config.api_key = payload.api_key
    config.api_secret = payload.api_secret
    config.callback_url = payload.callback_url
    config.enabled = payload.enabled
    config.extra_config = payload.extra_config
    config.updated_by = updated_by
    db.commit()
    db.refresh(config)
    return config


def _resolve_total_weight(db: Session, order: Order) -> Decimal:
    total = Decimal("0")
    for item in order.items:
        product = db.get(Product, item.product_id)
        weight = Decimal(str(getattr(product, "weight", 0) or 0))
        total += weight * Decimal(str(item.quantity))
    return total


def _build_mock_tracking_number(order: Order, logistics_company: LogisticsCompany) -> str:
    seed = f"{logistics_company.code}-{order.id}-{int(_utcnow().timestamp())}"
    suffix = hashlib.sha1(seed.encode("utf-8")).hexdigest().upper()[:10]
    return f"{logistics_company.code.upper()}{order.id:06d}{suffix}"


def _extract_tracking_number(remote_payload: dict[str, Any]) -> str | None:
    for key in ("tracking_number", "trackingNo", "waybill_code", "waybillCode", "logisticCode"):
        value = remote_payload.get(key)
        if value:
            return str(value)
    data = remote_payload.get("data")
    if isinstance(data, dict):
        for key in ("tracking_number", "trackingNo", "waybill_code", "waybillCode", "logisticCode"):
            value = data.get(key)
            if value:
                return str(value)
    return None


def auto_fetch_tracking_number(
    db: Session,
    *,
    order: Order,
    logistics_company: LogisticsCompany,
    ship_address: ShipAddress,
) -> str:
    config = get_enabled_logistics_api_config(db)
    if (
        config is None
        or not config.api_key
        or not config.api_secret
        or not isinstance(config.extra_config, dict)
        or not config.extra_config.get("shipment_endpoint")
    ):
        return _build_mock_tracking_number(order, logistics_company)

    payload = {
        "order_no": order.order_no,
        "company_code": logistics_company.code,
        "ship_from": {
            "contact": ship_address.contact,
            "phone": ship_address.phone,
            "province": ship_address.province,
            "city": ship_address.city,
            "district": ship_address.district,
            "detail": ship_address.detail,
        },
        "ship_to": {
            "contact": order.delivery_contact,
            "phone": order.delivery_phone,
            "province": order.delivery_province,
            "city": order.delivery_city,
            "district": order.delivery_district,
            "detail": order.delivery_detail,
        },
        "goods_summary": [item.product_name for item in order.items],
        "total_quantity": sum(item.quantity for item in order.items),
        "total_weight": str(_resolve_total_weight(db, order)),
    }
    headers = {
        "X-Merchant-Id": config.merchant_id or "",
        "X-Api-Key": config.api_key or "",
        "X-Api-Secret": config.api_secret or "",
    }
    try:
        with httpx.Client(timeout=15) as client:
            response = client.post(str(config.extra_config["shipment_endpoint"]), json=payload, headers=headers)
            response.raise_for_status()
            remote_payload = response.json()
    except Exception:
        return _build_mock_tracking_number(order, logistics_company)

    tracking_number = _extract_tracking_number(remote_payload)
    if not tracking_number:
        return _build_mock_tracking_number(order, logistics_company)
    return tracking_number


def validate_ship_order_state(order: Order) -> None:
    if order.shipping_status == ShippingStatus.shipped:
        raise HTTPException(status_code=409, detail="Order has already been shipped")
    if order.status != OrderStatus.paid:
        raise HTTPException(status_code=400, detail="Only paid orders can be shipped")


def apply_shipping_to_order(
    db: Session,
    *,
    order: Order,
    logistics_company: LogisticsCompany,
    ship_address: ShipAddress,
    tracking_number: str,
    actor: User | None = None,
    request: Request | None = None,
    reason: str = "管理端发货",
) -> Order:
    validate_ship_order_state(order)
    if not logistics_company.enabled:
        raise HTTPException(status_code=400, detail="Selected logistics company is disabled")
    if not tracking_number.strip():
        raise HTTPException(status_code=400, detail="Tracking number is required")

    order.logistics_company_id = logistics_company.id
    order.ship_address_id = ship_address.id
    order.tracking_number = tracking_number.strip()
    order.status = OrderStatus.shipped
    order.shipping_status = ShippingStatus.shipped
    order.shipped_at = _utcnow()
    order.is_waybill_printed = False
    order.waybill_printed_at = None
    write_audit_log(
        db,
        actor=actor,
        action="order.ship",
        target_type="order",
        target_id=order.id,
        request=request,
        reason=reason,
        detail={
            "order_id": order.id,
            "order_no": order.order_no,
            "customer_id": order.customer_id,
            "tracking_number": order.tracking_number,
            "logistics_company_id": logistics_company.id,
            "ship_address_id": ship_address.id,
            "device_info": request.headers.get("user-agent") if request else None,
        },
    )
    return order


def _barcode_svg_data_uri(value: str) -> str:
    bits = hashlib.sha256(value.encode("utf-8")).hexdigest()
    x = 12
    bars: list[str] = []
    for char in bits:
        width = 2 if int(char, 16) % 2 == 0 else 4
        height = 72 if int(char, 16) < 8 else 88
        bars.append(f'<rect x="{x}" y="8" width="{width}" height="{height}" fill="#111827" />')
        x += width + 1
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="320" height="120" viewBox="0 0 320 120">'
        '<rect width="320" height="120" fill="#ffffff" />'
        f'{"".join(bars)}'
        f'<text x="160" y="112" text-anchor="middle" font-size="14" font-family="Arial">{escape(value)}</text>'
        "</svg>"
    )
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


def build_waybill_html(orders: list[Order], *, paper_size: str = "100mmx180mm") -> str:
    pages: list[str] = []
    for order in orders:
        if order.ship_address is None:
            raise HTTPException(status_code=400, detail=f"Order {order.order_no} has no ship address")
        if order.logistics_company is None or not order.tracking_number:
            raise HTTPException(status_code=400, detail=f"Order {order.order_no} has no logistics info")
        goods = "".join(
            f"<li>{escape(item.product_name)} x {item.quantity}</li>"
            for item in order.items
        ) or "<li>暂无商品信息</li>"
        recipient = " ".join(filter(None, [order.delivery_contact, order.delivery_phone])) or "收件信息待补充"
        recipient_address = "".join(
            filter(
                None,
                [order.delivery_province, order.delivery_city, order.delivery_district, order.delivery_detail],
            )
        ) or "收货地址待补充"
        sender = f"{escape(order.ship_address.contact)} {escape(order.ship_address.phone)}"
        sender_address = (
            f"{escape(order.ship_address.province)}{escape(order.ship_address.city)}"
            f"{escape(order.ship_address.district)}{escape(order.ship_address.detail)}"
        )
        pages.append(
            f"""
            <section class="waybill-page">
              <header class="waybill-header">
                <div>
                  <div class="waybill-title">{escape(order.logistics_company.name)} 电子面单</div>
                  <div class="waybill-subtitle">订单号：{escape(order.order_no)}</div>
                </div>
                <div class="waybill-tag">{escape(paper_size)}</div>
              </header>
              <div class="waybill-grid">
                <div class="waybill-card">
                  <div class="waybill-label">寄件人</div>
                  <div class="waybill-value">{sender}</div>
                  <div class="waybill-muted">{sender_address}</div>
                </div>
                <div class="waybill-card">
                  <div class="waybill-label">收件人</div>
                  <div class="waybill-value">{escape(recipient)}</div>
                  <div class="waybill-muted">{escape(recipient_address)}</div>
                </div>
              </div>
              <div class="waybill-code">
                <div class="waybill-label">运单号</div>
                <div class="waybill-number">{escape(order.tracking_number)}</div>
                <img class="barcode" src="{_barcode_svg_data_uri(order.tracking_number)}" alt="barcode" />
              </div>
              <div class="waybill-card">
                <div class="waybill-label">商品信息</div>
                <ul class="goods-list">{goods}</ul>
                <div class="waybill-note">备注：{escape(order.remark or "无")}</div>
              </div>
            </section>
            """
        )
    return f"""
    <!doctype html>
    <html lang="zh-CN">
      <head>
        <meta charset="utf-8" />
        <title>物流面单</title>
        <style>
          @page {{ size: {paper_size}; margin: 6mm; }}
          * {{ box-sizing: border-box; }}
          body {{ margin: 0; font-family: Arial, "Microsoft YaHei", sans-serif; background: #f8fafc; color: #111827; }}
          .waybill-page {{ width: 100%; min-height: 168mm; padding: 8mm; background: #fff; page-break-after: always; }}
          .waybill-page:last-child {{ page-break-after: auto; }}
          .waybill-header, .waybill-grid {{ display: flex; justify-content: space-between; gap: 12px; }}
          .waybill-title {{ font-size: 20px; font-weight: 700; }}
          .waybill-subtitle, .waybill-muted, .waybill-note {{ color: #64748b; font-size: 12px; line-height: 1.5; }}
          .waybill-tag {{ padding: 4px 10px; border-radius: 999px; background: #eff6ff; color: #2563eb; font-size: 12px; font-weight: 700; }}
          .waybill-grid {{ margin-top: 14px; }}
          .waybill-card {{ flex: 1; border: 1px solid #e2e8f0; border-radius: 12px; padding: 12px; }}
          .waybill-label {{ font-size: 12px; font-weight: 700; color: #475569; }}
          .waybill-value, .waybill-number {{ margin-top: 6px; font-size: 16px; font-weight: 700; }}
          .waybill-code {{ margin: 14px 0; border: 1px dashed #94a3b8; border-radius: 12px; padding: 14px 12px; text-align: center; }}
          .barcode {{ width: 100%; max-width: 280px; height: 110px; object-fit: contain; margin-top: 12px; }}
          .goods-list {{ margin: 8px 0 0; padding-left: 18px; font-size: 13px; line-height: 1.6; }}
        </style>
      </head>
      <body>
        {''.join(pages)}
      </body>
    </html>
    """
