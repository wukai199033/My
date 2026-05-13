from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.entities import FreightBillingType


class LogisticsCompanyBase(BaseModel):
    name: str = Field(min_length=1, max_length=100, description="快递公司名称")
    code: str = Field(min_length=1, max_length=50, description="快递公司编码，如 SF、YTO")
    phone: str | None = Field(default=None, max_length=30, description="客服电话")
    enabled: bool = Field(default=True, description="是否启用")


class LogisticsCompanyCreate(LogisticsCompanyBase):
    pass


class LogisticsCompanyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100, description="快递公司名称")
    code: str | None = Field(default=None, min_length=1, max_length=50, description="快递公司编码")
    phone: str | None = Field(default=None, max_length=30, description="客服电话")
    enabled: bool | None = Field(default=None, description="是否启用")


class LogisticsCompanyResponse(LogisticsCompanyBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


class LogisticsCompanyOption(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str
    icon: str | None = None
    enabled: bool


class LogisticsApiConfigBase(BaseModel):
    provider: str = Field(min_length=1, max_length=50, description="物流服务商，如 kdniao / cainiao")
    merchant_id: str | None = Field(default=None, max_length=128, description="商户号")
    api_key: str | None = Field(default=None, max_length=255, description="API Key")
    api_secret: str | None = Field(default=None, max_length=2000, description="API Secret")
    callback_url: str | None = Field(default=None, max_length=500, description="物流轨迹回调地址")
    enabled: bool = Field(default=False, description="是否启用该物流服务商")
    extra_config: dict | None = Field(default=None, description="扩展配置，如打印模板、沙箱开关、实时接口地址")


class LogisticsApiConfigUpdate(LogisticsApiConfigBase):
    pass


class LogisticsApiConfigResponse(LogisticsApiConfigBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    updated_by: int | None = None
    created_at: datetime
    updated_at: datetime


class ShipAddressBase(BaseModel):
    contact: str = Field(min_length=1, max_length=100, description="联系人")
    phone: str = Field(min_length=1, max_length=30, description="联系电话")
    province_code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$", description="省份编码")
    city_code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$", description="城市编码")
    district_code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$", description="区县编码")
    province: str | None = Field(default=None, min_length=1, max_length=50, description="省份")
    city: str | None = Field(default=None, min_length=1, max_length=50, description="城市")
    district: str | None = Field(default=None, min_length=1, max_length=50, description="区县")
    detail: str = Field(min_length=1, max_length=255, description="详细地址")
    is_default: bool = Field(default=False, description="是否默认发货地址")


class ShipAddressCreate(ShipAddressBase):
    pass


class ShipAddressUpdate(BaseModel):
    contact: str | None = Field(default=None, min_length=1, max_length=100, description="联系人")
    phone: str | None = Field(default=None, min_length=1, max_length=30, description="联系电话")
    province_code: str | None = Field(default=None, min_length=6, max_length=6, pattern=r"^\d{6}$", description="省份编码")
    city_code: str | None = Field(default=None, min_length=6, max_length=6, pattern=r"^\d{6}$", description="城市编码")
    district_code: str | None = Field(default=None, min_length=6, max_length=6, pattern=r"^\d{6}$", description="区县编码")
    province: str | None = Field(default=None, min_length=1, max_length=50, description="省份")
    city: str | None = Field(default=None, min_length=1, max_length=50, description="城市")
    district: str | None = Field(default=None, min_length=1, max_length=50, description="区县")
    detail: str | None = Field(default=None, min_length=1, max_length=255, description="详细地址")
    is_default: bool | None = Field(default=None, description="是否默认发货地址")


class ShipAddressResponse(ShipAddressBase):
    model_config = ConfigDict(from_attributes=True)

    province_code: str | None = None
    city_code: str | None = None
    district_code: str | None = None
    province: str | None = None
    city: str | None = None
    district: str | None = None
    id: int
    created_at: datetime
    updated_at: datetime


class ShipAddressOption(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    contact: str
    phone: str
    province_code: str | None = None
    city_code: str | None = None
    district_code: str | None = None
    province: str | None = None
    city: str | None = None
    district: str | None = None
    detail: str
    is_default: bool


class FreightRule(BaseModel):
    regions: list[str] = Field(min_length=1, description="规则覆盖的区域名称列表，建议按省级名称存储")
    first_piece: Decimal | None = Field(default=None, gt=0, description="首件/首重门槛")
    first_price: Decimal | None = Field(default=None, ge=0, description="首件/首重运费")
    extra_piece: Decimal | None = Field(default=None, gt=0, description="续件/续重步长")
    extra_price: Decimal | None = Field(default=None, ge=0, description="续件/续重价格")
    free_shipping: bool = Field(default=False, description="是否包邮")
    condition: str | None = Field(default=None, max_length=100, description="包邮条件说明，如满99元包邮")

    @model_validator(mode="after")
    def validate_rule(self) -> "FreightRule":
        if self.free_shipping:
            return self
        required_values = (self.first_piece, self.first_price, self.extra_piece, self.extra_price)
        if any(value is None for value in required_values):
            raise ValueError("Paid freight rules require first_piece, first_price, extra_piece and extra_price")
        return self


class FreightTemplateBase(BaseModel):
    name: str = Field(min_length=1, max_length=100, description="模板名称")
    billing_type: FreightBillingType = Field(description="计费方式：by_piece 按件，by_weight 按重量")
    rules: list[FreightRule] = Field(min_length=1, description="运费规则列表，按命中顺序匹配")
    is_default: bool = Field(default=False, description="是否默认模板")


class FreightTemplateCreate(FreightTemplateBase):
    pass


class FreightTemplateUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100, description="模板名称")
    billing_type: FreightBillingType | None = Field(default=None, description="计费方式")
    rules: list[FreightRule] | None = Field(default=None, min_length=1, description="运费规则列表")
    is_default: bool | None = Field(default=None, description="是否默认模板")


class FreightTemplateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    billing_type: FreightBillingType
    rules: list[FreightRule]
    is_default: bool
    created_at: datetime
    updated_at: datetime


class FreightCalculateRequest(BaseModel):
    template_id: int = Field(description="运费模板 ID")
    region: "FreightCalculateRegion | None" = Field(default=None, description="收货地区信息")
    items: list["FreightCalculateItem"] | None = Field(default=None, description="参与运费计算的商品列表")
    province: str | None = Field(default=None, min_length=1, max_length=50, description="兼容旧版请求的收货省份")
    city: str | None = Field(default=None, max_length=50, description="兼容旧版请求的收货城市")
    district: str | None = Field(default=None, max_length=50, description="兼容旧版请求的收货区县")
    total_piece: Decimal | None = Field(default=None, gt=0, description="兼容旧版请求的商品总件数")
    total_weight: Decimal | None = Field(default=None, gt=0, description="兼容旧版请求的商品总重量")

    @model_validator(mode="after")
    def validate_metric(self) -> "FreightCalculateRequest":
        if self.region is not None and self.items:
            return self
        if not self.province:
            raise ValueError("province is required when region/items are not provided")
        if self.total_piece is None and self.total_weight is None:
            raise ValueError("Either total_piece or total_weight is required")
        return self


class FreightCalculateResponse(BaseModel):
    template_id: int
    billing_type: FreightBillingType
    freight: Decimal = Field(description="计算后的运费金额")
    amount: Decimal = Field(description="计算后的运费金额")
    matched_regions: list[str] = Field(description="命中的规则区域")
    free_shipping: bool = Field(description="是否包邮")
    condition: str | None = Field(default=None, description="命中的包邮条件说明")


class FreightCalculateRegion(BaseModel):
    province: str = Field(min_length=1, max_length=50, description="收货省份")
    city: str | None = Field(default=None, max_length=50, description="收货城市")
    district: str | None = Field(default=None, max_length=50, description="收货区县")


class FreightCalculateItem(BaseModel):
    product_id: int = Field(description="商品 ID")
    quantity: int = Field(ge=1, description="商品数量")
    weight: Decimal | None = Field(default=None, gt=0, description="单件重量，可选；未传时回退到商品配置")


class BatchShipOrderItem(BaseModel):
    order_id: int = Field(description="订单 ID")
    logistics_company_id: int | None = Field(default=None, description="当前订单使用的物流公司 ID，未传时回退顶层物流公司")
    tracking_number: str | None = Field(default=None, max_length=128, description="手动填写或导入的运单号")


class BatchShipRequest(BaseModel):
    orders: list[BatchShipOrderItem] = Field(min_length=1, description="待批量发货订单列表")
    logistics_company_id: int | None = Field(default=None, description="批量操作统一使用的物流公司 ID")
    ship_address_id: int = Field(description="统一发货地址 ID")
    auto_fetch: bool = Field(default=False, description="是否自动向物流服务商获取运单号")

    @model_validator(mode="after")
    def validate_tracking_requirements(self) -> "BatchShipRequest":
        if self.auto_fetch:
            return self
        missing_tracking = [item.order_id for item in self.orders if not (item.tracking_number or "").strip()]
        if missing_tracking:
            raise ValueError(f"Manual batch shipping requires tracking numbers: {missing_tracking}")
        return self


class BatchShipResultItem(BaseModel):
    order_id: int
    order_no: str | None = None
    success: bool = False
    logistics_company_id: int | None = None
    tracking_number: str | None = None
    detail: str


class BatchShipResponse(BaseModel):
    success_count: int
    failure_count: int
    items: list[BatchShipResultItem]


class BatchShipImportPreviewItem(BaseModel):
    row_no: int
    order_id: int | None = None
    order_no: str | None = None
    customer_name: str | None = None
    order_status: str | None = None
    payment_status: str | None = None
    shipping_status: str | None = None
    tracking_number: str | None = None
    matched: bool = False
    shippable: bool = False
    detail: str


class BatchShipImportPreviewResponse(BaseModel):
    total_rows: int
    matched_count: int
    shippable_count: int
    failed_count: int
    items: list[BatchShipImportPreviewItem]


class WaybillPrintRequest(BaseModel):
    order_ids: list[int] = Field(min_length=1, description="需要批量打印面单的订单 ID 列表")
    paper_size: str = Field(default="100mmx180mm", max_length=50, description="打印纸尺寸")


class WaybillPrintResponse(BaseModel):
    order_ids: list[int]
    printed_count: int
    html: str
