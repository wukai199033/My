from __future__ import annotations

from fastapi import HTTPException, Request
from sqlalchemy.orm import Session

from app.models.entities import Order, OrderBusinessType, OrderStatus, Product, ProductSku, User
from app.services.audit_logs import write_audit_log
from app.services.coupons import release_coupon
from app.services.points_exchange import restore_points_exchange_order_resources


def close_order_with_release(
    db: Session,
    *,
    order: Order,
    actor: User | None = None,
    request: Request | None = None,
    reason: str = "关闭订单",
    action: str = "order.close",
) -> Order:
    if order.status == OrderStatus.closed:
        return order
    if order.status != OrderStatus.pending:
        raise HTTPException(status_code=400, detail="Only pending orders can be closed")

    if order.business_type == OrderBusinessType.points_exchange:
        restore_points_exchange_order_resources(db, order)
    else:
        for item in order.items:
            product = db.get(Product, item.product_id)
            if product is not None:
                product.stock += item.quantity
            if item.sku_id is not None:
                sku = db.get(ProductSku, item.sku_id)
                if sku is not None:
                    sku.stock += item.quantity

    if order.user_coupon is not None:
        release_coupon(order.user_coupon)
        if order.user_coupon.status.value == "available" and order.user_coupon.template.used_quantity > 0:
            order.user_coupon.template.used_quantity -= 1
    if order.seckill is not None:
        order.seckill.sold = max(order.seckill.sold - sum(item.quantity for item in order.items), 0)

    order.status = OrderStatus.closed
    write_audit_log(
        db,
        actor=actor,
        action=action,
        target_type="order",
        target_id=order.id,
        request=request,
        reason=reason,
        detail={
            "order_id": order.id,
            "order_no": order.order_no,
            "customer_id": order.customer_id,
            "user_id": order.user_id,
        },
    )
    return order
