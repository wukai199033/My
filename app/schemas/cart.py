from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

from app.services.object_storage import normalize_public_asset_url


class CartItemCreateRequest(BaseModel):
    product_id: int
    sku_id: int
    quantity: int = Field(ge=1)


class CartItemUpdateRequest(BaseModel):
    quantity: int = Field(ge=1)


class CartSkuSpecResponse(BaseModel):
    spec_id: int
    spec_name: str
    spec_value_id: int
    spec_value: str


class CartItemResponse(BaseModel):
    id: int
    product_id: int
    sku_id: int
    freight_template_id: int | None = None
    quantity: int
    product_name: str
    product_slug: str
    product_status: str
    cover_image: str | None = None
    price: Decimal
    market_price: Decimal | None = None
    weight: Decimal = Decimal("0")
    stock: int
    sku_code: str
    sku_image: str | None = None
    specs: list[CartSkuSpecResponse]
    created_at: datetime
    updated_at: datetime

    @field_validator("cover_image", "sku_image", mode="before")
    @classmethod
    def normalize_image_urls(cls, value: object) -> str | None:
        return normalize_public_asset_url(value if isinstance(value, str) else None)
