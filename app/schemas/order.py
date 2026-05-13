from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, IPvAnyAddress, field_validator

from app.models.entities import OrderBusinessType, PaymentChannel
from app.schemas.logistics import LogisticsCompanyOption, ShipAddressOption
from app.services.object_storage import normalize_public_asset_url


class OrderItemCreate(BaseModel):
    product_id: int
    sku_id: int | None = None
    quantity: int = Field(ge=1)


class OrderCreateRequest(BaseModel):
    customer_id: int
    promotion_id: int | None = None
    user_coupon_id: int | None = None
    seckill_id: int | None = None
    remark: str | None = None
    items: list[OrderItemCreate]


class OrderItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    product_id: int
    sku_id: int | None = None
    product_name: str
    sku_code: str | None = None
    sku_image: str | None = None
    sku_specs: list[dict] | None = None
    unit_price: Decimal
    quantity: int
    subtotal: Decimal

    @field_validator("sku_image", mode="before")
    @classmethod
    def normalize_sku_image(cls, value: object) -> str | None:
        return normalize_public_asset_url(value if isinstance(value, str) else None)


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    order_no: str
    customer_id: int
    customer_name: str | None = None
    customer_account: str | None = None
    user_id: int | None = None
    promotion_id: int | None = None
    user_coupon_id: int | None = None
    seckill_id: int | None = None
    logistics_company_id: int | None = None
    ship_address_id: int | None = None
    user_address_id: int | None = None
    business_type: OrderBusinessType = OrderBusinessType.normal
    status: str
    payment_status: str
    shipping_status: str
    total_amount: Decimal
    freight_amount: Decimal
    discount_amount: Decimal
    payable_amount: Decimal
    points_amount: int = 0
    cash_amount: Decimal = Decimal("0")
    remark: str | None = None
    tracking_number: str | None = None
    is_waybill_printed: bool = False
    delivery_contact: str | None = None
    delivery_phone: str | None = None
    delivery_province: str | None = None
    delivery_city: str | None = None
    delivery_district: str | None = None
    delivery_detail: str | None = None
    paid_at: datetime | None = None
    shipped_at: datetime | None = None
    waybill_printed_at: datetime | None = None
    refunded_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    logistics_company: LogisticsCompanyOption | None = None
    ship_address: ShipAddressOption | None = None
    items: list[OrderItemResponse]


class OrderListResponse(BaseModel):
    items: list[OrderResponse]
    total: int
    page: int
    page_size: int


class PayOrderRequest(BaseModel):
    channel: PaymentChannel
    client_ip: IPvAnyAddress | None = None


class PayOrderResponse(BaseModel):
    payment_id: int
    channel: PaymentChannel
    credential: dict


class ShipOrderRequest(BaseModel):
    logistics_company_id: int = Field(description="物流公司 ID")
    ship_address_id: int = Field(description="发货地址 ID")
    tracking_number: str = Field(min_length=1, max_length=128, description="物流运单号")


class RefundOrderRequest(BaseModel):
    reason: str | None = None
    amount: Decimal | None = Field(default=None, gt=0)


class ExchangeOrderStatusUpdateRequest(BaseModel):
    status: str = Field(pattern="^(pending|paid|shipped|completed|closed)$")


class ExchangeOrderAdminUpdateRequest(BaseModel):
    remark: str | None = Field(default=None, max_length=2000)
    delivery_contact: str | None = Field(default=None, max_length=100)
    delivery_phone: str | None = Field(default=None, max_length=30)
    delivery_province: str | None = Field(default=None, max_length=50)
    delivery_city: str | None = Field(default=None, max_length=50)
    delivery_district: str | None = Field(default=None, max_length=50)
    delivery_detail: str | None = Field(default=None, max_length=255)
