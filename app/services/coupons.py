from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.entities import CouponGoodsScope, CouponTemplateType, Customer, Product, UserCoupon, UserCouponStatus

MONEY_QUANTIZER = Decimal("0.01")


@dataclass
class CouponPricingResult:
    user_coupon: UserCoupon | None
    discount_amount: Decimal
    matched_total: Decimal


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def ensure_aware_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def quantize_money(value: Decimal) -> Decimal:
    return value.quantize(MONEY_QUANTIZER, rounding=ROUND_HALF_UP)


def issue_coupon_instances(
    db: Session,
    *,
    template_id: int,
    customer_ids: list[int],
    quantity_per_user: int,
) -> tuple[int, int]:
    from app.models.entities import CouponTemplate

    template = db.get(CouponTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail="Coupon template not found")
    if not template.enabled:
        raise HTTPException(status_code=400, detail="Coupon template is disabled")
    if not customer_ids:
        raise HTTPException(status_code=400, detail="customer_ids cannot be empty")

    unique_customer_ids = list(dict.fromkeys(customer_ids))
    customers = db.scalars(select(Customer).where(Customer.id.in_(unique_customer_ids))).all()
    customer_map = {customer.id: customer for customer in customers}
    missing_ids = [customer_id for customer_id in unique_customer_ids if customer_id not in customer_map]
    if missing_ids:
        raise HTTPException(status_code=404, detail=f"Customers not found: {missing_ids}")

    issue_increment = len(unique_customer_ids) * quantity_per_user
    if template.total_quantity and template.issued_quantity + issue_increment > template.total_quantity:
        raise HTTPException(status_code=400, detail="Issue count exceeds total quantity")

    valid_from = now_utc()
    expires_at = valid_from + timedelta(days=template.valid_days)

    for customer_id in unique_customer_ids:
        existing_count = db.scalar(
            select(func.count(UserCoupon.id)).where(
                UserCoupon.template_id == template.id,
                UserCoupon.customer_id == customer_id,
            )
        )
        existing_count = int(existing_count or 0)
        if existing_count + quantity_per_user > template.per_user_limit:
            raise HTTPException(
                status_code=400,
                detail=f"Customer {customer_id} exceeds per-user limit for this coupon template",
            )
        for _ in range(quantity_per_user):
            db.add(
                UserCoupon(
                    template_id=template.id,
                    customer_id=customer_id,
                    status=UserCouponStatus.available,
                    valid_from=valid_from,
                    expires_at=expires_at,
                )
            )

    template.issued_quantity += issue_increment
    db.flush()
    return issue_increment, template.issued_quantity


def get_user_coupon_or_404(db: Session, user_coupon_id: int, *, for_update: bool = False) -> UserCoupon:
    stmt = (
        select(UserCoupon)
        .options(joinedload(UserCoupon.template))
        .where(UserCoupon.id == user_coupon_id)
    )
    if for_update:
        stmt = stmt.with_for_update()
    user_coupon = db.scalar(stmt)
    if user_coupon is None:
        raise HTTPException(status_code=404, detail="User coupon not found")
    if user_coupon.status == UserCouponStatus.available and ensure_aware_utc(user_coupon.expires_at) <= now_utc():
        user_coupon.status = UserCouponStatus.expired
        db.flush()
    return user_coupon


def list_customer_coupons(db: Session, customer_id: int, *, status: UserCouponStatus | None = None) -> list[UserCoupon]:
    stmt = (
        select(UserCoupon)
        .options(joinedload(UserCoupon.template))
        .where(UserCoupon.customer_id == customer_id)
        .order_by(UserCoupon.id.desc())
    )
    if status is not None:
        stmt = stmt.where(UserCoupon.status == status)
    coupons = db.scalars(stmt).all()
    current_time = now_utc()
    for coupon in coupons:
        if coupon.status == UserCouponStatus.available and ensure_aware_utc(coupon.expires_at) <= current_time:
            coupon.status = UserCouponStatus.expired
    db.flush()
    return coupons


def calculate_coupon_discount(
    db: Session,
    *,
    customer_id: int,
    user_coupon_id: int | None,
    items: list[tuple[Product, int, Decimal]],
) -> CouponPricingResult:
    total = Decimal("0")
    for _, quantity, unit_price in items:
        total += unit_price * quantity

    if user_coupon_id is None:
        return CouponPricingResult(user_coupon=None, discount_amount=Decimal("0"), matched_total=quantize_money(total))

    user_coupon = get_user_coupon_or_404(db, user_coupon_id, for_update=True)
    template = user_coupon.template

    if user_coupon.customer_id != customer_id:
        raise HTTPException(status_code=400, detail="Coupon does not belong to the selected customer")
    if not template.enabled:
        raise HTTPException(status_code=400, detail="Coupon template is disabled")
    if user_coupon.status != UserCouponStatus.available:
        raise HTTPException(status_code=400, detail="Coupon is not available")

    current_time = now_utc()
    if ensure_aware_utc(user_coupon.valid_from) > current_time:
        raise HTTPException(status_code=400, detail="Coupon is not active yet")
    if ensure_aware_utc(user_coupon.expires_at) <= current_time:
        user_coupon.status = UserCouponStatus.expired
        raise HTTPException(status_code=400, detail="Coupon has expired")

    matched_total = Decimal("0")
    scope_ids = set((template.scope_detail or {}).get("ids") or [])
    for product, quantity, unit_price in items:
        hit = False
        if template.goods_scope == CouponGoodsScope.all:
            hit = True
        elif template.goods_scope == CouponGoodsScope.category:
            hit = product.category_id in scope_ids
        elif template.goods_scope == CouponGoodsScope.products:
            hit = product.id in scope_ids
        if hit:
            matched_total += unit_price * quantity

    matched_total = quantize_money(matched_total)
    if matched_total <= 0:
        raise HTTPException(status_code=400, detail="Coupon does not match any order items")
    if matched_total < Decimal(str(template.min_order_amount)):
        raise HTTPException(status_code=400, detail="Order amount does not meet coupon threshold")

    if template.type == CouponTemplateType.discount:
        discount_amount = Decimal(str(template.value))
    elif template.type == CouponTemplateType.fixed:
        discount_amount = Decimal(str(template.value))
    else:
        discount_amount = matched_total * (Decimal("100") - Decimal(str(template.value))) / Decimal("100")

    discount_amount = min(quantize_money(discount_amount), matched_total)
    return CouponPricingResult(user_coupon=user_coupon, discount_amount=discount_amount, matched_total=matched_total)


def mark_coupon_used(user_coupon: UserCoupon) -> None:
    user_coupon.status = UserCouponStatus.used
    user_coupon.used_at = now_utc()


def release_coupon(user_coupon: UserCoupon | None) -> None:
    if user_coupon is None:
        return
    if user_coupon.status != UserCouponStatus.used:
        return
    if ensure_aware_utc(user_coupon.expires_at) <= now_utc():
        user_coupon.status = UserCouponStatus.expired
        return
    user_coupon.status = UserCouponStatus.available
    user_coupon.used_at = None
