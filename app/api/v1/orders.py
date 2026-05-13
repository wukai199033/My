from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.api.deps import get_db, require_permission
from app.models.entities import (
    Customer,
    LogisticsCompany,
    Order,
    OrderBusinessType,
    OrderItem,
    OrderStatus,
    Payment,
    PaymentStatus,
    Product,
    ProductSku,
    ShipAddress,
    ShippingStatus,
    User,
)
from app.schemas.order import (
    ExchangeOrderAdminUpdateRequest,
    ExchangeOrderStatusUpdateRequest,
    OrderCreateRequest,
    OrderListResponse,
    OrderResponse,
    PayOrderRequest,
    PayOrderResponse,
    RefundOrderRequest,
    ShipOrderRequest,
)
from app.schemas.logistics import BatchShipImportPreviewResponse, BatchShipRequest, BatchShipResponse, BatchShipResultItem
from app.services.audit_logs import write_audit_log
from app.services.batch_ship_import import build_batch_ship_import_preview, parse_batch_ship_import_file
from app.services.coupons import calculate_coupon_discount, mark_coupon_used, release_coupon
from app.services.logistics_integration import apply_shipping_to_order, auto_fetch_tracking_number
from app.services.order_realtime import build_order_event_payload, dispatch_order_event
from app.services.order_operations import close_order_with_release
from app.services.payment_gateways import get_payment_gateway
from app.services.product_catalog import get_product_or_404, resolve_requested_or_default_sku, serialize_sku_specs

router = APIRouter(prefix="/orders", tags=["orders"])


def _build_order_listing_base():
    return select(Order).options(
        joinedload(Order.customer),
        joinedload(Order.logistics_company),
        joinedload(Order.ship_address),
        selectinload(Order.items),
    )


@router.get("", response_model=OrderListResponse, summary="List orders")
def list_orders(
    keyword: str | None = Query(default=None),
    status: str | None = Query(default=None),
    business_type: str | None = Query(default=None),
    order_nos: str | None = Query(default=None, description="逗号分隔的订单号列表，用于批量联动筛选"),
    logistics_company_id: int | None = Query(default=None),
    is_waybill_printed: bool | None = Query(default=None),
    created_start_at: datetime | None = Query(default=None),
    created_end_at: datetime | None = Query(default=None),
    shipped_start_at: datetime | None = Query(default=None),
    shipped_end_at: datetime | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    sort_by: str = Query(default="created_at"),
    sort_order: str = Query(default="desc"),
    _: User = Depends(require_permission("order:read")),
    db: Session = Depends(get_db),
) -> OrderListResponse:
    stmt = _build_order_listing_base().outerjoin(Customer, Customer.id == Order.customer_id)
    count_stmt = select(func.count(func.distinct(Order.id))).select_from(Order).outerjoin(Customer, Customer.id == Order.customer_id)
    if keyword:
        like = f"%{keyword.strip()}%"
        keyword_condition = or_(
            Order.order_no.ilike(like),
            Customer.name.ilike(like),
            Customer.email.ilike(like),
            Customer.phone.ilike(like),
        )
        stmt = stmt.where(keyword_condition)
        count_stmt = count_stmt.where(keyword_condition)
    if status:
        stmt = stmt.where(Order.status == status)
        count_stmt = count_stmt.where(Order.status == status)
    if business_type:
        stmt = stmt.where(Order.business_type == business_type)
        count_stmt = count_stmt.where(Order.business_type == business_type)
    if order_nos:
        order_no_list = [item.strip() for item in order_nos.split(",") if item.strip()]
        if order_no_list:
            stmt = stmt.where(Order.order_no.in_(order_no_list))
            count_stmt = count_stmt.where(Order.order_no.in_(order_no_list))
    if logistics_company_id is not None:
        stmt = stmt.where(Order.logistics_company_id == logistics_company_id)
        count_stmt = count_stmt.where(Order.logistics_company_id == logistics_company_id)
    if is_waybill_printed is not None:
        stmt = stmt.where(Order.is_waybill_printed.is_(is_waybill_printed))
        count_stmt = count_stmt.where(Order.is_waybill_printed.is_(is_waybill_printed))
    if created_start_at is not None:
        stmt = stmt.where(Order.created_at >= created_start_at)
        count_stmt = count_stmt.where(Order.created_at >= created_start_at)
    if created_end_at is not None:
        stmt = stmt.where(Order.created_at <= created_end_at)
        count_stmt = count_stmt.where(Order.created_at <= created_end_at)
    if shipped_start_at is not None:
        stmt = stmt.where(Order.shipped_at >= shipped_start_at)
        count_stmt = count_stmt.where(Order.shipped_at >= shipped_start_at)
    if shipped_end_at is not None:
        stmt = stmt.where(Order.shipped_at <= shipped_end_at)
        count_stmt = count_stmt.where(Order.shipped_at <= shipped_end_at)

    sort_field_map = {
        "created_at": Order.created_at,
        "updated_at": Order.updated_at,
        "payable_amount": Order.payable_amount,
        "status": Order.status,
        "order_no": Order.order_no,
    }
    sort_field = sort_field_map.get(sort_by, Order.created_at)
    order_by_clause = sort_field.asc() if sort_order == "asc" else sort_field.desc()
    stmt = stmt.order_by(order_by_clause, Order.id.desc()).offset((page - 1) * page_size).limit(page_size)
    total = int(db.scalar(count_stmt) or 0)
    return OrderListResponse(items=db.scalars(stmt).all(), total=total, page=page, page_size=page_size)


@router.post("", response_model=OrderResponse, summary="Create an order")
def create_order(
    payload: OrderCreateRequest,
    current_user: User = Depends(require_permission("order:create")),
    db: Session = Depends(get_db),
) -> Order:
    customer = db.get(Customer, payload.customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail=f"Customer {payload.customer_id} not found")

    total = Decimal("0")
    product_selections: list[tuple[Product, int, Decimal]] = []
    items: list[OrderItem] = []
    for item in payload.items:
        product = get_product_or_404(db, item.product_id, with_details=False, for_update=True)
        sku = resolve_requested_or_default_sku(product, item.sku_id)
        if sku.stock < item.quantity:
            raise HTTPException(status_code=400, detail=f"Insufficient stock for SKU {sku.sku_code}")
        unit_price = Decimal(str(sku.price))
        subtotal = unit_price * item.quantity
        total += subtotal
        product_selections.append((product, item.quantity, unit_price))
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

    coupon_pricing = calculate_coupon_discount(
        db,
        customer_id=payload.customer_id,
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

    payable_amount = total - coupon_pricing.discount_amount
    if payable_amount < 0:
        payable_amount = Decimal("0")

    order = Order(
        order_no=f"ORD-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid4().hex[:6]}",
        customer_id=payload.customer_id,
        user_id=current_user.id,
        promotion_id=payload.promotion_id,
        user_coupon_id=payload.user_coupon_id,
        seckill_id=payload.seckill_id,
        total_amount=total,
        discount_amount=coupon_pricing.discount_amount,
        payable_amount=payable_amount,
        remark=payload.remark,
        items=items,
    )
    if coupon_pricing.user_coupon is not None:
        mark_coupon_used(coupon_pricing.user_coupon)
        coupon_pricing.user_coupon.template.used_quantity += 1
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


def _ensure_exchange_order(order: Order) -> None:
    if order.business_type != OrderBusinessType.points_exchange:
        raise HTTPException(status_code=400, detail="Only points exchange orders are supported")


@router.put("/{order_id}/exchange-detail", response_model=OrderResponse, summary="Update points exchange order detail")
def update_exchange_order_detail(
    order_id: int,
    payload: ExchangeOrderAdminUpdateRequest,
    current_user: User = Depends(require_permission("order:update")),
    db: Session = Depends(get_db),
) -> Order:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    _ensure_exchange_order(order)
    updates = payload.model_dump(exclude_unset=True)
    for key, value in updates.items():
        setattr(order, key, value)
    write_audit_log(
        db,
        actor=current_user,
        action="order.exchange_detail_update",
        target_type="order",
        target_id=order.id,
        detail={"order_no": order.order_no, "business_type": order.business_type.value, "fields": list(updates.keys())},
    )
    db.commit()
    db.refresh(order)
    return order


@router.post("/{order_id}/exchange-status", response_model=OrderResponse, summary="Transition points exchange order status")
def update_exchange_order_status(
    order_id: int,
    payload: ExchangeOrderStatusUpdateRequest,
    current_user: User = Depends(require_permission("order:update")),
    db: Session = Depends(get_db),
) -> Order:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    _ensure_exchange_order(order)
    target_status = OrderStatus(payload.status)
    allowed_transitions = {
        OrderStatus.pending: {OrderStatus.paid, OrderStatus.closed},
        OrderStatus.paid: {OrderStatus.shipped, OrderStatus.closed},
        OrderStatus.shipped: {OrderStatus.completed},
        OrderStatus.completed: set(),
        OrderStatus.closed: set(),
    }
    if target_status == order.status:
        return order
    if target_status not in allowed_transitions.get(order.status, set()):
        raise HTTPException(status_code=409, detail=f"Illegal exchange order transition: {order.status.value} -> {target_status.value}")
    previous_status = order.status
    order.status = target_status
    if target_status == OrderStatus.paid:
        order.payment_status = PaymentStatus.success
    if target_status == OrderStatus.shipped:
        order.shipping_status = ShippingStatus.shipped
        order.shipped_at = datetime.now(timezone.utc)
    if target_status == OrderStatus.completed:
        order.shipping_status = ShippingStatus.received
    write_audit_log(
        db,
        actor=current_user,
        action="order.exchange_status_update",
        target_type="order",
        target_id=order.id,
        detail={
            "order_no": order.order_no,
            "from_status": previous_status.value,
            "to_status": target_status.value,
            "business_type": order.business_type.value,
        },
    )
    db.commit()
    db.refresh(order)
    return order


@router.get("/{order_id}", response_model=OrderResponse, summary="Get order details")
def get_order(
    order_id: int,
    _: User = Depends(require_permission("order:read")),
    db: Session = Depends(get_db),
) -> Order:
    stmt = (
        select(Order)
        .options(
            joinedload(Order.customer),
            joinedload(Order.logistics_company),
            joinedload(Order.ship_address),
            selectinload(Order.items),
        )
        .where(Order.id == order_id)
    )
    order = db.scalar(stmt)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@router.post("/{order_id}/pay", response_model=PayOrderResponse, summary="Create a remote prepay order")
def pay_order(
    order_id: int,
    payload: PayOrderRequest,
    _: User = Depends(require_permission("order:update")),
    db: Session = Depends(get_db),
) -> PayOrderResponse:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status != OrderStatus.pending or order.payment_status != PaymentStatus.pending:
        raise HTTPException(status_code=400, detail="Order is not payable")
    existing_pending_payment = db.scalar(
        select(Payment).where(Payment.order_id == order.id, Payment.status == PaymentStatus.pending).order_by(Payment.id.desc())
    )
    if existing_pending_payment is not None:
        raise HTTPException(status_code=409, detail="A pending payment already exists for this order")

    gateway = get_payment_gateway(payload.channel, db)
    credential = gateway.create_order(
        order,
        Decimal(str(order.payable_amount)),
        client_ip=str(payload.client_ip) if payload.client_ip is not None else None,
    )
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


@router.post(
    "/{order_id}/ship",
    response_model=OrderResponse,
    summary="Ship a paid order",
    description="填写物流公司、发货地址和运单号后，将订单状态流转为已发货。",
)
def ship_order(
    order_id: int,
    payload: ShipOrderRequest,
    request: Request,
    __: User = Depends(require_permission("order:update")),
    db: Session = Depends(get_db),
) -> Order:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    logistics_company = db.get(LogisticsCompany, payload.logistics_company_id)
    if logistics_company is None:
        raise HTTPException(status_code=404, detail="Logistics company not found")
    ship_address = db.get(ShipAddress, payload.ship_address_id)
    if ship_address is None:
        raise HTTPException(status_code=404, detail="Ship address not found")
    apply_shipping_to_order(
        db,
        order=order,
        logistics_company=logistics_company,
        ship_address=ship_address,
        tracking_number=payload.tracking_number,
        actor=__,
        request=request,
    )
    db.commit()
    db.refresh(order)
    dispatch_order_event(
        order.customer_id,
        build_order_event_payload(
            event="order.shipped",
            order_id=order.id,
            order_no=order.order_no,
            customer_id=order.customer_id,
            detail={
                "tracking_number": order.tracking_number,
                "shipping_status": order.shipping_status.value,
                "status": order.status.value,
            },
        ),
    )
    return order


@router.post(
    "/batch-ship/import-preview",
    response_model=BatchShipImportPreviewResponse,
    summary="预览批量发货导入文件",
    description="上传 Excel / CSV 后由后端解析并返回匹配成功与失败明细，支持跨页和全量订单导入。",
)
async def preview_batch_ship_import(
    file: UploadFile = File(...),
    _: User = Depends(require_permission("order:update")),
    db: Session = Depends(get_db),
) -> BatchShipImportPreviewResponse:
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="导入文件为空")
    rows = parse_batch_ship_import_file(file, content)
    if not rows:
        raise HTTPException(status_code=400, detail="未识别到有效数据，请检查表头和内容")
    return build_batch_ship_import_preview(db, rows)


@router.post(
    "/batch-ship",
    response_model=BatchShipResponse,
    summary="批量发货",
    description="批量为已支付订单写入物流信息；支持手动运单号和自动获取运单号。",
)
def batch_ship_orders(
    payload: BatchShipRequest,
    request: Request,
    current_user: User = Depends(require_permission("order:update")),
    db: Session = Depends(get_db),
) -> BatchShipResponse:
    ship_address = db.get(ShipAddress, payload.ship_address_id)
    if ship_address is None:
        raise HTTPException(status_code=404, detail="Ship address not found")
    shared_company = db.get(LogisticsCompany, payload.logistics_company_id) if payload.logistics_company_id else None
    if payload.logistics_company_id and shared_company is None:
        raise HTTPException(status_code=404, detail="Logistics company not found")

    results: list[BatchShipResultItem] = []
    broadcast_queue: list[dict] = []

    for item in payload.orders:
        try:
            with db.begin_nested():
                order = db.scalar(
                    select(Order)
                    .options(selectinload(Order.items), joinedload(Order.logistics_company), joinedload(Order.ship_address))
                    .where(Order.id == item.order_id)
                )
                if order is None:
                    raise HTTPException(status_code=404, detail="Order not found")
                company = shared_company or (db.get(LogisticsCompany, item.logistics_company_id) if item.logistics_company_id else None)
                if company is None:
                    raise HTTPException(status_code=404, detail="Logistics company not found")
                tracking_number = (
                    auto_fetch_tracking_number(db, order=order, logistics_company=company, ship_address=ship_address)
                    if payload.auto_fetch
                    else str(item.tracking_number or "").strip()
                )
                apply_shipping_to_order(
                    db,
                    order=order,
                    logistics_company=company,
                    ship_address=ship_address,
                    tracking_number=tracking_number,
                    actor=current_user,
                    request=request,
                    reason="管理端批量发货",
                )
                results.append(
                    BatchShipResultItem(
                        order_id=order.id,
                        order_no=order.order_no,
                        success=True,
                        logistics_company_id=company.id,
                        tracking_number=tracking_number,
                        detail="发货成功",
                    )
                )
                broadcast_queue.append(
                    {
                        "customer_id": order.customer_id,
                        "payload": build_order_event_payload(
                            event="order.shipped",
                            order_id=order.id,
                            order_no=order.order_no,
                            customer_id=order.customer_id,
                            detail={
                                "tracking_number": tracking_number,
                                "shipping_status": ShippingStatus.shipped.value,
                                "status": OrderStatus.shipped.value,
                            },
                        ),
                    }
                )
        except HTTPException as exc:
            failed_order = db.get(Order, item.order_id)
            failed_company = shared_company or (db.get(LogisticsCompany, item.logistics_company_id) if item.logistics_company_id else None)
            results.append(
                BatchShipResultItem(
                    order_id=item.order_id,
                    order_no=failed_order.order_no if failed_order else None,
                    success=False,
                    logistics_company_id=failed_company.id if failed_company else None,
                    tracking_number=str(item.tracking_number or "").strip() or None,
                    detail=str(exc.detail),
                )
            )

    if any(item.success for item in results):
        db.commit()
    for event in broadcast_queue:
        dispatch_order_event(event["customer_id"], event["payload"])

    success_count = sum(1 for item in results if item.success)
    return BatchShipResponse(success_count=success_count, failure_count=len(results) - success_count, items=results)


@router.post("/{order_id}/refund", response_model=OrderResponse, summary="Refund an order")
def refund_order(
    order_id: int,
    payload: RefundOrderRequest,
    _: User = Depends(require_permission("order:update")),
    db: Session = Depends(get_db),
) -> Order:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.payment_status != PaymentStatus.success:
        raise HTTPException(status_code=400, detail="Only successfully paid orders can be refunded")

    payment = db.scalar(select(Payment).where(Payment.order_id == order.id).order_by(Payment.id.desc()))
    if payment is None:
        raise HTTPException(status_code=404, detail="Payment not found")
    if payment.status != PaymentStatus.success:
        raise HTTPException(status_code=400, detail="Only successful payments can be refunded")

    gateway = get_payment_gateway(payment.channel, db)
    gateway.refund(payment, payload.amount)
    order.status = OrderStatus.refunded
    order.payment_status = PaymentStatus.refund
    order.refunded_at = datetime.now(timezone.utc)
    payment.status = PaymentStatus.refund
    db.commit()
    db.refresh(order)
    return order


@router.post("/{order_id}/close", response_model=OrderResponse, summary="Close a pending order")
def close_order(
    order_id: int,
    request: Request,
    current_user: User = Depends(require_permission("order:update")),
    db: Session = Depends(get_db),
) -> Order:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    close_order_with_release(
        db,
        order=order,
        actor=current_user,
        request=request,
        reason="管理端关闭订单",
        action="order.close_by_admin",
    )
    db.commit()
    db.refresh(order)
    return order
