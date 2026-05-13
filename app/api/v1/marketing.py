from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_active_user, get_db, require_permission
from app.models.entities import CouponTemplate, Customer, Product, ProductSku, Seckill, User, UserCoupon, UserCouponStatus
from app.schemas.common import MessageResponse
from app.schemas.marketing import (
    CouponIssueRequest,
    CouponIssueResponse,
    CouponTemplateClaimRecordResponse,
    CouponTemplateCreate,
    CouponTemplateResponse,
    CouponTemplateUpdate,
    SeckillCreate,
    SeckillOrderRequest,
    SeckillOrderResponse,
    SeckillResponse,
    SeckillUpdate,
    UserCouponResponse,
)
from app.schemas.order import OrderResponse
from app.schemas.pagination import PaginatedResponse
from app.services.coupons import issue_coupon_instances, list_customer_coupons
from app.services.seckill import (
    build_seckill_response,
    create_seckill_order,
    get_seckill_or_404,
    sync_seckill_status,
    validate_seckill_product,
)
from app.utils.pagination import apply_sorting, paginate_query

router = APIRouter(prefix="/marketing", tags=["marketing"])
client_router = APIRouter(prefix="/seckill", tags=["seckill"])


@router.post(
    "/coupon-templates",
    response_model=CouponTemplateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="创建优惠券模板",
)
def create_coupon_template(
    payload: CouponTemplateCreate,
    _: User = Depends(require_permission("marketing:coupon_template:create")),
    db: Session = Depends(get_db),
) -> CouponTemplate:
    template = CouponTemplate(**payload.model_dump())
    db.add(template)
    db.commit()
    db.refresh(template)
    return template


@router.put(
    "/coupon-templates/{template_id}",
    response_model=CouponTemplateResponse,
    summary="编辑优惠券模板",
)
def update_coupon_template(
    template_id: int,
    payload: CouponTemplateUpdate,
    _: User = Depends(require_permission("marketing:coupon_template:update")),
    db: Session = Depends(get_db),
) -> CouponTemplate:
    template = db.get(CouponTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail="Coupon template not found")

    merged_payload = {
        "name": template.name,
        "type": template.type,
        "value": Decimal(str(template.value)),
        "min_order_amount": Decimal(str(template.min_order_amount)),
        "valid_days": template.valid_days,
        "total_quantity": template.total_quantity,
        "per_user_limit": template.per_user_limit,
        "goods_scope": template.goods_scope,
        "scope_detail": template.scope_detail,
        "description": template.description,
        "enabled": template.enabled,
    }
    merged_payload.update(payload.model_dump(exclude_unset=True))
    validated_payload = CouponTemplateCreate(**merged_payload)

    for key, value in validated_payload.model_dump().items():
        setattr(template, key, value)
    db.commit()
    db.refresh(template)
    return template


@router.get(
    "/coupon-templates",
    response_model=PaginatedResponse[CouponTemplateResponse],
    summary="获取优惠券模板列表",
)
def list_coupon_templates(
    keyword: str | None = Query(default=None, description="按名称搜索"),
    enabled: bool | None = Query(default=None, description="按启用状态筛选"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    sort_by: str = Query(default="id"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    _: User = Depends(require_permission("marketing:coupon_template:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[CouponTemplateResponse]:
    stmt = select(CouponTemplate)
    if keyword:
        stmt = stmt.where(CouponTemplate.name.ilike(f"%{keyword}%"))
    if enabled is not None:
        stmt = stmt.where(CouponTemplate.enabled == enabled)
    stmt = apply_sorting(
        stmt,
        CouponTemplate,
        sort_by,
        sort_order,
        {"id", "name", "type", "value", "valid_days", "total_quantity", "issued_quantity", "enabled"},
    )
    total, items = paginate_query(stmt, db, page, page_size)
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


@router.get(
    "/coupon-templates/{template_id}",
    response_model=CouponTemplateResponse,
    summary="获取优惠券模板详情",
)
def get_coupon_template(
    template_id: int,
    _: User = Depends(require_permission("marketing:coupon_template:read")),
    db: Session = Depends(get_db),
) -> CouponTemplate:
    template = db.get(CouponTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail="Coupon template not found")
    return template


@router.delete(
    "/coupon-templates/{template_id}",
    response_model=MessageResponse,
    summary="删除优惠券模板",
)
def delete_coupon_template(
    template_id: int,
    _: User = Depends(require_permission("marketing:coupon_template:delete")),
    db: Session = Depends(get_db),
) -> MessageResponse:
    template = db.get(CouponTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail="Coupon template not found")
    if template.issued_quantity > 0 or template.used_quantity > 0:
        raise HTTPException(status_code=409, detail="Coupon template with issued records cannot be deleted")
    db.delete(template)
    db.commit()
    return MessageResponse(detail="Coupon template deleted")


@router.post(
    "/coupon-templates/{template_id}/issue",
    response_model=CouponIssueResponse,
    summary="手动发行优惠券模板",
)
def issue_coupon_template(
    template_id: int,
    payload: CouponIssueRequest,
    _: User = Depends(require_permission("marketing:coupon_template:issue")),
    db: Session = Depends(get_db),
) -> CouponIssueResponse:
    issue_increment, issued_quantity = issue_coupon_instances(
        db,
        template_id=template_id,
        customer_ids=payload.customer_ids,
        quantity_per_user=payload.quantity_per_user,
    )
    db.commit()
    return CouponIssueResponse(
        detail="Coupon instances issued",
        template_id=template_id,
        issued_increment=issue_increment,
        issued_quantity=issued_quantity,
    )


@router.get(
    "/customers/{customer_id}/coupons",
    response_model=list[UserCouponResponse],
    summary="获取客户优惠券实例列表",
)
def get_customer_coupons(
    customer_id: int,
    coupon_status: UserCouponStatus | None = Query(default=None, alias="status"),
    _: User = Depends(require_permission("marketing:coupon_template:read")),
    db: Session = Depends(get_db),
) -> list[UserCouponResponse]:
    coupons = list_customer_coupons(db, customer_id, status=coupon_status)
    db.commit()
    return [
        UserCouponResponse(
            id=item.id,
            template_id=item.template_id,
            customer_id=item.customer_id,
            status=item.status,
            valid_from=item.valid_from,
            expires_at=item.expires_at,
            used_at=item.used_at,
            created_at=item.created_at,
            updated_at=item.updated_at,
            template_name=item.template.name,
            template_type=item.template.type,
            template_value=Decimal(str(item.template.value)),
            min_order_amount=Decimal(str(item.template.min_order_amount)),
            goods_scope=item.template.goods_scope,
            scope_detail=item.template.scope_detail,
        )
        for item in coupons
    ]


@router.get(
    "/coupon-templates/{template_id}/user-coupons",
    response_model=PaginatedResponse[CouponTemplateClaimRecordResponse],
    summary="获取优惠券模板的领取/使用明细",
)
def list_coupon_template_user_coupons(
    template_id: int,
    keyword: str | None = Query(default=None, description="按用户名称/账号搜索"),
    coupon_status: UserCouponStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: User = Depends(require_permission("marketing:coupon_template:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[CouponTemplateClaimRecordResponse]:
    template = db.get(CouponTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail="Coupon template not found")

    stmt = (
        select(UserCoupon)
        .options(
            joinedload(UserCoupon.customer),
            joinedload(UserCoupon.order),
        )
        .where(UserCoupon.template_id == template_id)
    )
    if coupon_status is not None:
        stmt = stmt.where(UserCoupon.status == coupon_status)
    if keyword:
        like_keyword = f"%{keyword.strip()}%"
        stmt = stmt.join(UserCoupon.customer).where(
            or_(
                Customer.name.ilike(like_keyword),
                Customer.email.ilike(like_keyword),
                Customer.phone.ilike(like_keyword),
            )
        )
    stmt = stmt.order_by(UserCoupon.id.desc())
    total, items = paginate_query(stmt, db, page, page_size)
    return PaginatedResponse(
        items=[
            CouponTemplateClaimRecordResponse(
                id=item.id,
                template_id=item.template_id,
                customer_id=item.customer_id,
                customer_name=item.customer.name,
                customer_account=item.customer.email or item.customer.phone,
                status=item.status,
                valid_from=item.valid_from,
                expires_at=item.expires_at,
                used_at=item.used_at,
                created_at=item.created_at,
                updated_at=item.updated_at,
                order_id=item.order.id if item.order else None,
                order_no=item.order.order_no if item.order else None,
            )
            for item in items
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/seckill", response_model=SeckillResponse, status_code=status.HTTP_201_CREATED, summary="创建秒杀活动")
def create_seckill(
    payload: SeckillCreate,
    _: User = Depends(require_permission("marketing:seckill:create")),
    db: Session = Depends(get_db),
) -> SeckillResponse:
    product = db.get(Product, payload.product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    sku = db.get(ProductSku, payload.sku_id)
    if sku is None:
        raise HTTPException(status_code=404, detail="SKU not found")
    validate_seckill_product(product, sku, payload.seckill_price)

    seckill = Seckill(**payload.model_dump())
    sync_seckill_status(seckill)
    db.add(seckill)
    db.commit()
    db.refresh(seckill)
    seckill = db.scalar(select(Seckill).options(joinedload(Seckill.product), joinedload(Seckill.sku)).where(Seckill.id == seckill.id))
    return build_seckill_response(seckill)


@router.get("/seckill", response_model=PaginatedResponse[SeckillResponse], summary="获取秒杀活动列表")
def list_seckills(
    keyword: str | None = Query(default=None, description="按商品名称搜索"),
    enabled: bool | None = Query(default=None, description="按启用状态筛选"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    sort_by: str = Query(default="id"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    _: User = Depends(require_permission("marketing:seckill:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[SeckillResponse]:
    stmt = select(Seckill).options(joinedload(Seckill.product), joinedload(Seckill.sku)).join(Product)
    if keyword:
        stmt = stmt.where(or_(Product.name.ilike(f"%{keyword}%"), Product.slug.ilike(f"%{keyword}%")))
    if enabled is not None:
        stmt = stmt.where(Seckill.enabled == enabled)
    stmt = apply_sorting(stmt, Seckill, sort_by, sort_order, {"id", "seckill_price", "stock", "sold", "start_time", "end_time"})
    total, items = paginate_query(stmt, db, page, page_size)
    for item in items:
        sync_seckill_status(item)
    db.commit()
    return PaginatedResponse(items=[build_seckill_response(item) for item in items], total=total, page=page, page_size=page_size)


@router.get("/seckill/{seckill_id}", response_model=SeckillResponse, summary="获取秒杀活动详情")
def get_seckill(
    seckill_id: int,
    _: User = Depends(require_permission("marketing:seckill:read")),
    db: Session = Depends(get_db),
) -> SeckillResponse:
    seckill = get_seckill_or_404(db, seckill_id)
    db.commit()
    return build_seckill_response(seckill)


@router.put("/seckill/{seckill_id}", response_model=SeckillResponse, summary="编辑秒杀活动")
def update_seckill(
    seckill_id: int,
    payload: SeckillUpdate,
    _: User = Depends(require_permission("marketing:seckill:update")),
    db: Session = Depends(get_db),
) -> SeckillResponse:
    seckill = get_seckill_or_404(db, seckill_id)
    if seckill.sold > 0 and payload.stock is not None and payload.stock < seckill.sold:
        raise HTTPException(status_code=400, detail="Stock cannot be lower than sold quantity")

    update_data = payload.model_dump(exclude_unset=True)
    target_product_id = update_data.get("product_id", seckill.product_id)
    target_product = db.get(Product, target_product_id)
    if target_product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    target_sku_id = update_data.get("sku_id", seckill.sku_id)
    target_sku = db.get(ProductSku, target_sku_id)
    if target_sku is None:
        raise HTTPException(status_code=404, detail="SKU not found")

    target_price = update_data.get("seckill_price", Decimal(str(seckill.seckill_price)))
    validate_seckill_product(target_product, target_sku, Decimal(str(target_price)))

    next_start = update_data.get("start_time", seckill.start_time)
    next_end = update_data.get("end_time", seckill.end_time)
    if next_end <= next_start:
        raise HTTPException(status_code=400, detail="end_time must be later than start_time")

    for key, value in update_data.items():
        setattr(seckill, key, value)
    sync_seckill_status(seckill)
    db.commit()
    db.refresh(seckill)
    seckill = db.scalar(select(Seckill).options(joinedload(Seckill.product), joinedload(Seckill.sku)).where(Seckill.id == seckill_id))
    return build_seckill_response(seckill)


@router.delete("/seckill/{seckill_id}", response_model=MessageResponse, summary="删除秒杀活动")
def delete_seckill(
    seckill_id: int,
    _: User = Depends(require_permission("marketing:seckill:delete")),
    db: Session = Depends(get_db),
) -> MessageResponse:
    seckill = db.get(Seckill, seckill_id)
    if seckill is None:
        raise HTTPException(status_code=404, detail="Seckill activity not found")
    if seckill.sold > 0:
        raise HTTPException(status_code=409, detail="Seckill activity with sold quantity cannot be deleted")
    db.delete(seckill)
    db.commit()
    return MessageResponse(detail="Seckill activity deleted")


@router.post("/seckill/{seckill_id}/finish", response_model=SeckillResponse, summary="手动结束秒杀活动")
def finish_seckill(
    seckill_id: int,
    _: User = Depends(require_permission("marketing:seckill:update")),
    db: Session = Depends(get_db),
) -> SeckillResponse:
    seckill = get_seckill_or_404(db, seckill_id)
    seckill.enabled = False
    sync_seckill_status(seckill)
    db.commit()
    db.refresh(seckill)
    seckill = db.scalar(select(Seckill).options(joinedload(Seckill.product), joinedload(Seckill.sku)).where(Seckill.id == seckill_id))
    return build_seckill_response(seckill)


@client_router.get("/list", response_model=list[SeckillResponse], summary="获取进行中的秒杀列表")
def list_active_seckills(db: Session = Depends(get_db)) -> list[SeckillResponse]:
    items = db.scalars(select(Seckill).options(joinedload(Seckill.product), joinedload(Seckill.sku)).order_by(Seckill.start_time.asc())).all()
    active_items: list[SeckillResponse] = []
    for item in items:
        if sync_seckill_status(item).value == "ongoing":
            active_items.append(build_seckill_response(item))
    db.commit()
    return active_items


@client_router.get("/{seckill_id}", response_model=SeckillResponse, summary="获取秒杀详情")
def get_public_seckill(seckill_id: int, db: Session = Depends(get_db)) -> SeckillResponse:
    seckill = get_seckill_or_404(db, seckill_id)
    db.commit()
    return build_seckill_response(seckill)


@client_router.post(
    "/{seckill_id}/order",
    response_model=SeckillOrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="秒杀下单并扣减库存",
    responses={
        400: {"description": "活动未开始、活动已结束、库存不足或超过限购"},
        401: {"description": "用户未登录"},
        404: {"description": "秒杀活动、商品或客户不存在"},
    },
)
def order_seckill(
    seckill_id: int,
    payload: SeckillOrderRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> SeckillOrderResponse:
    order = create_seckill_order(db, seckill_id=seckill_id, payload=payload, current_user=current_user)
    purchased_quantity = payload.quantity
    return SeckillOrderResponse(
        detail="Seckill order created",
        order_id=order.id,
        order_no=order.order_no,
        seckill_id=seckill_id,
        purchased_quantity=purchased_quantity,
    )
