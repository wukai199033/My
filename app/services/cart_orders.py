from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.api.v1.cart import build_cart_item_response
from app.models.entities import CartItem, CartItemStatus, Customer, Order, OrderItem, OrderStatus, Product, ProductStatus, ProductSku
from app.repositories.cart_orders import list_active_cart_items_for_customer, list_active_cart_items_for_customers, list_cart_order_summaries
from app.schemas.cart_order import (
    CartOrderBatchCheckoutResult,
    CartOrderResponse,
    CartOrderUserSnapshot,
)
from app.services.coupons import calculate_coupon_discount, quantize_money
from app.services.product_catalog import serialize_sku_specs
from app.services.user_addresses import resolve_order_address_or_400


def mask_phone(value: str | None) -> str | None:
    if not value or len(value) < 7:
        return value
    return f"{value[:3]}****{value[-4:]}"


def mask_email(value: str | None) -> str | None:
    if not value or "@" not in value:
        return value
    local_part, domain = value.split("@", 1)
    if len(local_part) <= 2:
        masked_local = f"{local_part[:1]}***"
    else:
        masked_local = f"{local_part[:2]}***"
    return f"{masked_local}@{domain}"


def build_cart_order_response(customer: Customer, items: list[CartItem], *, created_at, updated_at) -> CartOrderResponse:
    total_quantity = sum(item.quantity for item in items)
    item_responses = []
    total_amount = Decimal("0")
    for item in items:
        cart_item = build_cart_item_response(item)
        subtotal = quantize_money(Decimal(str(cart_item.price)) * item.quantity)
        total_amount += subtotal
        item_responses.append(
            {
                "id": cart_item.id,
                "product_id": cart_item.product_id,
                "sku_id": cart_item.sku_id,
                "quantity": cart_item.quantity,
                "product_name": cart_item.product_name,
                "product_slug": cart_item.product_slug,
                "product_status": cart_item.product_status,
                "cover_image": cart_item.cover_image,
                "unit_price": cart_item.price,
                "market_price": cart_item.market_price,
                "subtotal": subtotal,
                "stock": cart_item.stock,
                "sku_code": cart_item.sku_code,
                "sku_image": cart_item.sku_image,
                # Cart order schema uses a sibling response model, so normalize nested
                # spec items to plain dicts before handing them to Pydantic.
                "specs": [spec.model_dump() if hasattr(spec, "model_dump") else spec for spec in cart_item.specs],
                "created_at": cart_item.created_at,
                "updated_at": cart_item.updated_at,
            }
        )

    return CartOrderResponse(
        customer_id=customer.id,
        created_at=created_at,
        updated_at=updated_at,
        total_quantity=total_quantity,
        total_amount=quantize_money(total_amount),
        user=CartOrderUserSnapshot(
            customer_id=customer.id,
            customer_name=customer.name,
            email=mask_email(customer.email),
            phone=mask_phone(customer.phone),
        ),
        items=item_responses,
    )


def list_admin_cart_orders(
    db: Session,
    *,
    customer_id: int | None,
    keyword: str | None,
    start_time,
    end_time,
    page: int,
    page_size: int,
) -> tuple[int, list[CartOrderResponse]]:
    total, summaries = list_cart_order_summaries(
        db,
        customer_id=customer_id,
        keyword=keyword,
        start_time=start_time,
        end_time=end_time,
        page=page,
        page_size=page_size,
    )
    customer_ids = [item.customer_id for item in summaries]
    cart_items = list_active_cart_items_for_customers(db, customer_ids)
    items_by_customer: dict[int, list[CartItem]] = defaultdict(list)
    for item in cart_items:
        items_by_customer[item.customer_id].append(item)

    responses: list[CartOrderResponse] = []
    for summary in summaries:
        items = items_by_customer.get(summary.customer_id, [])
        if not items:
            continue
        customer = items[0].customer
        responses.append(
            build_cart_order_response(customer, items, created_at=summary.created_at, updated_at=summary.updated_at)
        )
    return total, responses


@dataclass
class CheckoutCartOrderInput:
    customer_id: int
    address_id: int | None = None
    user_coupon_id: int | None = None
    remark: str | None = None
    manager_id: int | None = None


def checkout_customer_cart(db: Session, payload: CheckoutCartOrderInput) -> Order:
    customer = db.get(Customer, payload.customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail=f"Customer {payload.customer_id} not found")

    cart_items = list_active_cart_items_for_customer(db, payload.customer_id, for_update=True)
    if not cart_items:
        raise HTTPException(status_code=400, detail=f"Customer {payload.customer_id} has no cart items")

    order_address = resolve_order_address_or_400(db, payload.customer_id, payload.address_id)
    total = Decimal("0")
    product_selections: list[tuple[Product, int, Decimal]] = []
    order_items: list[OrderItem] = []
    for cart_item in cart_items:
        product = cart_item.product
        sku = cart_item.sku
        if product.status != ProductStatus.active:
            raise HTTPException(status_code=400, detail=f"Product {product.id} is not active")
        if sku.stock < cart_item.quantity:
            raise HTTPException(status_code=400, detail=f"Insufficient stock for SKU {sku.sku_code}")
        unit_price = Decimal(str(sku.price))
        subtotal = unit_price * cart_item.quantity
        total += subtotal
        product_selections.append((product, cart_item.quantity, unit_price))
        order_items.append(
            OrderItem(
                product_id=product.id,
                sku_id=sku.id,
                product_name=product.name,
                sku_code=sku.sku_code,
                sku_image=sku.image or product.cover_image,
                sku_specs=serialize_sku_specs(sku),
                unit_price=unit_price,
                quantity=cart_item.quantity,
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
    for cart_item in cart_items:
        sku = db.get(ProductSku, cart_item.sku_id)
        if sku is not None:
            sku.stock -= cart_item.quantity

    payable_amount = total - coupon_pricing.discount_amount
    if payable_amount < 0:
        payable_amount = Decimal("0")

    order = Order(
        order_no=f"ORD-{payload.customer_id}-{uuid4().hex[:12]}",
        customer_id=payload.customer_id,
        user_id=payload.manager_id,
        user_coupon_id=payload.user_coupon_id,
        total_amount=total,
        discount_amount=coupon_pricing.discount_amount,
        payable_amount=payable_amount,
        remark=payload.remark,
        delivery_contact=order_address.contact,
        delivery_phone=order_address.phone,
        delivery_province=order_address.province,
        delivery_city=order_address.city,
        delivery_district=order_address.district,
        delivery_detail=order_address.detail,
        items=order_items,
        status=OrderStatus.pending,
    )
    if coupon_pricing.user_coupon is not None:
        from app.services.coupons import mark_coupon_used

        mark_coupon_used(coupon_pricing.user_coupon)
        coupon_pricing.user_coupon.template.used_quantity += 1
    db.add(order)
    db.flush()
    for cart_item in cart_items:
        cart_item.status = CartItemStatus.checked_out
        cart_item.checkout_order_id = order.id
    return order


def batch_checkout_customer_carts(db: Session, payloads: list[CheckoutCartOrderInput]) -> list[CartOrderBatchCheckoutResult]:
    seen_customer_ids: set[int] = set()
    results: list[CartOrderBatchCheckoutResult] = []
    for payload in payloads:
        if payload.customer_id in seen_customer_ids:
            raise HTTPException(status_code=400, detail=f"Duplicate customer_id: {payload.customer_id}")
        seen_customer_ids.add(payload.customer_id)
        order = checkout_customer_cart(db, payload)
        results.append(
            CartOrderBatchCheckoutResult(
                customer_id=payload.customer_id,
                order_id=order.id,
                order_no=order.order_no,
                payable_amount=order.payable_amount,
            )
        )
    db.commit()
    return results


def batch_delete_customer_carts(db: Session, customer_ids: list[int]) -> int:
    unique_customer_ids = list(dict.fromkeys(customer_ids))
    cart_items = list_active_cart_items_for_customers(db, unique_customer_ids)
    deleted_count = 0
    for cart_item in cart_items:
        db.delete(cart_item)
        deleted_count += 1
    db.commit()
    return deleted_count
