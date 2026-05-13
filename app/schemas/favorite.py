from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, field_validator

from app.schemas.cart import CartSkuSpecResponse
from app.services.object_storage import normalize_public_asset_url


class FavoriteItemResponse(BaseModel):
    id: int
    customer_id: int
    product_id: int
    sku_id: int
    product_name: str
    product_slug: str
    product_status: str
    cover_image: str | None = None
    price: Decimal
    market_price: Decimal | None = None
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


class FavoriteItemCreateRequest(BaseModel):
    product_id: int
    sku_id: int


class FavoriteMoveResult(BaseModel):
    customer_id: int
    moved_count: int
    skipped_existing_count: int


class FavoriteBatchMoveRequest(BaseModel):
    customer_ids: list[int]


class FavoriteBatchMoveResponse(BaseModel):
    detail: str
    items: list[FavoriteMoveResult]
