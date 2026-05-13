from __future__ import annotations

from collections import defaultdict

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.entities import CartItem, CartItemStatus, Customer, FavoriteItem, ProductStatus, ProductSku, ProductSkuValue
from app.schemas.favorite import FavoriteBatchMoveResponse, FavoriteItemResponse, FavoriteMoveResult
from app.services.product_catalog import get_product_or_404, get_product_sku_or_404, serialize_sku_specs


def build_favorite_query(customer_id: int):
    return (
        select(FavoriteItem)
        .options(
            selectinload(FavoriteItem.product),
            selectinload(FavoriteItem.sku).selectinload(ProductSku.value_links).selectinload(ProductSkuValue.spec_value),
        )
        .where(FavoriteItem.customer_id == customer_id)
        .order_by(FavoriteItem.updated_at.desc(), FavoriteItem.id.desc())
    )


def build_favorite_item_response(item: FavoriteItem) -> FavoriteItemResponse:
    product = item.product
    sku = item.sku
    return FavoriteItemResponse(
        id=item.id,
        customer_id=item.customer_id,
        product_id=product.id,
        sku_id=sku.id,
        product_name=product.name,
        product_slug=product.slug,
        product_status=product.status.value if hasattr(product.status, "value") else str(product.status),
        cover_image=product.cover_image,
        price=sku.price,
        market_price=sku.market_price,
        stock=sku.stock,
        sku_code=sku.sku_code,
        sku_image=sku.image,
        specs=serialize_sku_specs(sku),
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def get_customer_favorite_items(db: Session, customer_id: int) -> list[FavoriteItem]:
    return db.scalars(build_favorite_query(customer_id)).all()


def add_favorite_item(db: Session, customer_id: int, *, product_id: int, sku_id: int) -> FavoriteItem:
    product = get_product_or_404(db, product_id, with_details=False)
    if product.status != ProductStatus.active:
        raise HTTPException(status_code=400, detail="Product is not active")
    sku = get_product_sku_or_404(db, product_id, sku_id)
    existing = db.scalar(
        select(FavoriteItem).where(
            FavoriteItem.customer_id == customer_id,
            FavoriteItem.product_id == product_id,
            FavoriteItem.sku_id == sku_id,
        )
    )
    if existing is not None:
        return existing
    favorite_item = FavoriteItem(customer_id=customer_id, product_id=product.id, sku_id=sku.id)
    db.add(favorite_item)
    db.commit()
    db.refresh(favorite_item)
    return db.scalar(build_favorite_query(customer_id).where(FavoriteItem.id == favorite_item.id)) or favorite_item


def delete_favorite_item(db: Session, customer_id: int, favorite_item_id: int) -> None:
    favorite_item = db.scalar(
        build_favorite_query(customer_id).where(FavoriteItem.id == favorite_item_id)
    )
    if favorite_item is None:
        raise HTTPException(status_code=404, detail="Favorite item not found")
    db.delete(favorite_item)
    db.commit()


def batch_move_customer_carts_to_favorites(db: Session, customer_ids: list[int]) -> FavoriteBatchMoveResponse:
    unique_customer_ids = list(dict.fromkeys(customer_ids))
    if not unique_customer_ids:
        raise HTTPException(status_code=400, detail="customer_ids cannot be empty")

    existing_customers = db.scalars(select(Customer).where(Customer.id.in_(unique_customer_ids))).all()
    existing_customer_ids = {item.id for item in existing_customers}
    missing_customer_ids = [item for item in unique_customer_ids if item not in existing_customer_ids]
    if missing_customer_ids:
        raise HTTPException(status_code=404, detail=f"Customers not found: {missing_customer_ids}")

    cart_items = db.scalars(
        select(CartItem)
        .where(CartItem.customer_id.in_(unique_customer_ids), CartItem.status == CartItemStatus.cart)
        .order_by(CartItem.customer_id.asc(), CartItem.id.asc())
    ).all()
    if not cart_items:
        raise HTTPException(status_code=400, detail="Selected customers have no cart items")

    favorite_items = db.scalars(
        select(FavoriteItem).where(FavoriteItem.customer_id.in_(unique_customer_ids))
    ).all()
    favorite_keys = {(item.customer_id, item.product_id, item.sku_id) for item in favorite_items}

    moved_by_customer: dict[int, int] = defaultdict(int)
    skipped_by_customer: dict[int, int] = defaultdict(int)
    for cart_item in cart_items:
        favorite_key = (cart_item.customer_id, cart_item.product_id, cart_item.sku_id)
        if favorite_key in favorite_keys:
            skipped_by_customer[cart_item.customer_id] += 1
            db.delete(cart_item)
            continue
        db.add(
            FavoriteItem(
                customer_id=cart_item.customer_id,
                product_id=cart_item.product_id,
                sku_id=cart_item.sku_id,
            )
        )
        favorite_keys.add(favorite_key)
        moved_by_customer[cart_item.customer_id] += 1
        db.delete(cart_item)

    db.commit()
    return FavoriteBatchMoveResponse(
        detail=f"Moved cart items to favorites for {len(unique_customer_ids)} customers",
        items=[
            FavoriteMoveResult(
                customer_id=customer_id,
                moved_count=moved_by_customer[customer_id],
                skipped_existing_count=skipped_by_customer[customer_id],
            )
            for customer_id in unique_customer_ids
        ],
    )
