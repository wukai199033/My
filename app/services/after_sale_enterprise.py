from __future__ import annotations

import re
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
from typing import Any
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.cache import delete_keys, get_json, publish, remember_once, set_json
from app.core.security import sign_payload, verify_signed_payload
from app.models.entities import AfterSale, AfterSaleType, AfterSaleTypeConfig, Order, OrderItem, Product, ReturnWarehouse
from app.schemas.after_sale import AfterSaleEligibilityResponse, AfterSaleTypeOptionResponse, LogisticsValidationResponse
from app.services.after_sale_async import enqueue_after_sale_side_effect
AFTER_SALE_TYPE_CACHE_KEY = "after_sale:type_configs:v1"
AFTER_SALE_CONFIG_CHANNEL = "after_sale:config_refresh"
AFTER_SALE_EVENT_CHANNEL = "after_sale:events"
IDEMPOTENCY_TTL_SECONDS = 60
SENSITIVE_WORDS = ("投诉平台", "诈骗", "违法", "涉黄", "政治")

FLOW_STATUS_BY_STATUS = {
    "applied": 0,
    "approved": 1,
    "wait_return": 2,
    "returned": 3,
    "checking": 3,
    "finished": 4,
    "rejected": 5,
    "closed": 5,
}

ALLOWED_FLOW_TRANSITIONS: dict[int, set[int]] = {
    0: {0, 1, 2, 5},
    1: {1, 2, 3, 4, 5},
    2: {2, 3, 5},
    3: {3, 4, 5},
    4: {4},
    5: {5},
}

WAYBILL_PATTERN = re.compile(r"^[A-Za-z0-9\-]{8,32}$")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def ensure_utc_datetime(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def normalize_after_sale_type_code(value: str) -> AfterSaleType:
    try:
        return AfterSaleType(value)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Unsupported after-sale type: {value}") from exc


def _serialize_type_config(item: AfterSaleTypeConfig) -> dict[str, Any]:
    return {
        "id": item.id,
        "code": item.code,
        "name": item.name,
        "applicable_categories": item.applicable_categories,
        "validity_days": item.validity_days,
        "evidence_template": item.evidence_template,
        "status": item.status,
        "created_at": item.created_at.isoformat() if item.created_at else None,
        "updated_at": item.updated_at.isoformat() if item.updated_at else None,
    }


def refresh_after_sale_type_cache(db: Session) -> list[dict[str, Any]]:
    items = db.scalars(select(AfterSaleTypeConfig).order_by(AfterSaleTypeConfig.id.asc())).all()
    payload = {"items": [_serialize_type_config(item) for item in items]}
    set_json(AFTER_SALE_TYPE_CACHE_KEY, payload, ttl_seconds=3600)
    publish(AFTER_SALE_CONFIG_CHANNEL, {"scope": "after_sale_types", "refreshed_at": utcnow().isoformat()})
    return payload["items"]


def list_after_sale_type_configs_cached(db: Session, *, force_refresh: bool = False) -> list[dict[str, Any]]:
    if not force_refresh:
        cached = get_json(AFTER_SALE_TYPE_CACHE_KEY)
        if cached and isinstance(cached.get("items"), list):
            return cached["items"]
    return refresh_after_sale_type_cache(db)


def invalidate_after_sale_type_cache() -> None:
    delete_keys(AFTER_SALE_TYPE_CACHE_KEY)


def get_active_after_sale_type_options(
    db: Session,
    *,
    category_id: int | None,
    shipped_at: datetime | None,
) -> list[AfterSaleTypeOptionResponse]:
    now = utcnow()
    shipped_time = ensure_utc_datetime(shipped_at) or now
    options: list[AfterSaleTypeOptionResponse] = []
    for item in list_after_sale_type_configs_cached(db):
        if not item.get("status"):
            continue
        categories = item.get("applicable_categories") or []
        if category_id is not None and categories and category_id not in categories:
            continue
        validity_days = int(item.get("validity_days") or 15)
        expire_at = shipped_time + timedelta(days=validity_days)
        if expire_at < now:
            continue
        options.append(
            AfterSaleTypeOptionResponse(
                code=str(item["code"]),
                name=str(item["name"]),
                validity_days=validity_days,
                evidence_template=item.get("evidence_template"),
            )
        )
    return options


def resolve_after_sale_eligibility(db: Session, *, order: Order, order_item: OrderItem) -> AfterSaleEligibilityResponse:
    product = db.get(Product, order_item.product_id)
    shipped_at = ensure_utc_datetime(order.shipped_at or order.paid_at or order.created_at)
    options = get_active_after_sale_type_options(
        db,
        category_id=getattr(product, "category_id", None),
        shipped_at=shipped_at,
    )
    max_validity = max((item.validity_days for item in options), default=0)
    expire_at = shipped_at + timedelta(days=max_validity) if shipped_at and max_validity else None
    can_apply = bool(options)
    return AfterSaleEligibilityResponse(
        order_item_id=order_item.id,
        can_apply=can_apply,
        expired=not can_apply,
        expire_at=expire_at,
        available_types=options,
    )


def ensure_after_sale_type_available(db: Session, *, order: Order, order_item: OrderItem, type_code: str) -> AfterSaleType:
    eligibility = resolve_after_sale_eligibility(db, order=order, order_item=order_item)
    if not eligibility.can_apply:
        raise HTTPException(status_code=400, detail="After-sale window has expired")
    if type_code not in {item.code for item in eligibility.available_types}:
        raise HTTPException(status_code=400, detail="After-sale type is not available for this item")
    return normalize_after_sale_type_code(type_code)


def build_signed_return_snapshot(warehouse: ReturnWarehouse, *, after_sale_no: str) -> tuple[dict[str, Any], str]:
    snapshot = {
        "after_sale_no": after_sale_no,
        "warehouse_id": warehouse.id,
        "name": warehouse.name,
        "province_code": warehouse.province_code,
        "city_code": warehouse.city_code,
        "district_code": warehouse.district_code,
        "province": warehouse.province,
        "city": warehouse.city,
        "district": warehouse.district,
        "detail_address": warehouse.detail_address or warehouse.address,
        "address": warehouse.address,
        "contact": warehouse.contact,
        "phone": warehouse.phone,
    }
    token = sign_payload(snapshot, subject=f"after-sale:{after_sale_no}", expires_delta=timedelta(days=7))
    return snapshot, token


def verify_return_snapshot_token(after_sale: AfterSale, token: str) -> dict[str, Any]:
    try:
        snapshot = verify_signed_payload(token, subject=f"after-sale:{after_sale.after_sale_no}")
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Return address signature is invalid") from exc
    if snapshot.get("warehouse_id") != after_sale.return_warehouse_id:
        raise HTTPException(status_code=400, detail="Return address signature does not match warehouse")
    return snapshot


def ensure_idempotency(key: str | None, *, namespace: str) -> str:
    normalized = (key or "").strip()
    if not normalized:
        raise HTTPException(status_code=400, detail="Missing X-Idempotency-Key")
    fingerprint = sha256(f"{namespace}:{normalized}".encode("utf-8")).hexdigest()
    remembered = remember_once(f"idempotency:{fingerprint}", ttl_seconds=IDEMPOTENCY_TTL_SECONDS)
    if remembered is False:
        raise HTTPException(status_code=409, detail="Duplicated request detected")
    return normalized


def sync_flow_status(after_sale: AfterSale) -> None:
    after_sale.flow_status = FLOW_STATUS_BY_STATUS.get(after_sale.status.value if hasattr(after_sale.status, "value") else str(after_sale.status), 0)


def validate_flow_transition(current_status: int, target_status: int) -> None:
    allowed = ALLOWED_FLOW_TRANSITIONS.get(current_status, {current_status})
    if target_status not in allowed:
        raise HTTPException(status_code=409, detail=f"Illegal after-sale flow transition: {current_status} -> {target_status}")


def transition_flow_status(
    db: Session,
    *,
    after_sale: AfterSale,
    target_status: int,
    operator: str,
    action: str,
    content: str,
    detail: dict[str, Any] | None = None,
    duration_ms: float | None = None,
) -> None:
    previous = after_sale.flow_status
    validate_flow_transition(previous, target_status)
    after_sale.flow_status = target_status
    after_sale.status_version += 1
    db.add(
        AfterSaleLog(
            after_sale_id=after_sale.id,
            action=action,
            operator=operator,
            content=content,
            from_flow_status=previous,
            to_flow_status=target_status,
            duration_ms=duration_ms,
            trace_id=after_sale.trace_id,
            detail=detail,
        )
    )
    if (previous, target_status) in {(0, 1), (1, 3), (2, 3), (3, 4)}:
        publish_after_sale_event(
            db,
            after_sale,
            event="after_sale.status_changed",
            detail={
                "after_sale_id": after_sale.id,
                "after_sale_no": after_sale.after_sale_no,
                "from_flow_status": previous,
                "to_flow_status": target_status,
                "status_version": after_sale.status_version,
            },
        )


def publish_after_sale_event(db: Session | None, after_sale: AfterSale, *, event: str, detail: dict[str, Any]) -> None:
    payload = {
        "type": event,
        "customer_id": after_sale.user_id,
        "after_sale_id": after_sale.id,
        "after_sale_no": after_sale.after_sale_no,
        "detail": detail,
    }
    if db is not None:
        enqueue_after_sale_side_effect(
            db,
            {
                "type": "event",
                "channel": AFTER_SALE_EVENT_CHANNEL,
                "event": event,
                "customer_id": after_sale.user_id,
                "after_sale_id": after_sale.id,
                "after_sale_no": after_sale.after_sale_no,
                "detail": detail,
            },
        )
        return
    publish(AFTER_SALE_EVENT_CHANNEL, payload)


def create_trace_id(after_sale_no: str) -> str:
    return f"tx-{after_sale_no}-{uuid4().hex[:8]}"


def record_transaction_trace(
    db: Session,
    *,
    after_sale: AfterSale,
    branch_name: str,
    branch_status: str,
    payload: dict[str, Any] | None = None,
    rollback_log: str | None = None,
) -> None:
    trace_id = after_sale.trace_id or create_trace_id(after_sale.after_sale_no)
    after_sale.trace_id = trace_id
    enqueue_after_sale_side_effect(
        db,
        {
            "type": "trace",
            "trace_id": trace_id,
            "after_sale_id": after_sale.id,
            "branch_name": branch_name,
            "branch_status": branch_status,
            "payload": payload,
            "rollback_log": rollback_log,
        },
    )


def generate_refund_snowflake(after_sale_no: str, order_id: int) -> str:
    millis = int(time.time() * 1000)
    suffix = sha256(f"{after_sale_no}:{order_id}:{millis}".encode("utf-8")).hexdigest()[:6]
    return f"RF{millis}{suffix.upper()}"


def contains_sensitive_words(text: str | None) -> bool:
    normalized = (text or "").strip()
    return any(word in normalized for word in SENSITIVE_WORDS)


def validate_logistics_waybill(company: str, tracking_no: str) -> LogisticsValidationResponse:
    normalized_tracking_no = tracking_no.strip().upper()
    if not WAYBILL_PATTERN.fullmatch(normalized_tracking_no):
        return LogisticsValidationResponse(
            valid=False,
            company=company,
            tracking_no=normalized_tracking_no,
            message="运单号格式不正确，请核对后重新输入",
        )
    return LogisticsValidationResponse(
        valid=True,
        company=company,
        tracking_no=normalized_tracking_no,
        message="运单号格式校验通过",
    )
