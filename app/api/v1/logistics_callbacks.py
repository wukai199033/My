from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_permission
from app.models.entities import AfterSale, Order, ShippingStatus, User
from app.services.after_sales import apply_tracking_result, get_after_sale_or_404
from app.services.logistics_tracking import parse_tracking_callback
from app.services.order_realtime import build_order_event_payload, dispatch_order_event


callback_router = APIRouter(prefix="/logistics", tags=["logistics-callbacks"])
admin_router = APIRouter(prefix="/admin/logistics", tags=["admin-logistics"])


def _normalize_tracking_value(value: str | None) -> str:
    return str(value or "").strip().upper()


@callback_router.post("/callbacks/tracking", summary="物流轨迹回调入口")
async def receive_tracking_callback(
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    raw_body = await request.body()
    content_type = request.headers.get("content-type", "")
    if content_type.startswith("application/json"):
        payload = json.loads(raw_body.decode("utf-8") or "{}")
    else:
        form = await request.form()
        payload = dict(form)
    result = parse_tracking_callback(payload, dict(request.headers), raw_body)

    updated = False
    target_tracking_no = _normalize_tracking_value(result.tracking_no or payload.get("tracking_no") or payload.get("LogisticCode"))
    target_company_code = _normalize_tracking_value(result.company_code or payload.get("company_code") or payload.get("ShipperCode"))
    after_sales = db.scalars(select(AfterSale).where(AfterSale.return_tracking_no.is_not(None))).all()
    for item in after_sales:
        if _normalize_tracking_value(item.return_tracking_no) != target_tracking_no:
            continue
        if target_company_code and _normalize_tracking_value(item.return_logistics_company) not in {"", target_company_code}:
            continue
        apply_tracking_result(db, after_sale=get_after_sale_or_404(db, item.id), tracking=result, operator="logistics-callback")
        updated = True

    orders = db.scalars(
        select(Order).where(
            Order.tracking_number == result.tracking_no,
        )
    ).all()
    for order in orders:
        if result.signed:
            order.shipping_status = ShippingStatus.received
            updated = True

    if updated:
        db.commit()
        for order in orders:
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
                        "signed": result.signed,
                        "latest_status": result.latest_status,
                    },
                ),
            )
    return {"detail": "tracking callback processed"}


@admin_router.post("/trackings/sync", summary="手动同步物流轨迹")
def sync_tracking_manually(
    tracking_no: str,
    company_code: str,
    _: User = Depends(require_permission("logistics:update")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    del db
    if not tracking_no or not company_code:
        raise HTTPException(status_code=400, detail="tracking_no and company_code are required")
    return {"detail": "请使用售后或订单详情触发同步，当前接口已预留"}
