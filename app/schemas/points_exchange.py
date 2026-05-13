from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class PointsExchangeSettingsUpdate(BaseModel):
    enabled: bool = False
    rules_text: str | None = Field(default=None, max_length=5000)


class PointsExchangeSettingsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    enabled: bool = False
    rules_text: str | None = None
    updated_at: datetime | None = None


class PointsExchangeOrderCreateRequest(BaseModel):
    product_id: int
    sku_id: int | None = None
    quantity: int = Field(default=1, ge=1, le=99)
    address_id: int
    remark: str | None = Field(default=None, max_length=2000)


class PointsExchangeUserDistributionBucket(BaseModel):
    label: str
    min_points: int
    max_points: int | None = None
    user_count: int
    percentage: float


class PointsExchangeProductStatistic(BaseModel):
    product_id: int
    product_name: str
    exchange_points_total: int
    order_count: int
    quantity: int
    payable_amount: Decimal


class PointsExchangeDashboardResponse(BaseModel):
    issued_points_total: int
    exchanged_points_total: int
    exchange_order_count: int
    exchange_success_count: int
    exchange_conversion_rate: float
    user_distribution: list[PointsExchangeUserDistributionBucket]
    top_products: list[PointsExchangeProductStatistic]
