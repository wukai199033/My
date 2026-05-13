from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.entities import CouponGoodsScope, CouponTemplateType, ProductExchangePriceType, SeckillStatus
from app.services.object_storage import normalize_public_asset_url


def _normalize_category_name(value: object) -> str:
    if not isinstance(value, str):
        raise TypeError("name must be a string")
    normalized = value.strip()
    if not normalized:
        raise ValueError("name cannot be empty")
    return normalized


def _normalize_category_code(value: object) -> str:
    if not isinstance(value, str):
        raise TypeError("code must be a string")
    normalized = value.strip().lower()
    if not normalized:
        raise ValueError("code cannot be empty")
    return normalized


def _normalize_category_description(value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError("description must be a string")
    normalized = value.strip()
    return normalized or None


def _normalize_asset_list(value: object) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise TypeError("images must be a list")
    normalized: list[str] = []
    for item in value:
        asset_url = normalize_public_asset_url(item if isinstance(item, str) else None)
        if asset_url:
            normalized.append(asset_url)
    return normalized


class ProductCategoryBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    code: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    description: str | None = Field(default=None, max_length=500)
    parent_id: int | None = None
    sort_order: int = Field(default=0, ge=0, le=9999)

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: object) -> str:
        return _normalize_category_name(value)

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, value: object) -> str:
        return _normalize_category_code(value)

    @field_validator("description", mode="before")
    @classmethod
    def normalize_description(cls, value: object) -> str | None:
        return _normalize_category_description(value)


class ProductCategoryCreate(ProductCategoryBase):
    pass


class ProductCategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    code: str | None = Field(default=None, min_length=1, max_length=100, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    description: str | None = Field(default=None, max_length=500)
    parent_id: int | None = None
    sort_order: int | None = Field(default=None, ge=0, le=9999)

    @field_validator("name", mode="before")
    @classmethod
    def normalize_optional_name(cls, value: object) -> str | None:
        if value is None:
            return None
        return _normalize_category_name(value)

    @field_validator("code", mode="before")
    @classmethod
    def normalize_optional_code(cls, value: object) -> str | None:
        if value is None:
            return None
        return _normalize_category_code(value)

    @field_validator("description", mode="before")
    @classmethod
    def normalize_optional_description(cls, value: object) -> str | None:
        return _normalize_category_description(value)


class ProductCategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    code: str
    description: str | None = None
    parent_id: int | None = None
    sort_order: int = 0
    product_count: int | None = None
    children: list["ProductCategoryResponse"] = Field(default_factory=list)


class ProductCreate(BaseModel):
    category_id: int | None = None
    freight_template_id: int | None = None
    name: str
    slug: str
    subtitle: str | None = None
    description: str | None = None
    price: Decimal
    market_price: Decimal | None = None
    weight: Decimal = Field(default=0, ge=0)
    stock: int = Field(default=0, ge=0)
    cover_image: str | None = None
    images: list[str] = Field(default_factory=list)
    status: str = "draft"
    is_points_exchange_enabled: bool = False
    points_exchange_price_type: ProductExchangePriceType = ProductExchangePriceType.money
    points_exchange_points: int = Field(default=0, ge=0)
    points_exchange_cash_amount: Decimal = Field(default=Decimal("0"), ge=0)
    points_exchange_stock: int = Field(default=0, ge=0)
    points_exchange_user_limit: int | None = Field(default=None, ge=1)
    points_exchange_daily_limit: int | None = Field(default=None, ge=1)
    points_exchange_weekly_limit: int | None = Field(default=None, ge=1)
    points_exchange_sort_order: int = Field(default=0, ge=0, le=999999)
    points_exchange_description: str | None = Field(default=None, max_length=5000)
    points_exchange_recommend: bool = False
    points_exchange_start_at: datetime | None = None
    points_exchange_end_at: datetime | None = None
    specs: list["ProductSpecPayload"] = Field(default_factory=list)
    skus: list["ProductSkuPayload"] = Field(default_factory=list)

    @field_validator("cover_image", mode="before")
    @classmethod
    def normalize_cover_image(cls, value: object) -> str | None:
        return normalize_public_asset_url(value if isinstance(value, str) else None)

    @field_validator("images", mode="before")
    @classmethod
    def normalize_images(cls, value: object) -> list[str]:
        return _normalize_asset_list(value)


class ProductUpdate(BaseModel):
    category_id: int | None = None
    freight_template_id: int | None = None
    name: str | None = None
    slug: str | None = None
    subtitle: str | None = None
    description: str | None = None
    price: Decimal | None = None
    market_price: Decimal | None = None
    weight: Decimal | None = Field(default=None, ge=0)
    stock: int | None = Field(default=None, ge=0)
    cover_image: str | None = None
    images: list[str] | None = None
    status: str | None = None
    is_points_exchange_enabled: bool | None = None
    points_exchange_price_type: ProductExchangePriceType | None = None
    points_exchange_points: int | None = Field(default=None, ge=0)
    points_exchange_cash_amount: Decimal | None = Field(default=None, ge=0)
    points_exchange_stock: int | None = Field(default=None, ge=0)
    points_exchange_user_limit: int | None = Field(default=None, ge=1)
    points_exchange_daily_limit: int | None = Field(default=None, ge=1)
    points_exchange_weekly_limit: int | None = Field(default=None, ge=1)
    points_exchange_sort_order: int | None = Field(default=None, ge=0, le=999999)
    points_exchange_description: str | None = Field(default=None, max_length=5000)
    points_exchange_recommend: bool | None = None
    points_exchange_start_at: datetime | None = None
    points_exchange_end_at: datetime | None = None
    specs: list["ProductSpecPayload"] | None = None
    skus: list["ProductSkuPayload"] | None = None

    @field_validator("cover_image", mode="before")
    @classmethod
    def normalize_optional_cover_image(cls, value: object) -> str | None:
        return normalize_public_asset_url(value if isinstance(value, str) else None)

    @field_validator("images", mode="before")
    @classmethod
    def normalize_optional_images(cls, value: object) -> list[str] | None:
        if value is None:
            return None
        return _normalize_asset_list(value)


class ProductSkuSpecOptionResponse(BaseModel):
    spec_id: int
    spec_name: str
    spec_value_id: int
    spec_value: str


class ProductSkuSpecSelectionPayload(BaseModel):
    spec_name: str = Field(min_length=1, max_length=100)
    spec_value: str = Field(min_length=1, max_length=100)


class ProductSpecValuePayload(BaseModel):
    id: int | None = None
    value: str = Field(min_length=1, max_length=100)
    sort_order: int = 0


class ProductSpecPayload(BaseModel):
    id: int | None = None
    name: str = Field(min_length=1, max_length=100)
    sort_order: int = 0
    values: list[ProductSpecValuePayload] = Field(default_factory=list)


class ProductSkuPayload(BaseModel):
    id: int | None = None
    sku_code: str | None = Field(default=None, max_length=100)
    title: str | None = Field(default=None, max_length=255)
    price: Decimal = Field(ge=0)
    market_price: Decimal | None = Field(default=None, ge=0)
    stock: int = Field(default=0, ge=0)
    image: str | None = None
    spec_value_ids: list[int] = Field(default_factory=list)
    specs: list[ProductSkuSpecSelectionPayload] = Field(default_factory=list)

    @field_validator("image", mode="before")
    @classmethod
    def normalize_image(cls, value: object) -> str | None:
        return normalize_public_asset_url(value if isinstance(value, str) else None)


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    category_id: int | None = None
    freight_template_id: int | None = None
    name: str
    slug: str
    subtitle: str | None = None
    description: str | None = None
    price: Decimal
    market_price: Decimal | None = None
    weight: Decimal = Decimal("0")
    stock: int
    sales_count: int
    cover_image: str | None = None
    images: list[str] | None = None
    status: str
    is_points_exchange_enabled: bool = False
    points_exchange_price_type: ProductExchangePriceType = ProductExchangePriceType.money
    points_exchange_points: int = 0
    points_exchange_cash_amount: Decimal = Decimal("0")
    points_exchange_stock: int = 0
    points_exchange_sold_count: int = 0
    points_exchange_user_limit: int | None = None
    points_exchange_daily_limit: int | None = None
    points_exchange_weekly_limit: int | None = None
    points_exchange_sort_order: int = 0
    points_exchange_description: str | None = None
    points_exchange_recommend: bool = False
    points_exchange_start_at: datetime | None = None
    points_exchange_end_at: datetime | None = None
    sku_count: int = 0
    average_rating: Decimal = Decimal("0.0")
    total_reviews: int = 0
    promotion_preview: "ProductPromotionPreview | None" = None
    seckill_preview: "ProductSeckillPreview | None" = None

    @field_validator("cover_image", mode="before")
    @classmethod
    def normalize_response_cover_image(cls, value: object) -> str | None:
        return normalize_public_asset_url(value if isinstance(value, str) else None)

    @field_validator("images", mode="before")
    @classmethod
    def normalize_response_images(cls, value: object) -> list[str] | None:
        if value is None:
            return None
        return _normalize_asset_list(value)


class ProductPromotionPreview(BaseModel):
    template_id: int
    template_name: str
    goods_scope: CouponGoodsScope
    template_type: CouponTemplateType
    value: Decimal
    min_order_amount: Decimal
    badge_text: str
    discount_label: str
    discounted_price: Decimal


class ProductSeckillPreview(BaseModel):
    activity_id: int
    status: SeckillStatus
    label: str
    seckill_price: Decimal
    original_price: Decimal
    start_time: datetime
    end_time: datetime


class ProductSpecValueResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    value: str
    sort_order: int


class ProductSpecResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    sort_order: int
    values: list[ProductSpecValueResponse]


class ProductSkuResponse(BaseModel):
    id: int
    product_id: int
    sku_code: str
    title: str | None = None
    price: Decimal
    market_price: Decimal | None = None
    stock: int
    image: str | None = None
    is_default: bool = False
    spec_value_ids: list[int] = Field(default_factory=list)
    specs: list[ProductSkuSpecOptionResponse] = Field(default_factory=list)

    @field_validator("image", mode="before")
    @classmethod
    def normalize_response_image(cls, value: object) -> str | None:
        return normalize_public_asset_url(value if isinstance(value, str) else None)


class ProductDetailResponse(ProductResponse):
    specs: list[ProductSpecResponse] = Field(default_factory=list)
    skus: list[ProductSkuResponse] = Field(default_factory=list)


class StockAdjustRequest(BaseModel):
    delta: int
    reason: str | None = None


class UploadPlaceholderResponse(BaseModel):
    object_key: str
    upload_url: str
    public_url: str


ProductCreate.model_rebuild()
ProductUpdate.model_rebuild()
ProductCategoryResponse.model_rebuild()
