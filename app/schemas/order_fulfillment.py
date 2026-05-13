from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.logistics import LogisticsCompanyOption
from app.schemas.order import OrderResponse


class OrderTrackingEvent(BaseModel):
    time: str
    status: str
    content: str
    location: str | None = None
    node_name: str | None = None


class OrderTrackingResponse(BaseModel):
    order_id: int
    order_no: str
    tracking_number: str
    logistics_company: LogisticsCompanyOption | None = None
    latest_status: str
    latest_status_text: str
    status_hint: str
    estimated_delivery_text: str | None = None
    signed: bool = False
    exception: bool = False
    can_confirm_receipt: bool = False
    last_sync_at: datetime
    tracks: list[OrderTrackingEvent]


class StorefrontOrderListResponse(BaseModel):
    items: list[OrderResponse]
    total: int
    page: int
    page_size: int


class OrderFulfillmentSettingItem(BaseModel):
    rule_key: str
    rule_value: str
    description: str | None = None
    enabled: bool = True


class OrderFulfillmentSettingsResponse(BaseModel):
    items: list[OrderFulfillmentSettingItem]


class OrderFulfillmentSettingsUpdateRequest(BaseModel):
    auto_confirm_days: int = Field(ge=1, le=30, description="自动确认收货天数，范围 1-30")
