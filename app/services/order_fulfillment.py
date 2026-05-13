from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.entities import AfterSale, AfterSaleStatus, Order, OrderStatus, PointsRule, ShippingStatus, User
from app.schemas.order_fulfillment import OrderFulfillmentSettingItem
from app.services.audit_logs import write_audit_log
from app.services.logistics_tracking import LogisticsTrackingResult, query_tracking
from app.services.order_realtime import build_order_event_payload, dispatch_order_event

AUTO_CONFIRM_DAYS_RULE_KEY = "order_auto_confirm_days"
DEFAULT_AUTO_CONFIRM_DAYS = 7
DEFAULT_AUTO_CONFIRM_DESCRIPTION = "订单自动确认收货天数"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _normalize_days(value: str | int | None) -> int:
    try:
        parsed = int(value or DEFAULT_AUTO_CONFIRM_DAYS)
    except (TypeError, ValueError):
        parsed = DEFAULT_AUTO_CONFIRM_DAYS
    return min(max(parsed, 1), 30)


def ensure_order_fulfillment_rules(db: Session) -> dict[str, PointsRule]:
    rules = {rule.rule_key: rule for rule in db.scalars(select(PointsRule)).all()}
    if AUTO_CONFIRM_DAYS_RULE_KEY not in rules:
        rule = PointsRule(
            rule_key=AUTO_CONFIRM_DAYS_RULE_KEY,
            rule_value=str(DEFAULT_AUTO_CONFIRM_DAYS),
            description=DEFAULT_AUTO_CONFIRM_DESCRIPTION,
            enabled=True,
        )
        db.add(rule)
        db.flush()
        rules[AUTO_CONFIRM_DAYS_RULE_KEY] = rule
    return rules


def list_order_fulfillment_settings(db: Session) -> list[OrderFulfillmentSettingItem]:
    rules = ensure_order_fulfillment_rules(db)
    rule = rules[AUTO_CONFIRM_DAYS_RULE_KEY]
    return [
        OrderFulfillmentSettingItem(
            rule_key=rule.rule_key,
            rule_value=str(_normalize_days(rule.rule_value)),
            description=rule.description,
            enabled=rule.enabled,
        )
    ]


def update_order_fulfillment_settings(db: Session, *, auto_confirm_days: int) -> list[OrderFulfillmentSettingItem]:
    rules = ensure_order_fulfillment_rules(db)
    rule = rules[AUTO_CONFIRM_DAYS_RULE_KEY]
    rule.rule_value = str(_normalize_days(auto_confirm_days))
    rule.description = DEFAULT_AUTO_CONFIRM_DESCRIPTION
    rule.enabled = True
    db.commit()
    return list_order_fulfillment_settings(db)


def get_order_auto_confirm_days(db: Session) -> int:
    rules = ensure_order_fulfillment_rules(db)
    return _normalize_days(rules[AUTO_CONFIRM_DAYS_RULE_KEY].rule_value)


def _mask_device_info(request: Request | None) -> str | None:
    if request is None:
        return None
    return request.headers.get("user-agent")


def confirm_order_receipt(
    db: Session,
    *,
    order_id: int,
    customer_id: int,
    actor: User | None,
    request: Request | None = None,
    reason: str = "用户确认收货",
) -> Order:
    order = db.scalar(
        select(Order)
        .where(Order.id == order_id, Order.customer_id == customer_id)
        .with_for_update()
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status == OrderStatus.completed:
        return order
    if order.payment_status.value != "success":
        raise HTTPException(status_code=400, detail="Only paid orders can be confirmed as received")
    if order.status not in {OrderStatus.paid, OrderStatus.shipped}:
        raise HTTPException(status_code=400, detail="Current order cannot confirm receipt")

    order.status = OrderStatus.completed
    order.shipping_status = ShippingStatus.received
    write_audit_log(
        db,
        actor=actor,
        action="order.confirm_receipt",
        target_type="order",
        target_id=order.id,
        request=request,
        reason=reason,
        detail={
            "order_id": order.id,
            "order_no": order.order_no,
            "customer_id": order.customer_id,
            "user_id": order.user_id,
            "ip_address": request.client.host if request and request.client else None,
            "device_info": _mask_device_info(request),
        },
    )
    db.commit()
    db.refresh(order)
    return order


def _tracking_status_text(status: str, signed: bool, exception: bool) -> str:
    if signed:
        return "已签收"
    if exception:
        return "物流异常"
    return {
        "picked_up": "已揽收",
        "in_transit": "运输中",
        "delivering": "派送中",
        "signed": "已签收",
        "exception": "物流异常",
    }.get(status, "运输中")


def _tracking_hint(order: Order, tracking: LogisticsTrackingResult) -> str:
    if order.status == OrderStatus.paid:
        return "商家正在备货中"
    if order.status == OrderStatus.completed:
        return "订单已完成，感谢您的耐心等待"
    if tracking.signed:
        return "商品已签收，请确认收货"
    if tracking.exception:
        return "物流信息更新中，请稍后查看"
    return "商品已发出，请注意查收"


def sync_order_tracking(db: Session, order: Order, *, force_refresh: bool = False) -> LogisticsTrackingResult:
    if order.logistics_company is None or not order.logistics_company.code or not order.tracking_number:
        raise HTTPException(status_code=400, detail="当前订单暂无物流信息")
    tracking = query_tracking(order.logistics_company.code, order.tracking_number, force_refresh=force_refresh)
    if tracking.signed:
        order.shipping_status = ShippingStatus.received
        db.commit()
        db.refresh(order)
        dispatch_order_event(
            order.customer_id,
            build_order_event_payload(
                event="order.tracking_updated",
                order_id=order.id,
                order_no=order.order_no,
                customer_id=order.customer_id,
                detail={
                    "tracking_number": order.tracking_number,
                    "shipping_status": order.shipping_status.value,
                    "status": order.status.value,
                    "signed": tracking.signed,
                },
            ),
        )
    return tracking


def serialize_tracking_payload(order: Order, tracking: LogisticsTrackingResult) -> dict:
    latest_status_text = _tracking_status_text(tracking.latest_status, tracking.signed, tracking.exception)
    can_confirm_receipt = order.payment_status.value == "success" and order.status == OrderStatus.shipped
    return {
        "order_id": order.id,
        "order_no": order.order_no,
        "tracking_number": order.tracking_number or "",
        "logistics_company": order.logistics_company,
        "latest_status": tracking.latest_status,
        "latest_status_text": latest_status_text,
        "status_hint": _tracking_hint(order, tracking),
        "estimated_delivery_text": tracking.estimated_delivery_text,
        "signed": tracking.signed,
        "exception": tracking.exception,
        "can_confirm_receipt": can_confirm_receipt,
        "last_sync_at": _utcnow(),
        "tracks": tracking.tracks,
    }


def auto_confirm_shipped_orders(db: Session) -> int:
    days = get_order_auto_confirm_days(db)
    threshold = _utcnow() - timedelta(days=days)
    stmt = (
        select(Order)
        .where(
            Order.status == OrderStatus.shipped,
            Order.payment_status == "success",
            Order.shipped_at.is_not(None),
            Order.shipped_at <= threshold,
        )
        .order_by(Order.id.asc())
    )
    confirmed = 0
    for order in db.scalars(stmt).all():
        active_after_sale = db.scalar(
            select(func.count(AfterSale.id)).where(
                AfterSale.order_id == order.id,
                AfterSale.status.not_in(
                    [
                        AfterSaleStatus.finished,
                        AfterSaleStatus.closed,
                        AfterSaleStatus.rejected,
                    ]
                ),
            )
        )
        if active_after_sale:
            continue
        order.status = OrderStatus.completed
        order.shipping_status = ShippingStatus.received
        write_audit_log(
            db,
            actor=None,
            action="order.auto_confirm_receipt",
            target_type="order",
            target_id=order.id,
            reason="系统自动确认收货",
            detail={
                "order_id": order.id,
                "order_no": order.order_no,
                "customer_id": order.customer_id,
                "user_id": order.user_id,
                "auto_confirm_days": days,
            },
        )
        confirmed += 1
    db.commit()
    return confirmed
