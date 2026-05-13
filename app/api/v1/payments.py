from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import json

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_permission
from app.models.entities import OrderStatus, Payment, PaymentChannel, PaymentStatus, User
from app.schemas.payment import PaymentQueryResponse, PaymentResponse
from app.services.payment_gateways import _load_payment_runtime_config, get_payment_gateway
from app.services.points import award_order_points

router = APIRouter(prefix="/payments", tags=["payments"])
callback_router = APIRouter(prefix="/payment", tags=["payment-callbacks"])
SUCCESS_CALLBACK_STATUS: dict[PaymentChannel, set[str]] = {
    PaymentChannel.wechat_pay: {"SUCCESS"},
    PaymentChannel.alipay: {"TRADE_SUCCESS", "TRADE_FINISHED"},
}


def _normalize_status(value: object) -> str:
    return str(value or "").strip().upper()


def _validate_callback_result(
    channel: PaymentChannel,
    payment: Payment,
    result: dict[str, object],
    *,
    runtime_config_app_id: str | None,
    runtime_config_merchant_id: str,
) -> None:
    status = _normalize_status(result.get("status"))
    if status not in SUCCESS_CALLBACK_STATUS.get(channel, set()):
        raise HTTPException(status_code=400, detail="Unsupported callback payment status")

    raw_amount = result.get("amount")
    if raw_amount not in (None, ""):
        try:
            callback_amount = Decimal(str(raw_amount))
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail="Invalid callback amount") from exc
        payment_amount = Decimal(str(payment.amount))
        if callback_amount != payment_amount:
            raise HTTPException(status_code=400, detail="Callback amount mismatch")

    callback_app_id = str(result.get("app_id") or "").strip()
    if callback_app_id and runtime_config_app_id and callback_app_id != runtime_config_app_id:
        raise HTTPException(status_code=400, detail="Callback app mismatch")

    callback_merchant_id = str(result.get("merchant_id") or "").strip()
    if channel == PaymentChannel.wechat_pay and callback_merchant_id and callback_merchant_id != runtime_config_merchant_id:
        raise HTTPException(status_code=400, detail="Callback merchant mismatch")


@router.get("/{payment_id}", response_model=PaymentResponse, summary="Get payment details")
def get_payment(
    payment_id: int,
    _: User = Depends(require_permission("payment:read")),
    db: Session = Depends(get_db),
) -> Payment:
    payment = db.get(Payment, payment_id)
    if payment is None:
        raise HTTPException(status_code=404, detail="Payment not found")
    return payment


@router.post("/{payment_id}/query", response_model=PaymentQueryResponse, summary="Query remote payment state")
def query_payment(
    payment_id: int,
    _: User = Depends(require_permission("payment:read")),
    db: Session = Depends(get_db),
) -> PaymentQueryResponse:
    payment = db.get(Payment, payment_id)
    if payment is None:
        raise HTTPException(status_code=404, detail="Payment not found")

    gateway = get_payment_gateway(payment.channel, db)
    remote = gateway.query_order(payment)
    return PaymentQueryResponse(
        payment_id=payment.id,
        remote_status=str(remote.get("status")),
        detail=str(remote.get("detail")),
    )


@callback_router.post("/callback/{channel}", summary="Universal payment callback entry")
async def payment_callback(
    channel: PaymentChannel,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    raw_body = await request.body()
    content_type = request.headers.get("content-type", "")
    if content_type.startswith("application/json"):
        payload = json.loads(raw_body.decode("utf-8") or "{}")
    elif "application/x-www-form-urlencoded" in content_type or "multipart/form-data" in content_type:
        form = await request.form()
        payload = dict(form)
    else:
        payload = {}
    gateway = get_payment_gateway(channel, db)
    runtime_config = _load_payment_runtime_config(channel, db)
    try:
        result = gateway.handle_callback(payload, dict(request.headers), raw_body)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if not result.get("verified"):
        raise HTTPException(status_code=400, detail=result.get("detail", "Invalid callback"))
    if result.get("replayed"):
        return {"detail": "callback replay ignored"}

    out_trade_no = result.get("out_trade_no") or payload.get("out_trade_no")
    transaction_id = result.get("transaction_id")
    payment = None
    if out_trade_no:
        payment = db.query(Payment).filter(Payment.transaction_id == out_trade_no).first()
    if payment is None and transaction_id:
        payment = db.query(Payment).filter(Payment.transaction_id == transaction_id).first()
    if payment is None:
        raise HTTPException(status_code=404, detail="Payment record not found for callback")
    if payment.status == PaymentStatus.success:
        return {"detail": "callback processed"}

    _validate_callback_result(
        channel,
        payment,
        result,
        runtime_config_app_id=runtime_config.app_id,
        runtime_config_merchant_id=runtime_config.merchant_id,
    )

    payment.transaction_id = payment.transaction_id or out_trade_no
    payment.status = PaymentStatus.success
    payment.paid_at = datetime.now(timezone.utc)
    payment.callback_payload = result
    payment.order.status = OrderStatus.paid
    payment.order.payment_status = PaymentStatus.success
    payment.order.paid_at = payment.paid_at
    award_order_points(db, payment.order)
    db.commit()
    return {"detail": "callback processed"}
