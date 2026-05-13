from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import FreightBillingType, FreightTemplate, Product
from app.schemas.logistics import FreightRule

DEFAULT_REGION_NAMES = {"default", "默认"}


@dataclass
class FreightItemInput:
    quantity: int
    product_id: int | None = None
    weight: Decimal | None = None


def normalize_decimal(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def get_default_freight_template(db: Session) -> FreightTemplate | None:
    return db.scalar(select(FreightTemplate).where(FreightTemplate.is_default.is_(True)).order_by(FreightTemplate.id.asc()))


def get_default_freight_template_id(db: Session) -> int | None:
    template = get_default_freight_template(db)
    return template.id if template is not None else None


def resolve_effective_freight_template_id(db: Session, template_id: int | None) -> int | None:
    return template_id or get_default_freight_template_id(db)


def match_freight_rule(template: FreightTemplate, province: str, city: str | None = None, district: str | None = None) -> FreightRule:
    normalized_regions = {value.strip() for value in (province, city, district) if isinstance(value, str) and value.strip()}
    default_rule: FreightRule | None = None
    for item in template.rules or []:
        rule = FreightRule.model_validate(item)
        rule_regions = {region.strip() for region in rule.regions if region.strip()}
        if normalized_regions & rule_regions:
            return rule
        if rule_regions & DEFAULT_REGION_NAMES:
            default_rule = rule
    if default_rule is not None:
        return default_rule
    raise HTTPException(status_code=400, detail=f"No freight rule matched destination {province}")


def calculate_rule_amount(rule: FreightRule, metric: Decimal) -> Decimal:
    if metric <= 0:
        return Decimal("0.00")
    if rule.free_shipping:
        return Decimal("0.00")
    assert rule.first_piece is not None
    assert rule.first_price is not None
    assert rule.extra_piece is not None
    assert rule.extra_price is not None
    if metric <= rule.first_piece:
        return normalize_decimal(rule.first_price)
    extra_metric = metric - rule.first_piece
    steps = (extra_metric / rule.extra_piece).to_integral_value(rounding=ROUND_CEILING)
    return normalize_decimal(rule.first_price + (rule.extra_price * steps))


def _resolve_item_weight(db: Session, item: FreightItemInput) -> Decimal:
    if item.weight is not None and item.weight > 0:
        return Decimal(str(item.weight))
    if item.product_id is None:
        raise HTTPException(status_code=400, detail="Weight based freight requires item weight or product_id")
    product = db.get(Product, item.product_id)
    if product is None:
        raise HTTPException(status_code=404, detail=f"Product {item.product_id} not found")
    product_weight = Decimal(str(product.weight or 0))
    if product_weight <= 0:
        raise HTTPException(status_code=400, detail=f"Product {item.product_id} weight is required for weight based freight")
    return product_weight


def calculate_template_metric(
    db: Session,
    template: FreightTemplate,
    items: list[FreightItemInput],
) -> Decimal:
    if not items:
        return Decimal("0.00")
    if template.billing_type == FreightBillingType.by_weight:
        total_weight = Decimal("0")
        for item in items:
            if item.quantity <= 0:
                continue
            total_weight += _resolve_item_weight(db, item) * item.quantity
        return normalize_decimal(total_weight)
    total_piece = sum(max(item.quantity, 0) for item in items)
    return Decimal(str(total_piece))


def calculate_template_freight(
    db: Session,
    template: FreightTemplate,
    *,
    province: str,
    city: str | None = None,
    district: str | None = None,
    items: list[FreightItemInput],
) -> tuple[Decimal, FreightRule]:
    metric = calculate_template_metric(db, template, items)
    rule = match_freight_rule(template, province, city=city, district=district)
    return calculate_rule_amount(rule, metric), rule
