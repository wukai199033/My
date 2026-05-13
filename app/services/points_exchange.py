from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.cache import redis_client
from app.models.entities import (
    Customer,
    Order,
    OrderBusinessType,
    OrderItem,
    OrderStatus,
    PaymentStatus,
    PointsExchangeSetting,
    PointsExchangeVisit,
    PointsRecord,
    Product,
    ProductExchangePriceType,
    ProductSku,
    ProductStatus,
    ShippingStatus,
    User,
)
from app.schemas.points_exchange import (
    PointsExchangeDashboardResponse,
    PointsExchangeProductStatistic,
    PointsExchangeSettingsResponse,
    PointsExchangeUserDistributionBucket,
)
from app.services.points import update_points
from app.services.product_catalog import get_product_or_404, resolve_requested_or_default_sku, serialize_sku_specs
from app.services.user_addresses import resolve_order_address_or_400

DEFAULT_RULES_TEXT = (
    "1. 兑换商品下单后将优先扣减积分与兑换库存。\n"
    "2. 兑换成功后请在订单页查看处理、发货与物流进度。\n"
    "3. 若商品配置了现金补差，需完成支付后商家才会进入处理流程。"
)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def get_or_create_points_exchange_settings(db: Session) -> PointsExchangeSetting:
    setting = db.scalar(select(PointsExchangeSetting).limit(1))
    if setting is not None:
        return setting
    setting = PointsExchangeSetting(enabled=False, rules_text=DEFAULT_RULES_TEXT)
    db.add(setting)
    db.commit()
    db.refresh(setting)
    return setting


def build_points_exchange_settings_response(setting: PointsExchangeSetting) -> PointsExchangeSettingsResponse:
    return PointsExchangeSettingsResponse(
        enabled=setting.enabled,
        rules_text=setting.rules_text or DEFAULT_RULES_TEXT,
        updated_at=setting.updated_at,
    )


def ensure_points_exchange_enabled(db: Session) -> PointsExchangeSetting:
    setting = get_or_create_points_exchange_settings(db)
    if not setting.enabled:
        raise HTTPException(status_code=409, detail="积分商城未开启")
    return setting


def validate_points_exchange_product(product: Product) -> None:
    if product.status != ProductStatus.active:
        raise HTTPException(status_code=400, detail="商品未上架")
    if not product.is_points_exchange_enabled:
        raise HTTPException(status_code=400, detail="商品未启用积分兑换")
    current_time = now_utc()
    if product.points_exchange_start_at and product.points_exchange_start_at > current_time:
        raise HTTPException(status_code=400, detail="兑换活动尚未开始")
    if product.points_exchange_end_at and product.points_exchange_end_at < current_time:
        raise HTTPException(status_code=400, detail="兑换活动已结束")


def points_exchange_stock_cache_key(product_id: int) -> str:
    return f"points:exchange:stock:{product_id}"


def reserve_points_exchange_stock(product: Product, quantity: int) -> bool:
    key = points_exchange_stock_cache_key(product.id)
    try:
        redis_client.setnx(key, int(product.points_exchange_stock))
        remaining = redis_client.decrby(key, quantity)
        if remaining < 0:
            redis_client.incrby(key, quantity)
            return False
        return True
    except Exception:
        return product.points_exchange_stock >= quantity


def release_points_exchange_stock(product_id: int, quantity: int) -> None:
    try:
        redis_client.incrby(points_exchange_stock_cache_key(product_id), quantity)
    except Exception:
        return


def count_customer_exchange_orders(
    db: Session,
    *,
    customer_id: int,
    product_id: int,
    start_at: datetime | None = None,
) -> int:
    stmt = (
        select(func.coalesce(func.sum(OrderItem.quantity), 0))
        .select_from(OrderItem)
        .join(Order, Order.id == OrderItem.order_id)
        .where(
            Order.customer_id == customer_id,
            Order.business_type == OrderBusinessType.points_exchange,
            Order.status != OrderStatus.closed,
            OrderItem.product_id == product_id,
        )
    )
    if start_at is not None:
        stmt = stmt.where(Order.created_at >= start_at)
    return int(db.scalar(stmt) or 0)


def validate_customer_exchange_limits(
    db: Session,
    *,
    customer_id: int,
    product: Product,
    quantity: int,
) -> None:
    if product.points_exchange_user_limit is not None:
        total_exchanged = count_customer_exchange_orders(
            db, customer_id=customer_id, product_id=product.id
        )
        if total_exchanged + quantity > product.points_exchange_user_limit:
            raise HTTPException(status_code=400, detail=f"该商品累计限兑 {product.points_exchange_user_limit} 件")
    if product.points_exchange_daily_limit is not None:
        total_today = count_customer_exchange_orders(
            db,
            customer_id=customer_id,
            product_id=product.id,
            start_at=now_utc() - timedelta(days=1),
        )
        if total_today + quantity > product.points_exchange_daily_limit:
            raise HTTPException(status_code=400, detail=f"该商品每日限兑 {product.points_exchange_daily_limit} 件")
    if product.points_exchange_weekly_limit is not None:
        total_week = count_customer_exchange_orders(
            db,
            customer_id=customer_id,
            product_id=product.id,
            start_at=now_utc() - timedelta(days=7),
        )
        if total_week + quantity > product.points_exchange_weekly_limit:
            raise HTTPException(status_code=400, detail=f"该商品每周限兑 {product.points_exchange_weekly_limit} 件")


def record_points_exchange_visit(db: Session, *, product_id: int, customer_id: int | None) -> None:
    db.add(PointsExchangeVisit(product_id=product_id, customer_id=customer_id))
    db.commit()


def create_points_exchange_order(
    db: Session,
    *,
    current_user: User,
    customer: Customer,
    product_id: int,
    sku_id: int | None,
    quantity: int,
    address_id: int,
    remark: str | None,
) -> Order:
    ensure_points_exchange_enabled(db)
    order_address = resolve_order_address_or_400(db, customer.id, address_id)
    product = get_product_or_404(db, product_id, with_details=True, for_update=True)
    validate_points_exchange_product(product)
    sku = resolve_requested_or_default_sku(product, sku_id)
    if product.stock < quantity or sku.stock < quantity:
        raise HTTPException(status_code=400, detail="商品库存不足")
    if product.points_exchange_stock < quantity:
        raise HTTPException(status_code=400, detail="兑换库存不足")

    validate_customer_exchange_limits(db, customer_id=customer.id, product=product, quantity=quantity)

    points_per_unit = int(product.points_exchange_points or 0)
    if product.points_exchange_price_type in (
        ProductExchangePriceType.points,
        ProductExchangePriceType.money_points,
    ) and points_per_unit <= 0:
        raise HTTPException(status_code=400, detail="商品未配置有效积分价格")

    cash_per_unit = Decimal(str(product.points_exchange_cash_amount or 0))
    if product.points_exchange_price_type == ProductExchangePriceType.money:
        cash_per_unit = Decimal(str(sku.price))
    elif product.points_exchange_price_type == ProductExchangePriceType.points:
        cash_per_unit = Decimal("0")

    points_total = points_per_unit * quantity
    cash_total = (cash_per_unit * quantity).quantize(Decimal("0.01"))
    if customer.points < points_total:
        raise HTTPException(status_code=400, detail=f"积分不足，当前可用积分为 {customer.points}")

    stock_reserved = reserve_points_exchange_stock(product, quantity)
    if not stock_reserved:
        raise HTTPException(status_code=400, detail="兑换库存不足")

    try:
        product_update = db.execute(
            update(Product)
            .where(
                Product.id == product.id,
                Product.stock >= quantity,
                Product.points_exchange_stock >= quantity,
            )
            .values(
                stock=Product.stock - quantity,
                points_exchange_stock=Product.points_exchange_stock - quantity,
                points_exchange_sold_count=Product.points_exchange_sold_count + quantity,
            )
        )
        if product_update.rowcount != 1:
            raise HTTPException(status_code=400, detail="兑换库存不足")
        sku_update = db.execute(
            update(ProductSku)
            .where(ProductSku.id == sku.id, ProductSku.stock >= quantity)
            .values(stock=ProductSku.stock - quantity)
        )
        if sku_update.rowcount != 1:
            raise HTTPException(status_code=400, detail="SKU 库存不足")

        if points_total > 0:
            update_points(
                db=db,
                customer_id=customer.id,
                points_change=-points_total,
                type="spend",
                description=f"积分兑换订单 {product.name}",
                source="points_exchange",
            )

        order = Order(
            order_no=f"PEX-{now_utc().strftime('%Y%m%d%H%M%S')}-{uuid4().hex[:8]}",
            customer_id=customer.id,
            user_id=current_user.id,
            user_address_id=order_address.id,
            business_type=OrderBusinessType.points_exchange,
            status=OrderStatus.pending,
            payment_status=PaymentStatus.success if cash_total <= 0 else PaymentStatus.pending,
            shipping_status=ShippingStatus.unshipped,
            total_amount=cash_total,
            freight_amount=Decimal("0"),
            discount_amount=Decimal("0"),
            payable_amount=cash_total,
            points_amount=points_total,
            cash_amount=cash_total,
            remark=remark or product.points_exchange_description,
            delivery_contact=order_address.contact,
            delivery_phone=order_address.phone,
            delivery_province=order_address.province,
            delivery_city=order_address.city,
            delivery_district=order_address.district,
            delivery_detail=order_address.detail,
            items=[
                OrderItem(
                    product_id=product.id,
                    sku_id=sku.id,
                    product_name=product.name,
                    sku_code=sku.sku_code,
                    sku_image=sku.image or product.cover_image,
                    sku_specs=serialize_sku_specs(sku),
                    unit_price=cash_per_unit,
                    quantity=quantity,
                    subtotal=cash_total,
                )
            ],
        )
        db.add(order)
        db.commit()
        db.refresh(order)
        return order
    except Exception:
        release_points_exchange_stock(product.id, quantity)
        db.rollback()
        raise


def restore_points_exchange_order_resources(db: Session, order: Order) -> None:
    if order.business_type != OrderBusinessType.points_exchange:
        return
    restored_product_ids: set[int] = set()
    for item in order.items:
        product = db.get(Product, item.product_id)
        if product is not None:
            product.stock += item.quantity
            product.points_exchange_stock += item.quantity
            product.points_exchange_sold_count = max(product.points_exchange_sold_count - item.quantity, 0)
            restored_product_ids.add(product.id)
        if item.sku_id is not None:
            sku = db.get(ProductSku, item.sku_id)
            if sku is not None:
                sku.stock += item.quantity
    for product_id in restored_product_ids:
        release_points_exchange_stock(product_id, sum(item.quantity for item in order.items if item.product_id == product_id))
    if order.points_amount > 0:
        update_points(
            db=db,
            customer_id=order.customer_id,
            points_change=order.points_amount,
            type="adjust",
            description=f"兑换订单 {order.order_no} 取消返还积分",
            source="points_exchange_cancel",
        )


def build_points_exchange_dashboard(db: Session) -> PointsExchangeDashboardResponse:
    issued_points_total = int(
        db.scalar(
            select(func.coalesce(func.sum(PointsRecord.points_change), 0)).where(PointsRecord.points_change > 0)
        )
        or 0
    )
    exchanged_points_total = int(
        db.scalar(
            select(func.coalesce(func.sum(Order.points_amount), 0)).where(Order.business_type == OrderBusinessType.points_exchange)
        )
        or 0
    )
    exchange_order_count = int(
        db.scalar(select(func.count(Order.id)).where(Order.business_type == OrderBusinessType.points_exchange)) or 0
    )
    exchange_success_count = int(
        db.scalar(
            select(func.count(Order.id)).where(
                Order.business_type == OrderBusinessType.points_exchange,
                Order.status.in_([OrderStatus.paid, OrderStatus.shipped, OrderStatus.completed]),
            )
        )
        or 0
    )
    visit_count = int(db.scalar(select(func.count(PointsExchangeVisit.id))) or 0)
    conversion_rate = round((exchange_order_count / visit_count) * 100, 2) if visit_count else 0.0

    buckets = [
        ("0-99", 0, 99),
        ("100-499", 100, 499),
        ("500-999", 500, 999),
        ("1000+", 1000, None),
    ]
    total_customers = int(db.scalar(select(func.count(Customer.id))) or 0)
    user_distribution: list[PointsExchangeUserDistributionBucket] = []
    for label, min_points, max_points in buckets:
        conditions = [Customer.points >= min_points]
        if max_points is not None:
            conditions.append(Customer.points <= max_points)
        user_count = int(db.scalar(select(func.count(Customer.id)).where(*conditions)) or 0)
        percentage = round((user_count / total_customers) * 100, 2) if total_customers else 0.0
        user_distribution.append(
            PointsExchangeUserDistributionBucket(
                label=label,
                min_points=min_points,
                max_points=max_points,
                user_count=user_count,
                percentage=percentage,
            )
        )

    top_rows = db.execute(
        select(
            OrderItem.product_id,
            OrderItem.product_name,
            func.coalesce(func.sum(Order.points_amount), 0),
            func.count(func.distinct(Order.id)),
            func.coalesce(func.sum(OrderItem.quantity), 0),
            func.coalesce(func.sum(Order.payable_amount), 0),
        )
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.business_type == OrderBusinessType.points_exchange)
        .group_by(OrderItem.product_id, OrderItem.product_name)
        .order_by(func.coalesce(func.sum(Order.points_amount), 0).desc(), func.count(func.distinct(Order.id)).desc())
        .limit(10)
    ).all()
    top_products = [
        PointsExchangeProductStatistic(
            product_id=int(product_id),
            product_name=product_name,
            exchange_points_total=int(exchange_points_total or 0),
            order_count=int(order_count or 0),
            quantity=int(quantity or 0),
            payable_amount=Decimal(str(payable_amount or 0)),
        )
        for product_id, product_name, exchange_points_total, order_count, quantity, payable_amount in top_rows
    ]

    return PointsExchangeDashboardResponse(
        issued_points_total=issued_points_total,
        exchanged_points_total=exchanged_points_total,
        exchange_order_count=exchange_order_count,
        exchange_success_count=exchange_success_count,
        exchange_conversion_rate=conversion_rate,
        user_distribution=user_distribution,
        top_products=top_products,
    )
