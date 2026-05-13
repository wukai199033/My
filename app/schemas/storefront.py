from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field

from app.schemas.member_level import MemberLevelOption
from app.services.object_storage import normalize_public_asset_url

from app.schemas.order import OrderItemCreate


class StorefrontProfileResponse(BaseModel):
    user_id: int
    customer_id: int
    username: str
    email: EmailStr
    phone: str | None = None
    avatar_url: str | None = None
    level: MemberLevelOption | None = None
    points: int = 0
    coupon_count: int = 0
    available_coupon_count: int = 0
    order_count: int = 0


class StorefrontProfileUpdate(BaseModel):
    username: str | None = Field(default=None, min_length=2, max_length=50)
    phone: str | None = Field(default=None, min_length=6, max_length=30)
    avatar_url: str | None = Field(default=None, max_length=500)


class StorefrontOrderCreateRequest(BaseModel):
    promotion_id: int | None = None
    user_coupon_id: int | None = None
    seckill_id: int | None = None
    address_id: int | None = None
    remark: str | None = None
    items: list[OrderItemCreate]
