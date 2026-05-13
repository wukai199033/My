from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

from app.services.object_storage import normalize_public_asset_url


class CartOrderQuery(BaseModel):
    customer_id: int | None = None
    keyword: str | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)


class CartOrderItemSpecResponse(BaseModel):
    spec_id: int
    spec_name: str
    spec_value_id: int
    spec_value: str


class CartOrderItemResponse(BaseModel):
    id: int
    product_id: int
    sku_id: int
    quantity: int
    product_name: str
    product_slug: str
    product_status: str
    cover_image: str | None = None
    unit_price: Decimal
    market_price: Decimal | None = None
    subtotal: Decimal
    stock: int
    sku_code: str
    sku_image: str | None = None
    specs: list[CartOrderItemSpecResponse]
    created_at: datetime
    updated_at: datetime

    @field_validator("cover_image", "sku_image", mode="before")
    @classmethod
    def normalize_image_urls(cls, value: object) -> str | None:
        return normalize_public_asset_url(value if isinstance(value, str) else None)


class CartOrderUserSnapshot(BaseModel):
    customer_id: int
    customer_name: str
    email: str | None = None
    phone: str | None = None


class CartOrderResponse(BaseModel):
    customer_id: int
    status: str = "cart"
    created_at: datetime
    updated_at: datetime
    total_quantity: int
    total_amount: Decimal
    user: CartOrderUserSnapshot
    items: list[CartOrderItemResponse]


class CartOrderBatchDeleteRequest(BaseModel):
    customer_ids: list[int] = Field(min_length=1)


class CartOrderCheckoutItem(BaseModel):
    customer_id: int
    address_id: int | None = None
    user_coupon_id: int | None = None
    remark: str | None = None


class CartOrderBatchCheckoutRequest(BaseModel):
    items: list[CartOrderCheckoutItem] = Field(min_length=1)


class CartOrderBatchCheckoutResult(BaseModel):
    customer_id: int
    order_id: int
    order_no: str
    payable_amount: Decimal


class CartOrderBatchCheckoutResponse(BaseModel):
    detail: str
    items: list[CartOrderBatchCheckoutResult]
