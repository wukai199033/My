from __future__ import annotations

from decimal import Decimal

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.api.deps import get_current_active_user, get_db, require_permission
from app.core.cache import delete_keys, get_json, set_json
from app.api.v1.cart import resolve_customer_for_user
from app.models.entities import FreightTemplate, LogisticsCompany, Order, ShipAddress, User
from app.schemas.logistics import (
    FreightCalculateItem,
    FreightCalculateRequest,
    FreightCalculateResponse,
    FreightRule,
    FreightTemplateCreate,
    FreightTemplateResponse,
    FreightTemplateUpdate,
    LogisticsCompanyCreate,
    LogisticsCompanyOption,
    LogisticsCompanyResponse,
    LogisticsCompanyUpdate,
    ShipAddressCreate,
    ShipAddressOption,
    ShipAddressResponse,
    ShipAddressUpdate,
    WaybillPrintRequest,
    WaybillPrintResponse,
)
from app.schemas.pagination import PaginatedResponse
from app.schemas.order_fulfillment import OrderTrackingResponse
from app.services.freight_pricing import (
    FreightItemInput,
    calculate_rule_amount,
    calculate_template_freight,
    match_freight_rule,
    normalize_decimal,
)
from app.services.logistics_integration import build_waybill_html
from app.services.order_fulfillment import serialize_tracking_payload, sync_order_tracking
from app.services.order_realtime import build_order_event_payload, dispatch_order_event
from app.services.regions import canonicalize_region_fields, merge_region_fields
from app.utils.pagination import apply_sorting, paginate_query

router = APIRouter(prefix="/logistics", tags=["logistics"])
ship_address_router = APIRouter(prefix="/ship-addresses", tags=["ship-addresses"])
freight_router = APIRouter(prefix="/freight", tags=["freight"])
freight_template_router = APIRouter(prefix="/freight-templates", tags=["freight-templates"])
LOGISTICS_COMPANY_OPTIONS_CACHE_KEY = "logistics:company_options:v1"


def _serialize_logistics_company_option(company: LogisticsCompany) -> dict[str, object]:
    return {
        "id": company.id,
        "name": company.name,
        "code": company.code,
        "icon": None,
        "enabled": company.enabled,
    }


def _invalidate_logistics_company_options_cache() -> None:
    delete_keys(LOGISTICS_COMPANY_OPTIONS_CACHE_KEY)


def _list_enabled_logistics_company_options_cached(db: Session) -> list[LogisticsCompanyOption]:
    cached = get_json(LOGISTICS_COMPANY_OPTIONS_CACHE_KEY)
    if cached and isinstance(cached.get("items"), list):
        return [LogisticsCompanyOption.model_validate(item) for item in cached["items"]]

    companies = db.scalars(select(LogisticsCompany).where(LogisticsCompany.enabled.is_(True)).order_by(LogisticsCompany.name.asc())).all()
    payload = {"items": [_serialize_logistics_company_option(company) for company in companies]}
    set_json(LOGISTICS_COMPANY_OPTIONS_CACHE_KEY, payload, ttl_seconds=3600)
    return [LogisticsCompanyOption.model_validate(item) for item in payload["items"]]

def _set_default_ship_address(db: Session, address_id: int) -> ShipAddress:
    address = db.get(ShipAddress, address_id)
    if address is None:
        raise HTTPException(status_code=404, detail="Ship address not found")
    for item in db.scalars(select(ShipAddress)).all():
        item.is_default = item.id == address.id
    db.commit()
    db.refresh(address)
    return address


def _ensure_single_default_template(db: Session, template: FreightTemplate) -> None:
    if not template.is_default:
        return
    for item in db.scalars(select(FreightTemplate).where(FreightTemplate.id != template.id)).all():
        item.is_default = False


def _ensure_single_default_address(db: Session, address: ShipAddress) -> None:
    if not address.is_default:
        has_default = db.scalar(select(ShipAddress).where(ShipAddress.is_default.is_(True), ShipAddress.id != address.id))
        if has_default is None:
            address.is_default = True
        return
    for item in db.scalars(select(ShipAddress).where(ShipAddress.id != address.id)).all():
        item.is_default = False


@router.get(
    "/companies",
    response_model=PaginatedResponse[LogisticsCompanyResponse],
    summary="获取物流公司列表",
    description="分页查询物流公司，支持按关键词搜索名称、编码和客服电话。",
)
def list_logistics_companies(
    keyword: str | None = Query(default=None, description="搜索关键词，可匹配公司名称、编码、客服电话"),
    enabled: bool | None = Query(default=None, description="按启用状态筛选"),
    page: int = Query(default=1, ge=1, description="页码"),
    page_size: int = Query(default=20, ge=1, le=100, description="每页条数"),
    sort_by: str = Query(default="id", description="排序字段"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$", description="排序方向"),
    _: User = Depends(require_permission("logistics:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[LogisticsCompanyResponse]:
    stmt = select(LogisticsCompany)
    if keyword:
        stmt = stmt.where(
            or_(
                LogisticsCompany.name.ilike(f"%{keyword}%"),
                LogisticsCompany.code.ilike(f"%{keyword}%"),
                LogisticsCompany.phone.ilike(f"%{keyword}%"),
            )
        )
    if enabled is not None:
        stmt = stmt.where(LogisticsCompany.enabled == enabled)
    stmt = apply_sorting(stmt, LogisticsCompany, sort_by, sort_order, {"id", "name", "code", "enabled", "created_at"})
    total, items = paginate_query(stmt, db, page, page_size)
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


@router.get(
    "/companies/options",
    response_model=list[LogisticsCompanyOption],
    summary="获取启用中的物流公司选项",
    description="为发货弹窗提供物流公司下拉选项，仅返回启用中的公司。",
)
def list_enabled_logistics_companies(
    _: User = Depends(require_permission("logistics:read")),
    db: Session = Depends(get_db),
) -> list[LogisticsCompanyOption]:
    return _list_enabled_logistics_company_options_cached(db)


@router.post(
    "/companies",
    response_model=LogisticsCompanyResponse,
    summary="创建物流公司",
    description="新增一个物流公司，编码必须唯一。",
)
def create_logistics_company(
    payload: LogisticsCompanyCreate,
    _: User = Depends(require_permission("logistics:create")),
    db: Session = Depends(get_db),
) -> LogisticsCompany:
    duplicate = db.scalar(select(LogisticsCompany).where(LogisticsCompany.code == payload.code))
    if duplicate is not None:
        raise HTTPException(status_code=409, detail="Logistics company code already exists")
    company = LogisticsCompany(**payload.model_dump())
    db.add(company)
    db.commit()
    db.refresh(company)
    _invalidate_logistics_company_options_cache()
    return company


@router.put(
    "/companies/{company_id}",
    response_model=LogisticsCompanyResponse,
    summary="更新物流公司",
    description="按完整表单语义更新物流公司信息。",
)
@router.patch(
    "/companies/{company_id}",
    response_model=LogisticsCompanyResponse,
    summary="局部更新物流公司",
    description="兼容现有前端 PATCH 更新风格的物流公司接口。",
)
def update_logistics_company(
    company_id: int,
    payload: LogisticsCompanyUpdate,
    _: User = Depends(require_permission("logistics:update")),
    db: Session = Depends(get_db),
) -> LogisticsCompany:
    company = db.get(LogisticsCompany, company_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Logistics company not found")
    updates = payload.model_dump(exclude_unset=True)
    if updates.get("code"):
        duplicate = db.scalar(
            select(LogisticsCompany).where(LogisticsCompany.code == updates["code"], LogisticsCompany.id != company.id)
        )
        if duplicate is not None:
            raise HTTPException(status_code=409, detail="Logistics company code already exists")
    for key, value in updates.items():
        setattr(company, key, value)
    db.commit()
    db.refresh(company)
    _invalidate_logistics_company_options_cache()
    return company


@router.delete(
    "/companies/{company_id}",
    response_model=dict[str, str],
    summary="删除物流公司",
    description="删除一个未被订单引用的物流公司。",
)
def delete_logistics_company(
    company_id: int,
    _: User = Depends(require_permission("logistics:delete")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    company = db.get(LogisticsCompany, company_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Logistics company not found")
    if company.orders:
        raise HTTPException(status_code=409, detail="Logistics company used by orders cannot be deleted")
    db.delete(company)
    db.commit()
    _invalidate_logistics_company_options_cache()
    return {"detail": "Logistics company deleted"}


@ship_address_router.get(
    "",
    response_model=PaginatedResponse[ShipAddressResponse],
    summary="获取发货地址列表",
    description="分页查询发货地址，支持关键词搜索联系人、电话和地址。",
)
def list_ship_addresses(
    keyword: str | None = Query(default=None, description="搜索关键词"),
    page: int = Query(default=1, ge=1, description="页码"),
    page_size: int = Query(default=20, ge=1, le=100, description="每页条数"),
    sort_by: str = Query(default="id", description="排序字段"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$", description="排序方向"),
    _: User = Depends(require_permission("logistics:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ShipAddressResponse]:
    stmt = select(ShipAddress)
    if keyword:
        stmt = stmt.where(
            or_(
                ShipAddress.contact.ilike(f"%{keyword}%"),
                ShipAddress.phone.ilike(f"%{keyword}%"),
                ShipAddress.province.ilike(f"%{keyword}%"),
                ShipAddress.city.ilike(f"%{keyword}%"),
                ShipAddress.district.ilike(f"%{keyword}%"),
                ShipAddress.detail.ilike(f"%{keyword}%"),
            )
        )
    stmt = apply_sorting(stmt, ShipAddress, sort_by, sort_order, {"id", "contact", "province", "is_default", "created_at"})
    total, items = paginate_query(stmt, db, page, page_size)
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


@ship_address_router.get(
    "/options",
    response_model=list[ShipAddressOption],
    summary="获取发货地址选项",
    description="为发货弹窗提供发货地址下拉选项。",
)
def list_ship_address_options(
    _: User = Depends(require_permission("logistics:read")),
    db: Session = Depends(get_db),
) -> list[ShipAddress]:
    return db.scalars(select(ShipAddress).order_by(ShipAddress.is_default.desc(), ShipAddress.id.desc())).all()


@ship_address_router.post(
    "",
    response_model=ShipAddressResponse,
    summary="创建发货地址",
    description="新增发货地址；若设置为默认地址，会自动取消其他地址的默认状态。",
)
def create_ship_address(
    payload: ShipAddressCreate,
    _: User = Depends(require_permission("logistics:create")),
    db: Session = Depends(get_db),
) -> ShipAddress:
    address = ShipAddress(**canonicalize_region_fields(payload.model_dump()))
    db.add(address)
    db.flush()
    _ensure_single_default_address(db, address)
    db.commit()
    db.refresh(address)
    return address


@ship_address_router.put(
    "/{address_id}",
    response_model=ShipAddressResponse,
    summary="更新发货地址",
    description="按完整表单语义更新发货地址。",
)
@ship_address_router.patch(
    "/{address_id}",
    response_model=ShipAddressResponse,
    summary="局部更新发货地址",
    description="兼容现有前端 PATCH 更新风格的发货地址接口。",
)
def update_ship_address(
    address_id: int,
    payload: ShipAddressUpdate,
    _: User = Depends(require_permission("logistics:update")),
    db: Session = Depends(get_db),
) -> ShipAddress:
    address = db.get(ShipAddress, address_id)
    if address is None:
        raise HTTPException(status_code=404, detail="Ship address not found")
    updates = merge_region_fields(
        {
            "province_code": address.province_code,
            "city_code": address.city_code,
            "district_code": address.district_code,
            "province": address.province,
            "city": address.city,
            "district": address.district,
        },
        payload.model_dump(exclude_unset=True),
    )
    for key, value in updates.items():
        setattr(address, key, value)
    _ensure_single_default_address(db, address)
    db.commit()
    db.refresh(address)
    return address


@ship_address_router.post(
    "/{address_id}/set-default",
    response_model=ShipAddressResponse,
    summary="设为默认发货地址",
    description="将指定发货地址设为默认地址。",
)
def set_default_ship_address(
    address_id: int,
    _: User = Depends(require_permission("logistics:update")),
    db: Session = Depends(get_db),
) -> ShipAddress:
    return _set_default_ship_address(db, address_id)


@ship_address_router.delete(
    "/{address_id}",
    response_model=dict[str, str],
    summary="删除发货地址",
    description="删除一个未被订单发货记录引用的发货地址。",
)
def delete_ship_address(
    address_id: int,
    _: User = Depends(require_permission("logistics:delete")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    address = db.get(ShipAddress, address_id)
    if address is None:
        raise HTTPException(status_code=404, detail="Ship address not found")
    if address.orders:
        raise HTTPException(status_code=409, detail="Ship address used by orders cannot be deleted")
    db.delete(address)
    db.commit()
    return {"detail": "Ship address deleted"}


@freight_template_router.get(
    "",
    response_model=PaginatedResponse[FreightTemplateResponse],
    summary="获取运费模板列表",
    description="分页查询运费模板，支持按模板名称搜索。",
)
def list_freight_templates(
    keyword: str | None = Query(default=None, description="模板名称关键词"),
    billing_type: str | None = Query(default=None, description="计费方式筛选"),
    page: int = Query(default=1, ge=1, description="页码"),
    page_size: int = Query(default=20, ge=1, le=100, description="每页条数"),
    sort_by: str = Query(default="id", description="排序字段"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$", description="排序方向"),
    db: Session = Depends(get_db),
) -> PaginatedResponse[FreightTemplateResponse]:
    stmt = select(FreightTemplate)
    if keyword:
        stmt = stmt.where(FreightTemplate.name.ilike(f"%{keyword}%"))
    if billing_type:
        stmt = stmt.where(FreightTemplate.billing_type == billing_type)
    stmt = apply_sorting(stmt, FreightTemplate, sort_by, sort_order, {"id", "name", "billing_type", "is_default", "created_at"})
    total, items = paginate_query(stmt, db, page, page_size)
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


@freight_template_router.post(
    "",
    response_model=FreightTemplateResponse,
    summary="创建运费模板",
    description="新增运费模板，支持按件或按重量规则配置。",
)
def create_freight_template(
    payload: FreightTemplateCreate,
    _: User = Depends(require_permission("logistics:create")),
    db: Session = Depends(get_db),
) -> FreightTemplate:
    duplicate = db.scalar(select(FreightTemplate).where(FreightTemplate.name == payload.name))
    if duplicate is not None:
        raise HTTPException(status_code=409, detail="Freight template name already exists")
    template = FreightTemplate(
        name=payload.name,
        billing_type=payload.billing_type,
        rules=[item.model_dump(mode="json") for item in payload.rules],
        is_default=payload.is_default,
    )
    db.add(template)
    db.flush()
    _ensure_single_default_template(db, template)
    db.commit()
    db.refresh(template)
    return template


@freight_template_router.put(
    "/{template_id}",
    response_model=FreightTemplateResponse,
    summary="更新运费模板",
    description="按完整表单语义更新运费模板。",
)
@freight_template_router.patch(
    "/{template_id}",
    response_model=FreightTemplateResponse,
    summary="局部更新运费模板",
    description="兼容现有前端 PATCH 更新风格的运费模板接口。",
)
def update_freight_template(
    template_id: int,
    payload: FreightTemplateUpdate,
    _: User = Depends(require_permission("logistics:update")),
    db: Session = Depends(get_db),
) -> FreightTemplate:
    template = db.get(FreightTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail="Freight template not found")
    updates = payload.model_dump(exclude_unset=True)
    if updates.get("name"):
        duplicate = db.scalar(
            select(FreightTemplate).where(FreightTemplate.name == updates["name"], FreightTemplate.id != template.id)
        )
        if duplicate is not None:
            raise HTTPException(status_code=409, detail="Freight template name already exists")
    if "rules" in updates and updates["rules"] is not None:
        updates["rules"] = [item.model_dump(mode="json") if isinstance(item, FreightRule) else item for item in updates["rules"]]
    for key, value in updates.items():
        setattr(template, key, value)
    _ensure_single_default_template(db, template)
    db.commit()
    db.refresh(template)
    return template


@freight_template_router.delete(
    "/{template_id}",
    response_model=dict[str, str],
    summary="删除运费模板",
    description="删除一个运费模板。",
)
def delete_freight_template(
    template_id: int,
    _: User = Depends(require_permission("logistics:delete")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    template = db.get(FreightTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail="Freight template not found")
    db.delete(template)
    db.commit()
    return {"detail": "Freight template deleted"}


@freight_router.post(
    "/calculate",
    response_model=FreightCalculateResponse,
    summary="计算运费",
    description="根据模板、目的地与总件数或总重量匹配规则并计算运费金额，供内部下单或装修组件调用。",
)
def calculate_freight(
    payload: FreightCalculateRequest,
    db: Session = Depends(get_db),
) -> FreightCalculateResponse:
    template = db.get(FreightTemplate, payload.template_id)
    if template is None:
        raise HTTPException(status_code=404, detail="Freight template not found")
    if payload.region is not None and payload.items:
        amount, rule = calculate_template_freight(
            db,
            template,
            province=payload.region.province,
            city=payload.region.city,
            district=payload.region.district,
            items=[
                FreightItemInput(
                    product_id=item.product_id,
                    quantity=item.quantity,
                    weight=Decimal(str(item.weight)) if item.weight is not None else None,
                )
                for item in payload.items
            ],
        )
    else:
        metric = payload.total_piece if payload.total_piece is not None else payload.total_weight
        if metric is None or payload.province is None:
            raise HTTPException(status_code=400, detail="Either region/items or province with total metric is required")
        rule = match_freight_rule(template, payload.province, city=payload.city, district=payload.district)
        amount = calculate_rule_amount(rule, Decimal(str(metric)))
    return FreightCalculateResponse(
        template_id=template.id,
        billing_type=template.billing_type,
        freight=amount,
        amount=amount,
        matched_regions=rule.regions,
        free_shipping=rule.free_shipping,
        condition=rule.condition,
    )


@router.post(
    "/print-waybill",
    response_model=WaybillPrintResponse,
    summary="批量打印电子面单",
    description="按订单集合生成可连续打印的面单 HTML，并标记订单已打印。",
)
def print_waybill(
    payload: WaybillPrintRequest,
    _: User = Depends(require_permission("logistics:update")),
    db: Session = Depends(get_db),
) -> WaybillPrintResponse:
    orders = db.scalars(
        select(Order)
        .options(
            selectinload(Order.items),
            joinedload(Order.logistics_company),
            joinedload(Order.ship_address),
        )
        .where(Order.id.in_(payload.order_ids))
        .order_by(Order.id.asc())
    ).all()
    if not orders:
        raise HTTPException(status_code=404, detail="Orders not found")
    html = build_waybill_html(orders, paper_size=payload.paper_size)
    now = datetime.now(timezone.utc)
    for order in orders:
        order.is_waybill_printed = True
        order.waybill_printed_at = now
    db.commit()
    for order in orders:
        dispatch_order_event(
            order.customer_id,
            build_order_event_payload(
                event="order.waybill_printed",
                order_id=order.id,
                order_no=order.order_no,
                customer_id=order.customer_id,
                detail={"is_waybill_printed": True},
            ),
        )
    return WaybillPrintResponse(order_ids=[order.id for order in orders], printed_count=len(orders), html=html)


@router.get(
    "/track/{order_id}",
    response_model=OrderTrackingResponse,
    summary="查询当前用户订单物流轨迹",
    description="C 端订单详情可直接调用该接口获取物流轨迹，支持 force_refresh 强制刷新缓存。",
)
def get_order_tracking(
    order_id: int,
    force_refresh: bool = Query(default=False),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> OrderTrackingResponse:
    customer = resolve_customer_for_user(db, current_user)
    order = db.scalar(
        select(Order)
        .options(joinedload(Order.logistics_company))
        .where(Order.id == order_id, Order.customer_id == customer.id)
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    tracking = sync_order_tracking(db, order, force_refresh=force_refresh)
    return OrderTrackingResponse.model_validate(serialize_tracking_payload(order, tracking))
