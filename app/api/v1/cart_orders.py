from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_permission
from app.models.entities import User
from app.schemas.cart_order import (
    CartOrderBatchCheckoutRequest,
    CartOrderBatchCheckoutResponse,
    CartOrderBatchDeleteRequest,
    CartOrderQuery,
    CartOrderResponse,
)
from app.schemas.favorite import FavoriteBatchMoveRequest, FavoriteBatchMoveResponse
from app.schemas.pagination import PaginatedResponse
from app.services.cart_orders import CheckoutCartOrderInput, batch_checkout_customer_carts, batch_delete_customer_carts, list_admin_cart_orders
from app.services.favorites import batch_move_customer_carts_to_favorites

router = APIRouter(prefix="/cart-orders", tags=["cart-orders"])


@router.get("", response_model=PaginatedResponse[CartOrderResponse], summary="List cart orders for admin")
def list_cart_orders(
    customer_id: int | None = Query(default=None),
    keyword: str | None = Query(default=None),
    start_time: datetime | None = Query(default=None),
    end_time: datetime | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: User = Depends(require_permission("customer:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[CartOrderResponse]:
    query = CartOrderQuery(
        customer_id=customer_id,
        keyword=keyword,
        start_time=start_time,
        end_time=end_time,
        page=page,
        page_size=page_size,
    )
    total, items = list_admin_cart_orders(
        db,
        customer_id=query.customer_id,
        keyword=query.keyword,
        start_time=query.start_time,
        end_time=query.end_time,
        page=query.page,
        page_size=query.page_size,
    )
    return PaginatedResponse(items=items, total=total, page=query.page, page_size=query.page_size)


@router.post("/batch-delete", response_model=dict[str, str], summary="Batch delete cart orders")
def batch_delete_cart_orders(
    payload: CartOrderBatchDeleteRequest,
    _: User = Depends(require_permission("customer:update")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    deleted_count = batch_delete_customer_carts(db, payload.customer_ids)
    return {"detail": f"Deleted {deleted_count} cart items"}


@router.post("/batch-checkout", response_model=CartOrderBatchCheckoutResponse, summary="Batch checkout cart orders")
def batch_checkout_cart_orders(
    payload: CartOrderBatchCheckoutRequest,
    current_user: User = Depends(require_permission("order:create")),
    db: Session = Depends(get_db),
) -> CartOrderBatchCheckoutResponse:
    results = batch_checkout_customer_carts(
        db,
        [
            CheckoutCartOrderInput(
                customer_id=item.customer_id,
                address_id=item.address_id,
                user_coupon_id=item.user_coupon_id,
                remark=item.remark,
                manager_id=current_user.id,
            )
            for item in payload.items
        ],
    )
    return CartOrderBatchCheckoutResponse(detail=f"Created {len(results)} pending orders", items=results)


@router.post("/batch-move-to-favorites", response_model=FavoriteBatchMoveResponse, summary="Batch move cart orders to favorites")
def batch_move_cart_orders_to_favorites(
    payload: FavoriteBatchMoveRequest,
    _: User = Depends(require_permission("customer:update")),
    db: Session = Depends(get_db),
) -> FavoriteBatchMoveResponse:
    return batch_move_customer_carts_to_favorites(db, payload.customer_ids)
