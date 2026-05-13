from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_admin_user
from app.models.entities import User
from app.schemas.order_fulfillment import (
    OrderFulfillmentSettingsResponse,
    OrderFulfillmentSettingsUpdateRequest,
)
from app.services.order_fulfillment import list_order_fulfillment_settings, update_order_fulfillment_settings

router = APIRouter(prefix="/settings/order-fulfillment", tags=["order-fulfillment-settings"])


@router.get("", response_model=OrderFulfillmentSettingsResponse, summary="获取订单履约设置")
def get_order_fulfillment_settings(
    _: User = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> OrderFulfillmentSettingsResponse:
    return OrderFulfillmentSettingsResponse(items=list_order_fulfillment_settings(db))


@router.put("", response_model=OrderFulfillmentSettingsResponse, summary="更新订单履约设置")
def put_order_fulfillment_settings(
    payload: OrderFulfillmentSettingsUpdateRequest,
    _: User = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> OrderFulfillmentSettingsResponse:
    return OrderFulfillmentSettingsResponse(
        items=update_order_fulfillment_settings(db, auto_confirm_days=payload.auto_confirm_days)
    )
