from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.entities import (
    AfterSaleEvidenceType,
    AfterSaleStatus,
    AfterSaleType,
    RefundRecordStatus,
    ReturnStatus,
)
from app.schemas.common import ORMModel
from app.schemas.order import OrderItemResponse, OrderResponse
from app.schemas.pagination import PaginatedResponse


class ReturnWarehouseResponse(ORMModel):
    id: int
    name: str
    province_code: str | None = None
    city_code: str | None = None
    district_code: str | None = None
    province: str | None = None
    city: str | None = None
    district: str | None = None
    detail_address: str | None = None
    address: str
    contact: str
    phone: str
    is_default: bool
    created_at: datetime
    updated_at: datetime


class AfterSaleLogResponse(ORMModel):
    id: int
    action: str
    operator: str
    content: str
    from_flow_status: int | None = None
    to_flow_status: int | None = None
    duration_ms: Decimal | None = None
    trace_id: str | None = None
    detail: dict | None = None
    created_at: datetime


class AfterSaleEvidenceResponse(ORMModel):
    id: int
    type: AfterSaleEvidenceType
    url: str
    ocr_result: dict | None = None
    created_at: datetime


class RefundRecordResponse(ORMModel):
    id: int
    order_id: int
    payment_id: int | None = None
    channel: str
    refund_no: str
    amount: Decimal
    status: RefundRecordStatus
    finance_payload: dict | None = None
    remark: str | None = None
    retry_count: int = 0
    max_retry_count: int = 0
    next_retry_at: datetime | None = None
    last_error: str | None = None
    refunded_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class AfterSaleBaseResponse(ORMModel):
    id: int
    after_sale_no: str
    order_id: int
    order_item_id: int
    user_id: int
    type: AfterSaleType
    service_type_code: str | None = None
    reason: str
    description: str | None = None
    images: list[str] | None = None
    status: AfterSaleStatus
    flow_status: int = 0
    status_version: int = 0
    trace_id: str | None = None
    refund_amount: Decimal
    compensation_amount: Decimal
    coupon_template_id: int | None = None
    return_logistics_company: str | None = None
    return_tracking_no: str | None = None
    return_status: ReturnStatus
    return_address_snapshot: dict | None = None
    return_address_token: str | None = None
    return_tracks: list[dict] | None = None
    exchange_order_id: int | None = None
    exchange_tracking_no: str | None = None
    handler_id: int | None = None
    handler_note: str | None = None
    system_note: str | None = None
    risk_summary: dict | None = None
    tags: list[str] | None = None
    is_highlighted: bool
    return_warehouse_id: int | None = None
    inspection_status: str | None = None
    inspection_tracking_no: str | None = None
    inspection_photos: list[str] | None = None
    inspection_note: str | None = None
    inspection_reject_reason: str | None = None
    inspection_sensitive_hit: bool = False
    inspection_operator: str | None = None
    inspection_completed_at: datetime | None = None
    finished_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class AfterSaleListItemResponse(AfterSaleBaseResponse):
    order_no: str | None = None
    customer_name: str | None = None
    customer_account: str | None = None
    product_name: str | None = None
    sku_image: str | None = None
    delivery_contact: str | None = None
    delivery_phone: str | None = None
    delivery_province: str | None = None
    delivery_city: str | None = None
    delivery_district: str | None = None
    delivery_detail: str | None = None


class AfterSaleDetailResponse(AfterSaleBaseResponse):
    order: OrderResponse
    order_item: OrderItemResponse
    logs: list[AfterSaleLogResponse]
    evidences: list[AfterSaleEvidenceResponse]
    refund_records: list[RefundRecordResponse]
    return_warehouse: ReturnWarehouseResponse | None = None
    estimated_refund_arrival_text: str | None = None


class AfterSaleReturnShipSubmitResponse(ORMModel):
    id: int
    after_sale_no: str
    status: AfterSaleStatus
    flow_status: int
    status_version: int
    return_status: ReturnStatus
    return_logistics_company: str | None = None
    return_tracking_no: str | None = None
    finished_at: datetime | None = None
    updated_at: datetime


class AfterSaleCreateRequest(BaseModel):
    order_id: int
    order_item_id: int
    type: str = Field(min_length=1, max_length=64)
    reason: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    images: list[str] = Field(default_factory=list, max_length=9)
    refund_amount: Decimal | None = Field(default=None, ge=0)


class AfterSaleListQuery(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=10, ge=1, le=100)
    status: AfterSaleStatus | None = None
    type: AfterSaleType | None = None
    keyword: str | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None


class ReturnShipSubmitRequest(BaseModel):
    return_logistics_company: str = Field(min_length=1, max_length=100)
    return_tracking_no: str = Field(min_length=1, max_length=128)
    return_address_token: str = Field(min_length=1)


class AfterSaleEvidenceCreateRequest(BaseModel):
    type: AfterSaleEvidenceType
    url: str = Field(min_length=1, max_length=500)


class AfterSaleCancelRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=255)


class AdminAfterSaleAuditRequest(BaseModel):
    approved: bool
    handler_note: str | None = Field(default=None, max_length=2000)
    reject_reason: str | None = Field(default=None, max_length=255)
    return_warehouse_id: int | None = None
    compensation_amount: Decimal | None = Field(default=None, ge=0)
    coupon_template_id: int | None = None


class AfterSaleTypeConfigBase(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=100)
    applicable_categories: list[int] | None = None
    validity_days: int = Field(default=15, ge=1, le=365)
    evidence_template: dict | None = None
    status: bool = True


class AfterSaleTypeConfigCreateRequest(AfterSaleTypeConfigBase):
    pass


class AfterSaleTypeConfigUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    applicable_categories: list[int] | None = None
    validity_days: int | None = Field(default=None, ge=1, le=365)
    evidence_template: dict | None = None
    status: bool | None = None


class AfterSaleTypeConfigResponse(ORMModel):
    id: int
    code: str
    name: str
    applicable_categories: list[int] | None = None
    validity_days: int
    evidence_template: dict | None = None
    status: bool
    created_at: datetime
    updated_at: datetime


class AfterSaleTypeOptionResponse(BaseModel):
    code: str
    name: str
    validity_days: int
    evidence_template: dict | None = None


class AfterSaleEligibilityResponse(BaseModel):
    order_item_id: int
    can_apply: bool
    expired: bool
    expire_at: datetime | None = None
    available_types: list[AfterSaleTypeOptionResponse] = Field(default_factory=list)


class AfterSaleMetaResponse(BaseModel):
    reason_options: list[str]
    eligibility: AfterSaleEligibilityResponse | None = None


class LogisticsValidationResponse(BaseModel):
    valid: bool
    company: str
    tracking_no: str
    message: str


class AdminAfterSaleQualityInspectRequest(BaseModel):
    passed: bool
    tracking_no: str | None = Field(default=None, max_length=128)
    package_photos: list[str] = Field(default_factory=list, max_length=9)
    note: str | None = Field(default=None, max_length=2000)
    reject_reason: str | None = Field(default=None, max_length=500)
    refund_amount: Decimal | None = Field(default=None, gt=0)


class AfterSaleTransactionTraceResponse(ORMModel):
    id: int
    trace_id: str
    after_sale_id: int
    branch_name: str
    branch_status: str
    payload: dict | None = None
    rollback_log: str | None = None
    created_at: datetime
    updated_at: datetime


class AfterSaleTransactionTraceListQuery(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=200)
    after_sale_id: int | None = None
    trace_id: str | None = Field(default=None, max_length=64)
    branch_name: str | None = Field(default=None, max_length=64)
    branch_status: str | None = Field(default=None, max_length=32)


class AdminAfterSaleCloseRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=255)


class AdminAfterSaleBatchAuditItem(BaseModel):
    after_sale_id: int
    approved: bool
    handler_note: str | None = Field(default=None, max_length=2000)
    return_warehouse_id: int | None = None
    compensation_amount: Decimal | None = Field(default=None, ge=0)
    coupon_template_id: int | None = None


class AdminAfterSaleBatchAuditRequest(BaseModel):
    items: list[AdminAfterSaleBatchAuditItem] = Field(min_length=1, max_length=50)


class AdminRefundExecuteRequest(BaseModel):
    amount: Decimal | None = Field(default=None, gt=0)
    remark: str | None = Field(default=None, max_length=500)


class AdminReshipRequest(BaseModel):
    logistics_company_id: int | None = None
    ship_address_id: int | None = None
    tracking_number: str | None = Field(default=None, max_length=128)
    exchange_sku_id: int | None = None
    remark: str | None = Field(default=None, max_length=500)


class AdminAfterSaleListItemResponse(AfterSaleListItemResponse):
    handler_name: str | None = None


class AfterSaleBatchAuditResponse(BaseModel):
    items: list[AfterSaleDetailResponse]


class AfterSaleDashboardMetric(BaseModel):
    label: str
    value: int | float | str


class AfterSaleDashboardResponse(BaseModel):
    reason_distribution: list[dict]
    return_rate_trend: list[dict]
    refund_efficiency: list[dict]
    staff_rankings: list[dict]
    summary: list[AfterSaleDashboardMetric]
    export_url: str | None = None


AfterSalePageResponse = PaginatedResponse[AfterSaleListItemResponse]
AdminAfterSalePageResponse = PaginatedResponse[AdminAfterSaleListItemResponse]
