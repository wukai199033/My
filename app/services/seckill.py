from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.entities import (
    Customer,
    Order,
    OrderItem,
    OrderStatus,
    Product,
    ProductSku,
    ProductSkuValue,
    ProductStatus,
    Seckill,
    SeckillStatus,
    User,
)
from app.schemas.marketing import SeckillOrderRequest, SeckillResponse
from app.services.product_catalog import serialize_sku_specs


def get_now() -> datetime:
    return datetime.now(timezone.utc)


def ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def resolve_seckill_status(seckill: Seckill, now: datetime | None = None) -> SeckillStatus:
    current_time = ensure_utc(now or get_now())
    start_time = ensure_utc(seckill.start_time)
    end_time = ensure_utc(seckill.end_time)
    if not seckill.enabled or current_time >= end_time:
        return SeckillStatus.ended
    if current_time < start_time:
        return SeckillStatus.upcoming
    return SeckillStatus.ongoing


def sync_seckill_status(seckill: Seckill, now: datetime | None = None) -> SeckillStatus:
    status = resolve_seckill_status(seckill, now=now)
    if seckill.status != status:
        seckill.status = status
    return status


def validate_seckill_product(product: Product, sku: ProductSku, seckill_price: Decimal) -> None:
    if product.status != ProductStatus.active:
        raise HTTPException(status_code=400, detail="Seckill product must be active")
    if sku.product_id != product.id:
        raise HTTPException(status_code=400, detail="SKU does not belong to the selected product")
    if Decimal(str(sku.price)) < seckill_price:
        raise HTTPException(status_code=400, detail="Seckill price cannot be higher than SKU price")


def build_seckill_response(seckill: Seckill) -> SeckillResponse:
    status = sync_seckill_status(seckill)
    return SeckillResponse(
        id=seckill.id,
        product_id=seckill.product_id,
        sku_id=seckill.sku_id,
        product_name=seckill.product.name,
        product_price=Decimal(str(seckill.sku.price)),
        sku_code=seckill.sku.sku_code,
        sku_image=seckill.sku.image,
        sku_specs=serialize_sku_specs(seckill.sku),
        seckill_price=Decimal(str(seckill.seckill_price)),
        stock=seckill.stock,
        sold=seckill.sold,
        available_stock=max(seckill.stock - seckill.sold, 0),
        limit_per_user=seckill.limit_per_user,
        start_time=seckill.start_time,
        end_time=seckill.end_time,
        status=status,
        enabled=seckill.enabled,
        created_at=seckill.created_at,
        updated_at=seckill.updated_at,
    )


def get_seckill_or_404(db: Session, seckill_id: int, for_update: bool = False) -> Seckill:
    stmt = (
        select(Seckill)
        .options(
            joinedload(Seckill.product),
            joinedload(Seckill.sku)
            .selectinload(ProductSku.value_links)
            .selectinload(ProductSkuValue.spec_value),
        )
        .where(Seckill.id == seckill_id)
    )
    if for_update:
        stmt = stmt.with_for_update()
    seckill = db.scalar(stmt)
    if seckill is None:
        raise HTTPException(status_code=404, detail="Seckill activity not found")
    sync_seckill_status(seckill)
    return seckill


def sum_customer_purchases(db: Session, seckill_id: int, customer_id: int) -> int:
    purchased_quantity = db.scalar(
        select(func.coalesce(func.sum(OrderItem.quantity), 0))
        .join(Order, Order.id == OrderItem.order_id)
        .where(
            Order.seckill_id == seckill_id,
            Order.customer_id == customer_id,
            Order.status != OrderStatus.closed,
        )
    )
    return int(purchased_quantity or 0)


def create_seckill_order(
    db: Session,
    *,
    seckill_id: int,
    payload: SeckillOrderRequest,
    current_user: User,
) -> Order:
    customer = db.get(Customer, payload.customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail=f"Customer {payload.customer_id} not found")

    seckill = get_seckill_or_404(db, seckill_id, for_update=True)
    product = db.scalar(select(Product).where(Product.id == seckill.product_id).with_for_update())
    sku = db.scalar(
        select(ProductSku)
        .options(selectinload(ProductSku.value_links).selectinload(ProductSkuValue.spec_value))
        .where(ProductSku.id == seckill.sku_id)
        .with_for_update()
    )
    if product is None:
        raise HTTPException(status_code=404, detail="Seckill product not found")
    if sku is None:
        raise HTTPException(status_code=404, detail="Seckill SKU not found")

    status = sync_seckill_status(seckill)
    if status == SeckillStatus.upcoming:
        raise HTTPException(status_code=400, detail="Seckill activity has not started yet")
    if status == SeckillStatus.ended:
        raise HTTPException(status_code=400, detail="Seckill activity has ended")

    available_stock = seckill.stock - seckill.sold
    if available_stock < payload.quantity:
        raise HTTPException(status_code=400, detail="Insufficient seckill stock")

    if sku.stock < payload.quantity:
        raise HTTPException(status_code=400, detail=f"Insufficient stock for SKU {sku.sku_code}")

    purchased_quantity = sum_customer_purchases(db, seckill.id, payload.customer_id)
    if purchased_quantity + payload.quantity > seckill.limit_per_user:
        raise HTTPException(status_code=400, detail="Purchase quantity exceeds per-user limit")

    unit_price = Decimal(str(seckill.seckill_price))
    subtotal = unit_price * payload.quantity
    seckill.sold += payload.quantity
    product.stock -= payload.quantity
    sku.stock -= payload.quantity

    order = Order(
        order_no=f"SECKILL-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid4().hex[:6]}",
        customer_id=payload.customer_id,
        user_id=current_user.id,
        seckill_id=seckill.id,
        total_amount=subtotal,
        discount_amount=Decimal("0"),
        payable_amount=subtotal,
        remark=payload.remark or f"Seckill order for activity #{seckill.id}",
        items=[
            OrderItem(
                product_id=product.id,
                sku_id=sku.id,
                product_name=product.name,
                sku_code=sku.sku_code,
                sku_image=sku.image or product.cover_image,
                sku_specs=serialize_sku_specs(sku),
                unit_price=unit_price,
                quantity=payload.quantity,
                subtotal=subtotal,
            )
        ],
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order
