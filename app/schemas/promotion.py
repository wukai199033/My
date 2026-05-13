from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class PromotionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    code: str = Field(min_length=1, max_length=100)
    description: str | None = None
    discount_type: str = Field(default="fixed", description="fixed | percentage")
    discount_value: Decimal = Field(ge=0)
    is_active: bool = True


class PromotionUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    discount_type: str | None = Field(default=None, description="fixed | percentage")
    discount_value: Decimal | None = Field(default=None, ge=0)
    is_active: bool | None = None


class PromotionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str
    description: str | None = None
    discount_type: str
    discount_value: Decimal
    is_active: bool
