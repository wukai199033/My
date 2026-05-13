from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.entities import CouponGoodsScope, CouponTemplateType, SeckillStatus, UserCouponStatus


class CouponTemplateBase(BaseModel):
    name: str = Field(min_length=1, max_length=255, description="券名称")
    type: CouponTemplateType = Field(description="优惠券类型: discount 满减, rate 折扣, fixed 直减")
    value: Decimal = Field(description="面额或折扣值")
    min_order_amount: Decimal = Field(default=Decimal("0"), ge=0, description="使用门槛金额, 0 表示无门槛")
    valid_days: int = Field(ge=1, description="有效天数")
    total_quantity: int = Field(default=0, ge=0, description="总发行量, 0 表示不限量")
    per_user_limit: int = Field(default=1, ge=1, description="每人限领数量")
    goods_scope: CouponGoodsScope = Field(default=CouponGoodsScope.all, description="适用商品范围")
    scope_detail: dict[str, Any] | None = Field(default=None, description="适用范围详情, 存储分类或商品 ID 列表")
    description: str | None = Field(default=None, description="使用说明")
    enabled: bool = Field(default=True, description="是否启用")

    @model_validator(mode="after")
    def validate_coupon_template(self) -> "CouponTemplateBase":
        if self.type == CouponTemplateType.rate:
            if self.value <= 0 or self.value >= 100:
                raise ValueError("Rate coupon value must be between 1 and 99")
        elif self.value <= 0:
            raise ValueError("Coupon value must be greater than 0")

        if self.goods_scope == CouponGoodsScope.all:
            return self

        ids = (self.scope_detail or {}).get("ids")
        if not isinstance(ids, list) or not ids:
            raise ValueError("scope_detail.ids is required when goods_scope is category or products")
        return self


class CouponTemplateCreate(CouponTemplateBase):
    pass


class CouponTemplateUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255, description="券名称")
    type: CouponTemplateType | None = Field(default=None, description="优惠券类型")
    value: Decimal | None = Field(default=None, description="面额或折扣值")
    min_order_amount: Decimal | None = Field(default=None, ge=0, description="使用门槛金额")
    valid_days: int | None = Field(default=None, ge=1, description="有效天数")
    total_quantity: int | None = Field(default=None, ge=0, description="总发行量")
    per_user_limit: int | None = Field(default=None, ge=1, description="每人限领数量")
    goods_scope: CouponGoodsScope | None = Field(default=None, description="适用商品范围")
    scope_detail: dict[str, Any] | None = Field(default=None, description="适用范围详情")
    description: str | None = Field(default=None, description="使用说明")
    enabled: bool | None = Field(default=None, description="是否启用")


class CouponTemplateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    type: CouponTemplateType
    value: Decimal
    min_order_amount: Decimal
    valid_days: int
    total_quantity: int
    issued_quantity: int
    used_quantity: int
    per_user_limit: int
    goods_scope: CouponGoodsScope
    scope_detail: dict[str, Any] | None = None
    description: str | None = None
    enabled: bool
    created_at: datetime
    updated_at: datetime


class CouponIssueRequest(BaseModel):
    customer_ids: list[int] = Field(default_factory=list, description="预留的目标客户 ID 列表")
    quantity_per_user: int = Field(default=1, ge=1, description="每位客户发行数量")
    issue_count: int | None = Field(default=None, ge=1, description="直接指定发行数量, 未传时按客户数计算")


class CouponIssueResponse(BaseModel):
    detail: str
    template_id: int
    issued_increment: int
    issued_quantity: int


class UserCouponResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    template_id: int
    customer_id: int
    status: UserCouponStatus
    valid_from: datetime
    expires_at: datetime
    used_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    template_name: str
    template_type: CouponTemplateType
    template_value: Decimal
    min_order_amount: Decimal
    goods_scope: CouponGoodsScope
    scope_detail: dict[str, Any] | None = None


class CouponTemplateClaimRecordResponse(BaseModel):
    id: int
    template_id: int
    customer_id: int
    customer_name: str
    customer_account: str | None = None
    status: UserCouponStatus
    valid_from: datetime
    expires_at: datetime
    used_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    order_id: int | None = None
    order_no: str | None = None


class SeckillBase(BaseModel):
    product_id: int = Field(description="商品 ID")
    sku_id: int = Field(description="SKU ID")
    seckill_price: Decimal = Field(gt=0, description="秒杀价")
    stock: int = Field(ge=0, description="秒杀总库存")
    limit_per_user: int = Field(default=1, ge=1, description="每人限购数量")
    start_time: datetime = Field(description="开始时间")
    end_time: datetime = Field(description="结束时间")
    enabled: bool = Field(default=True, description="是否启用")

    @model_validator(mode="after")
    def validate_time_range(self) -> "SeckillBase":
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be later than start_time")
        return self


class SeckillCreate(SeckillBase):
    pass


class SeckillUpdate(BaseModel):
    product_id: int | None = Field(default=None, description="商品 ID")
    sku_id: int | None = Field(default=None, description="SKU ID")
    seckill_price: Decimal | None = Field(default=None, gt=0, description="秒杀价")
    stock: int | None = Field(default=None, ge=0, description="秒杀总库存")
    limit_per_user: int | None = Field(default=None, ge=1, description="每人限购数量")
    start_time: datetime | None = Field(default=None, description="开始时间")
    end_time: datetime | None = Field(default=None, description="结束时间")
    enabled: bool | None = Field(default=None, description="是否启用")


class SeckillResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    sku_id: int
    product_name: str
    product_price: Decimal
    sku_code: str
    sku_image: str | None = None
    sku_specs: list[dict[str, Any]] | None = None
    seckill_price: Decimal
    stock: int
    sold: int
    available_stock: int
    limit_per_user: int
    start_time: datetime
    end_time: datetime
    status: SeckillStatus
    enabled: bool
    created_at: datetime
    updated_at: datetime


class SeckillOrderRequest(BaseModel):
    customer_id: int = Field(description="下单客户 ID")
    quantity: int = Field(default=1, ge=1, description="购买数量")
    remark: str | None = Field(default=None, description="订单备注")


class SeckillOrderResponse(BaseModel):
    detail: str
    order_id: int
    order_no: str
    seckill_id: int
    purchased_quantity: int
