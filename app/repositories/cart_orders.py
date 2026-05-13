from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.entities import CartItem, CartItemStatus, Customer, Product, ProductSku, ProductSkuValue


@dataclass
class CartOrderSummary:
    customer_id: int
    created_at: datetime
    updated_at: datetime


def build_cart_order_summary_stmt(
    *,
    customer_id: int | None = None,
    keyword: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
):
    stmt = (
        select(
            CartItem.customer_id.label("customer_id"),
            func.min(CartItem.created_at).label("created_at"),
            func.max(CartItem.updated_at).label("updated_at"),
        )
        .select_from(CartItem)
        .join(Customer, Customer.id == CartItem.customer_id)
        .join(Product, Product.id == CartItem.product_id)
        .join(ProductSku, ProductSku.id == CartItem.sku_id)
        .where(CartItem.status == CartItemStatus.cart)
        .group_by(CartItem.customer_id)
        .order_by(func.max(CartItem.updated_at).desc(), CartItem.customer_id.desc())
    )
    if customer_id is not None:
        stmt = stmt.where(CartItem.customer_id == customer_id)
    if keyword:
        like_pattern = f"%{keyword}%"
        stmt = stmt.where(
            or_(
                Product.name.ilike(like_pattern),
                ProductSku.sku_code.ilike(like_pattern),
                Customer.name.ilike(like_pattern),
            )
        )
    if start_time is not None:
        stmt = stmt.where(CartItem.updated_at >= start_time)
    if end_time is not None:
        stmt = stmt.where(CartItem.updated_at <= end_time)
    return stmt


def list_cart_order_summaries(
    db: Session,
    *,
    customer_id: int | None = None,
    keyword: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    page: int,
    page_size: int,
) -> tuple[int, list[CartOrderSummary]]:
    stmt = build_cart_order_summary_stmt(
        customer_id=customer_id,
        keyword=keyword,
        start_time=start_time,
        end_time=end_time,
    )
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    rows = db.execute(stmt.offset((page - 1) * page_size).limit(page_size)).mappings().all()
    return total, [
        CartOrderSummary(
            customer_id=int(row["customer_id"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
        for row in rows
    ]


def list_active_cart_items_for_customers(db: Session, customer_ids: Sequence[int]) -> list[CartItem]:
    if not customer_ids:
        return []
    stmt = (
        select(CartItem)
        .options(
            joinedload(CartItem.customer),
            selectinload(CartItem.product),
            selectinload(CartItem.sku).selectinload(ProductSku.value_links).selectinload(ProductSkuValue.spec_value),
        )
        .where(CartItem.customer_id.in_(list(customer_ids)), CartItem.status == CartItemStatus.cart)
        .order_by(CartItem.customer_id.asc(), CartItem.updated_at.desc(), CartItem.id.desc())
    )
    return db.scalars(stmt).all()


def list_active_cart_items_for_customer(db: Session, customer_id: int, *, for_update: bool = False) -> list[CartItem]:
    stmt = (
        select(CartItem)
        .options(
            selectinload(CartItem.product),
            selectinload(CartItem.sku).selectinload(ProductSku.value_links).selectinload(ProductSkuValue.spec_value),
        )
        .where(CartItem.customer_id == customer_id, CartItem.status == CartItemStatus.cart)
        .order_by(CartItem.updated_at.desc(), CartItem.id.desc())
    )
    if for_update:
        stmt = stmt.with_for_update()
    return db.scalars(stmt).all()
