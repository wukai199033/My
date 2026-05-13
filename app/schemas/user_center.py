from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas.member_level import MemberLevelOption
from app.services.object_storage import normalize_public_asset_url


class ApiEnvelope(BaseModel):
    code: int = 0
    message: str = "ok"


class UserCouponCountData(BaseModel):
    available_coupon_count: int = 0


class UserCouponCountResponse(ApiEnvelope):
    data: UserCouponCountData


class UserProfileData(BaseModel):
    user_id: int
    customer_id: int
    username: str
    email: EmailStr
    phone: str | None = None
    avatar_url: str | None = None
    level: MemberLevelOption | None = None
    coupon_count: int = 0
    available_coupon_count: int = 0
    order_count: int = 0

    @field_validator("avatar_url", mode="before")
    @classmethod
    def normalize_avatar_url(cls, value: object) -> str | None:
        return normalize_public_asset_url(value if isinstance(value, str) else None)


class UserProfileResponse(ApiEnvelope):
    data: UserProfileData


class UserProfileUpdateRequest(BaseModel):
    username: str | None = Field(default=None, min_length=2, max_length=20)
    phone: str | None = Field(default=None, min_length=11, max_length=11, pattern=r"^\d{11}$")


class AvatarUploadData(BaseModel):
    avatar_url: str

    @field_validator("avatar_url", mode="before")
    @classmethod
    def normalize_avatar_url(cls, value: object) -> str:
        normalized = normalize_public_asset_url(value if isinstance(value, str) else None)
        if normalized is None:
            raise ValueError("avatar_url is required")
        return normalized


class AvatarUploadResponse(ApiEnvelope):
    data: AvatarUploadData


class UserAddressBase(BaseModel):
    contact: str = Field(min_length=2, max_length=100)
    phone: str = Field(min_length=11, max_length=11, pattern=r"^\d{11}$")
    province_code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
    city_code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
    district_code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
    province: str | None = Field(default=None, min_length=1, max_length=50)
    city: str | None = Field(default=None, min_length=1, max_length=50)
    district: str | None = Field(default=None, min_length=1, max_length=50)
    detail: str = Field(min_length=5, max_length=255)
    is_default: bool = False


class UserAddressCreate(UserAddressBase):
    pass


class UserAddressUpdate(BaseModel):
    contact: str | None = Field(default=None, min_length=2, max_length=100)
    phone: str | None = Field(default=None, min_length=11, max_length=11, pattern=r"^\d{11}$")
    province_code: str | None = Field(default=None, min_length=6, max_length=6, pattern=r"^\d{6}$")
    city_code: str | None = Field(default=None, min_length=6, max_length=6, pattern=r"^\d{6}$")
    district_code: str | None = Field(default=None, min_length=6, max_length=6, pattern=r"^\d{6}$")
    province: str | None = Field(default=None, min_length=1, max_length=50)
    city: str | None = Field(default=None, min_length=1, max_length=50)
    district: str | None = Field(default=None, min_length=1, max_length=50)
    detail: str | None = Field(default=None, min_length=5, max_length=255)
    is_default: bool | None = None


class UserAddressResponse(UserAddressBase):
    model_config = ConfigDict(from_attributes=True)

    province_code: str | None = None
    city_code: str | None = None
    district_code: str | None = None
    province: str | None = None
    city: str | None = None
    district: str | None = None
    id: int
    customer_id: int
    created_at: datetime
    updated_at: datetime


class UserAddressListResponse(ApiEnvelope):
    data: list[UserAddressResponse]


class UserAddressSingleResponse(ApiEnvelope):
    data: UserAddressResponse


class UserAddressDefaultResponse(ApiEnvelope):
    data: UserAddressResponse | None
