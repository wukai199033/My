from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_active_user, get_db
from app.models.entities import CartItem, CartItemStatus, Customer, Product, ProductSku, ProductSkuValue, ProductStatus, User
from app.schemas.cart import CartItemCreateRequest, CartItemResponse, CartItemUpdateRequest
from app.services.freight_pricing import get_default_freight_template_id
from app.services.member_levels import sync_customer_member_level
from app.services.product_catalog import serialize_sku_specs

router = APIRouter(prefix="/cart", tags=["cart"])


def resolve_customer_for_user(db: Session, current_user: User) -> Customer:
    filters = []
    if current_user.email:
        filters.append(Customer.email == current_user.email)
    if current_user.phone:
        filters.append(Customer.phone == current_user.phone)
    if not filters:
        raise HTTPException(status_code=400, detail="Current user cannot be mapped to a customer profile")
    customer = db.scalar(select(Customer).where(or_(*filters)).order_by(Customer.id.desc()))
    if customer is None:
        customer = Customer(
            name=current_user.username,
            email=current_user.email,
            phone=current_user.phone,
            tags=["storefront"],
        )
        db.add(customer)
        db.flush()
        sync_customer_member_level(db, customer)
        db.commit()
        db.refresh(customer)
    return customer


def resolve_customer_id_for_user(db: Session, current_user: User) -> int:
    filters = []
    if current_user.email:
        filters.append(Customer.email == current_user.email)
    if current_user.phone:
        filters.append(Customer.phone == current_user.phone)
    if not filters:
        raise HTTPException(status_code=400, detail="Current user cannot be mapped to a customer profile")
    customer_id = db.scalar(select(Customer.id).where(or_(*filters)).order_by(Customer.id.desc()))
    if customer_id is not None:
        return int(customer_id)
    return resolve_customer_for_user(db, current_user).id


def build_cart_query(customer_id: int):
    return (
        select(CartItem)
        .options(
            selectinload(CartItem.product),
            selectinload(CartItem.sku).selectinload(ProductSku.value_links).selectinload(ProductSkuValue.spec_value),
        )
        .where(CartItem.customer_id == customer_id, CartItem.status == CartItemStatus.cart)
        .order_by(CartItem.id.desc())
    )


def build_cart_item_response(item: CartItem, default_freight_template_id: int | None = None) -> CartItemResponse:
    product = item.product
    sku = item.sku
    return CartItemResponse(
        id=item.id,
        product_id=product.id,
        sku_id=sku.id,
        freight_template_id=product.freight_template_id or default_freight_template_id,
        quantity=item.quantity,
        product_name=product.name,
        product_slug=product.slug,
        product_status=product.status.value if hasattr(product.status, "value") else str(product.status),
        cover_image=product.cover_image,
        price=sku.price,
        market_price=sku.market_price,
        weight=product.weight,
        stock=sku.stock,
        sku_code=sku.sku_code,
        sku_image=sku.image,
        specs=serialize_sku_specs(sku),
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def get_customer_cart_items(db: Session, customer_id: int) -> list[CartItem]:
    return db.scalars(build_cart_query(customer_id)).all()


@router.get("", response_model=list[CartItemResponse], summary="List current customer cart items")
def list_cart_items(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> list[CartItemResponse]:
    customer = resolve_customer_for_user(db, current_user)
    default_freight_template_id = get_default_freight_template_id(db)
    return [build_cart_item_response(item, default_freight_template_id) for item in get_customer_cart_items(db, customer.id)]


@router.post("/items", response_model=CartItemResponse, summary="Add an item into current customer cart")
def add_cart_item(
    payload: CartItemCreateRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> CartItemResponse:
    customer = resolve_customer_for_user(db, current_user)
    product = db.get(Product, payload.product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    if product.status != ProductStatus.active:
        raise HTTPException(status_code=400, detail="Only active products can be added to cart")
    sku = db.get(ProductSku, payload.sku_id)
    if sku is None or sku.product_id != product.id:
        raise HTTPException(status_code=404, detail="SKU not found")
    existing = db.scalar(
        select(CartItem).where(
            CartItem.customer_id == customer.id,
            CartItem.product_id == product.id,
            CartItem.sku_id == sku.id,
            CartItem.status == CartItemStatus.cart,
        )
    )
    next_quantity = payload.quantity + (existing.quantity if existing is not None else 0)
    if sku.stock < next_quantity:
        raise HTTPException(status_code=400, detail="Insufficient stock")
    if existing is None:
        existing = CartItem(
            customer_id=customer.id,
            product_id=product.id,
            sku_id=sku.id,
            quantity=payload.quantity,
            status=CartItemStatus.cart,
        )
        db.add(existing)
    else:
        existing.quantity = next_quantity
    db.commit()
    item = db.scalar(build_cart_query(customer.id).where(CartItem.id == existing.id))
    assert item is not None
    return build_cart_item_response(item, get_default_freight_template_id(db))


@router.put("/items/{item_id}", response_model=CartItemResponse, summary="Update current customer cart item quantity")
def update_cart_item(
    item_id: int,
    payload: CartItemUpdateRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> CartItemResponse:
    customer = resolve_customer_for_user(db, current_user)
    item = db.scalar(build_cart_query(customer.id).where(CartItem.id == item_id))
    if item is None:
        raise HTTPException(status_code=404, detail="Cart item not found")
    if item.sku.stock < payload.quantity:
        raise HTTPException(status_code=400, detail="Insufficient stock")
    item.quantity = payload.quantity
    db.commit()
    refreshed = db.scalar(build_cart_query(customer.id).where(CartItem.id == item.id))
    assert refreshed is not None
    return build_cart_item_response(refreshed, get_default_freight_template_id(db))


@router.delete("/items/{item_id}", response_model=dict[str, str], summary="Remove current customer cart item")
def delete_cart_item(
    item_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    customer = resolve_customer_for_user(db, current_user)
    item = db.scalar(
        select(CartItem).where(CartItem.id == item_id, CartItem.customer_id == customer.id, CartItem.status == CartItemStatus.cart)
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Cart item not found")
    db.delete(item)
    db.commit()
    return {"detail": "Cart item deleted"}


@router.post("/clear", response_model=dict[str, str], summary="Clear current customer cart")
def clear_cart(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    customer = resolve_customer_for_user(db, current_user)
    for item in db.scalars(select(CartItem).where(CartItem.customer_id == customer.id, CartItem.status == CartItemStatus.cart)).all():
        db.delete(item)
    db.commit()
    return {"detail": "Cart cleared"}
