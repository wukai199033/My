from __future__ import annotations

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas.member_level import MemberLevelOption
from app.services.object_storage import normalize_public_asset_url


class CustomerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100, description="客户名称")
    email: EmailStr | None = Field(default=None, description="客户邮箱")
    phone: str | None = Field(default=None, max_length=30, description="客户手机号")
    tags: list[str] = Field(default_factory=list)
    avatar_url: str | None = Field(default=None, max_length=500)
    member_level_id: int | None = None

    @field_validator("avatar_url", mode="before")
    @classmethod
    def normalize_avatar_url(cls, value: object) -> str | None:
        return normalize_public_asset_url(value if isinstance(value, str) else None)


class CustomerUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100, description="客户名称")
    email: EmailStr | None = Field(default=None, description="客户邮箱")
    phone: str | None = Field(default=None, max_length=30, description="客户手机号")
    tags: list[str] | None = Field(default=None, description="客户标签")
    avatar_url: str | None = Field(default=None, max_length=500)
    member_level_id: int | None = None

    @field_validator("avatar_url", mode="before")
    @classmethod
    def normalize_optional_avatar_url(cls, value: object) -> str | None:
        return normalize_public_asset_url(value if isinstance(value, str) else None)


class CustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr | None = None
    phone: str | None = None
    tags: list[str] | None = None
    points: int = Field(default=0, description="客户当前可用积分")
    avatar_url: str | None = None
    member_level_id: int | None = None
    member_level: MemberLevelOption | None = None

    @field_validator("avatar_url", mode="before")
    @classmethod
    def normalize_response_avatar_url(cls, value: object) -> str | None:
        return normalize_public_asset_url(value if isinstance(value, str) else None)
