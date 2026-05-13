from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.api.deps import get_current_active_user, get_db
from app.api.v1.cart import resolve_customer_for_user
from app.core.config import settings
from app.models.entities import (
    CouponTemplate,
    FreightTemplate,
    Order,
    OrderItem,
    OrderStatus,
    Payment,
    PaymentChannel,
    PaymentProviderConfig,
    PaymentStatus,
    Product,
    ProductSku,
    User,
    UserCoupon,
    UserCouponStatus,
)
from app.schemas.favorite import FavoriteItemCreateRequest, FavoriteItemResponse
from app.schemas.marketing import CouponTemplateResponse, UserCouponResponse
from app.schemas.order_fulfillment import OrderTrackingResponse, StorefrontOrderListResponse
from app.schemas.order import OrderResponse, PayOrderRequest, PayOrderResponse
from app.schemas.storefront import StorefrontOrderCreateRequest, StorefrontProfileResponse, StorefrontProfileUpdate
from app.services.audit_logs import write_audit_log
from app.services.member_levels import sync_customer_member_level
from app.services.coupons import calculate_coupon_discount, issue_coupon_instances, list_customer_coupons, mark_coupon_used
from app.services.favorites import add_favorite_item, build_favorite_item_response, delete_favorite_item, get_customer_favorite_items
from app.services.freight_pricing import FreightItemInput, calculate_template_freight, get_default_freight_template
from app.services.order_fulfillment import confirm_order_receipt, serialize_tracking_payload, sync_order_tracking
from app.services.order_operations import close_order_with_release
from app.services.payment_gateways import get_payment_gateway
from app.services.product_catalog import get_product_or_404, resolve_requested_or_default_sku, serialize_sku_specs
from app.services.user_addresses import resolve_order_address_or_400

router = APIRouter(prefix="/store", tags=["storefront"])


def build_profile_response(db: Session, current_user: User) -> StorefrontProfileResponse:
    customer = resolve_customer_for_user(db, current_user)
    if customer.member_level is None:
        sync_customer_member_level(db, customer)
        db.refresh(customer)
    coupons = list_customer_coupons(db, customer.id)
    order_count = db.scalar(select(func.count(Order.id)).where(Order.customer_id == customer.id)) or 0
    available_coupon_count = sum(1 for item in coupons if item.status == UserCouponStatus.available)
    return StorefrontProfileResponse(
        user_id=current_user.id,
        customer_id=customer.id,
        username=current_user.username,
        email=current_user.email,
        phone=current_user.phone,
        avatar_url=customer.avatar_url,
        level=customer.member_level,
        points=customer.points,
        coupon_count=len(coupons),
        available_coupon_count=available_coupon_count,
        order_count=int(order_count),
    )


def build_order_query(customer_id: int):
    return (
        select(Order)
        .options(
            selectinload(Order.items),
            joinedload(Order.logistics_company),
            joinedload(Order.ship_address),
        )
        .where(Order.customer_id == customer_id)
    )


def get_store_order_or_404(db: Session, customer_id: int, order_id: int) -> Order:
    order = db.scalar(build_order_query(customer_id).where(Order.id == order_id))
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


def get_active_payment_channels(db: Session) -> set[PaymentChannel]:
    channels = db.scalars(select(PaymentProviderConfig.channel).where(PaymentProviderConfig.is_active.is_(True))).all()
    return set(channels)


def build_store_order_conditions(status: str | None) -> list:
    if not status:
        return []
    if status == "pending_payment":
        return [Order.status == OrderStatus.pending, Order.payment_status == PaymentStatus.pending]
    if status == "pending_shipment":
        return [Order.status == OrderStatus.paid, Order.payment_status == PaymentStatus.success]
    if status == "pending_receipt":
        return [
            Order.payment_status == PaymentStatus.success,
            Order.status.in_([OrderStatus.paid, OrderStatus.shipped]),
        ]
    if status == "pending_review":
        return [Order.status == OrderStatus.completed]
    if status == "cancelled":
        return [Order.status == OrderStatus.closed]
    return [Order.status == status]


@router.get("/me", response_model=StorefrontProfileResponse, summary="Get storefront profile")
def get_storefront_profile(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> StorefrontProfileResponse:
    return build_profile_response(db, current_user)


@router.patch("/me", response_model=StorefrontProfileResponse, summary="Update storefront profile")
def update_storefront_profile(
    payload: StorefrontProfileUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> StorefrontProfileResponse:
    updates = payload.model_dump(exclude_unset=True)
    if "phone" in updates and updates["phone"]:
        duplicate = db.scalar(select(User).where(User.phone == updates["phone"], User.id != current_user.id))
        if duplicate is not None:
            raise HTTPException(status_code=409, detail="Phone already exists")
    for key, value in updates.items():
        setattr(current_user, key, value)

    customer = resolve_customer_for_user(db, current_user)
    if payload.username is not None:
        customer.name = payload.username
    if payload.phone is not None:
        customer.phone = payload.phone
    db.commit()
    db.refresh(current_user)
    db.refresh(customer)
    return build_profile_response(db, current_user)


@router.get("/orders", response_model=StorefrontOrderListResponse, summary="List current storefront orders")
def list_storefront_orders(
    status: str | None = Query(default=None),
    business_type: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    sort_by: str = Query(default="created_at"),
    sort_order: str = Query(default="desc"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> StorefrontOrderListResponse:
    customer = resolve_customer_for_user(db, current_user)
    conditions = build_store_order_conditions(status)
    stmt = build_order_query(customer.id).outerjoin(OrderItem, OrderItem.order_id == Order.id)
    count_stmt = (
        select(func.count(func.distinct(Order.id)))
        .select_from(Order)
        .outerjoin(OrderItem, OrderItem.order_id == Order.id)
        .where(Order.customer_id == customer.id)
    )
    if conditions:
        stmt = stmt.where(*conditions)
        count_stmt = count_stmt.where(*conditions)
    if business_type:
        stmt = stmt.where(Order.business_type == business_type)
        count_stmt = count_stmt.where(Order.business_type == business_type)
    if keyword:
        like = f"%{keyword.strip()}%"
        keyword_condition = or_(Order.order_no.ilike(like), OrderItem.product_name.ilike(like))
        stmt = stmt.where(keyword_condition)
        count_stmt = count_stmt.where(keyword_condition)
    sort_field_map = {
        "created_at": Order.created_at,
        "updated_at": Order.updated_at,
        "payable_amount": Order.payable_amount,
        "status": Order.status,
        "order_no": Order.order_no,
    }
    sort_field = sort_field_map.get(sort_by, Order.created_at)
    order_by_clause = sort_field.asc() if sort_order == "asc" else sort_field.desc()
    total = db.scalar(count_stmt) or 0
    items = db.scalars(
        stmt.distinct().order_by(order_by_clause, Order.id.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return StorefrontOrderListResponse(items=items, total=int(total), page=page, page_size=page_size)


@router.get("/coupon-templates/{template_id}", response_model=CouponTemplateResponse, summary="Get storefront coupon template detail")
def get_storefront_coupon_template(template_id: int, db: Session = Depends(get_db)) -> CouponTemplate:
    template = db.get(CouponTemplate, template_id)
    if template is None or not template.enabled:
        raise HTTPException(status_code=404, detail="Coupon template not found")
    return template


@router.post("/coupon-templates/{template_id}/claim", response_model=UserCouponResponse, summary="Claim coupon template for current user")
def claim_storefront_coupon_template(
    template_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> UserCouponResponse:
    customer = resolve_customer_for_user(db, current_user)
    issue_coupon_instances(
        db,
        template_id=template_id,
        customer_ids=[customer.id],
        quantity_per_user=1,
    )
    coupon = db.scalar(
        select(UserCoupon)
        .where(UserCoupon.template_id == template_id, UserCoupon.customer_id == customer.id)
        .order_by(UserCoupon.id.desc())
    )
    if coupon is None:
        raise HTTPException(status_code=500, detail="Coupon claim failed")
    db.commit()
    db.refresh(coupon)
    return UserCouponResponse(
        id=coupon.id,
        template_id=coupon.template_id,
        customer_id=coupon.customer_id,
        status=coupon.status,
        valid_from=coupon.valid_from,
        expires_at=coupon.expires_at,
        used_at=coupon.used_at,
        created_at=coupon.created_at,
        updated_at=coupon.updated_at,
        template_name=coupon.template.name,
        template_type=coupon.template.type,
        template_value=Decimal(str(coupon.template.value)),
        min_order_amount=Decimal(str(coupon.template.min_order_amount)),
        goods_scope=coupon.template.goods_scope,
        scope_detail=coupon.template.scope_detail,
    )


@router.get("/orders/{order_id}", response_model=OrderResponse, summary="Get current storefront order detail")
def get_storefront_order(
    order_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> Order:
    customer = resolve_customer_for_user(db, current_user)
    return get_store_order_or_404(db, customer.id, order_id)


@router.get("/orders/{order_id}/tracking", response_model=OrderTrackingResponse, summary="Get storefront order tracking")
def get_storefront_order_tracking(
    order_id: int,
    force_refresh: bool = Query(default=False),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> OrderTrackingResponse:
    customer = resolve_customer_for_user(db, current_user)
    order = get_store_order_or_404(db, customer.id, order_id)
    tracking = sync_order_tracking(db, order, force_refresh=force_refresh)
    return OrderTrackingResponse.model_validate(serialize_tracking_payload(order, tracking))


@router.get("/favorites", response_model=list[FavoriteItemResponse], summary="List storefront favorite items")
def list_storefront_favorites(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> list[FavoriteItemResponse]:
    customer = resolve_customer_for_user(db, current_user)
    return [build_favorite_item_response(item) for item in get_customer_favorite_items(db, customer.id)]


@router.post("/favorites", response_model=FavoriteItemResponse, summary="Add favorite item for current user")
def create_storefront_favorite(
    payload: FavoriteItemCreateRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> FavoriteItemResponse:
    customer = resolve_customer_for_user(db, current_user)
    favorite_item = add_favorite_item(db, customer.id, product_id=payload.product_id, sku_id=payload.sku_id)
    return build_favorite_item_response(favorite_item)


@router.delete("/favorites/{favorite_item_id}", response_model=dict[str, str], summary="Delete storefront favorite item")
def remove_storefront_favorite(
    favorite_item_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    customer = resolve_customer_for_user(db, current_user)
    delete_favorite_item(db, customer.id, favorite_item_id)
    return {"detail": "Favorite item deleted"}


@router.post("/orders", response_model=OrderResponse, summary="Create storefront order")
def create_storefront_order(
    payload: StorefrontOrderCreateRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> Order:
    customer = resolve_customer_for_user(db, current_user)
    order_address = resolve_order_address_or_400(db, customer.id, payload.address_id)
    total = Decimal("0")
    freight_amount = Decimal("0")
    product_selections: list[tuple[Product, int, Decimal]] = []
    freight_groups: dict[int, dict[str, object]] = {}
    items: list[OrderItem] = []
    default_freight_template = get_default_freight_template(db)
    for item in payload.items:
        product = get_product_or_404(db, item.product_id, with_details=False, for_update=True)
        sku = resolve_requested_or_default_sku(product, item.sku_id)
        if sku.stock < item.quantity:
            raise HTTPException(status_code=400, detail=f"Insufficient stock for SKU {sku.sku_code}")
        unit_price = Decimal(str(sku.price))
        subtotal = unit_price * item.quantity
        total += subtotal
        product_selections.append((product, item.quantity, unit_price))
        effective_template = db.get(FreightTemplate, product.freight_template_id) if product.freight_template_id else default_freight_template
        if effective_template is not None:
            template_group = freight_groups.setdefault(
                effective_template.id,
                {"template": effective_template, "items": []},
            )
            template_group["items"].append(
                FreightItemInput(
                    product_id=product.id,
                    quantity=item.quantity,
                    weight=Decimal(str(product.weight or 0)),
                )
            )
        items.append(
            OrderItem(
                product_id=product.id,
                sku_id=sku.id,
                product_name=product.name,
                sku_code=sku.sku_code,
                sku_image=sku.image or product.cover_image,
                sku_specs=serialize_sku_specs(sku),
                unit_price=unit_price,
                quantity=item.quantity,
                subtotal=subtotal,
            )
        )

    for group in freight_groups.values():
        template = group["template"]
        group_items = group["items"]
        amount, _ = calculate_template_freight(
            db,
            template,
            province=order_address.province,
            city=order_address.city,
            district=order_address.district,
            items=group_items,
        )
        freight_amount += amount

    coupon_pricing = calculate_coupon_discount(
        db,
        customer_id=customer.id,
        user_coupon_id=payload.user_coupon_id,
        items=product_selections,
    )
    for product, quantity, _ in product_selections:
        product.stock -= quantity
    for item in items:
        if item.sku_id is not None:
            sku = db.get(ProductSku, item.sku_id)
            if sku is not None:
                sku.stock -= item.quantity

    payable_amount = total + freight_amount - coupon_pricing.discount_amount
    if payable_amount < 0:
        payable_amount = Decimal("0")

    order = Order(
        order_no=f"ORD-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid4().hex[:6]}",
        customer_id=customer.id,
        user_id=current_user.id,
        promotion_id=payload.promotion_id,
        user_coupon_id=payload.user_coupon_id,
        seckill_id=payload.seckill_id,
        user_address_id=order_address.id,
        total_amount=total,
        freight_amount=freight_amount,
        discount_amount=coupon_pricing.discount_amount,
        payable_amount=payable_amount,
        remark=payload.remark,
        delivery_contact=order_address.contact,
        delivery_phone=order_address.phone,
        delivery_province=order_address.province,
        delivery_city=order_address.city,
        delivery_district=order_address.district,
        delivery_detail=order_address.detail,
        items=items,
    )
    if coupon_pricing.user_coupon is not None:
        mark_coupon_used(coupon_pricing.user_coupon)
        coupon_pricing.user_coupon.template.used_quantity += 1
    db.add(order)
    db.commit()
    db.refresh(order)
    return get_store_order_or_404(db, customer.id, order.id)


@router.post("/orders/{order_id}/pay", response_model=PayOrderResponse, summary="Pay storefront order")
def pay_storefront_order(
    order_id: int,
    payload: PayOrderRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> PayOrderResponse:
    customer = resolve_customer_for_user(db, current_user)
    order = get_store_order_or_404(db, customer.id, order_id)
    if order.status != OrderStatus.pending or order.payment_status != PaymentStatus.pending:
        raise HTTPException(status_code=400, detail="Order is not payable")
    if settings.payment_dynamic_config_enabled:
        active_channels = get_active_payment_channels(db)
        if payload.channel not in active_channels:
            raise HTTPException(status_code=409, detail="Selected payment channel is not active")

    existing_pending_payment = db.scalar(
        select(Payment).where(Payment.order_id == order.id, Payment.status == PaymentStatus.pending).order_by(Payment.id.desc())
    )
    if existing_pending_payment is not None:
        raise HTTPException(status_code=409, detail="A pending payment already exists for this order")

    gateway = get_payment_gateway(payload.channel, db)
    credential = gateway.create_order(order, Decimal(str(order.payable_amount)), client_ip=payload.client_ip)
    payment = Payment(
        order_id=order.id,
        channel=payload.channel,
        amount=order.payable_amount,
        transaction_id=credential.get("out_trade_no"),
        status=PaymentStatus.pending,
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)
    return PayOrderResponse(payment_id=payment.id, channel=payload.channel, credential=credential)


@router.post("/orders/{order_id}/confirm-receipt", response_model=OrderResponse, summary="Confirm storefront order receipt")
def confirm_storefront_order_receipt(
    order_id: int,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> Order:
    customer = resolve_customer_for_user(db, current_user)
    order = confirm_order_receipt(
        db,
        order_id=order_id,
        customer_id=customer.id,
        actor=current_user,
        request=request,
    )
    return get_store_order_or_404(db, customer.id, order.id)


@router.post("/orders/{order_id}/cancel", response_model=OrderResponse, summary="Cancel storefront order")
def cancel_storefront_order(
    order_id: int,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> Order:
    customer = resolve_customer_for_user(db, current_user)
    order = get_store_order_or_404(db, customer.id, order_id)
    close_order_with_release(
        db,
        order=order,
        actor=current_user,
        request=request,
        reason="用户取消订单",
        action="order.cancel_by_customer",
    )
    db.commit()
    db.refresh(order)
    return order


@router.get("/coupons", response_model=list[UserCouponResponse], summary="List current storefront coupons")
def list_storefront_coupons(
    status: UserCouponStatus | None = Query(default=None),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> list[UserCouponResponse]:
    customer = resolve_customer_for_user(db, current_user)
    coupons = list_customer_coupons(db, customer.id, status=status)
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
