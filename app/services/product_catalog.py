from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.entities import (
    CouponGoodsScope,
    CouponTemplate,
    CouponTemplateType,
    Product,
    ProductSpec,
    ProductSpecValue,
    ProductSku,
    ProductSkuValue,
    Seckill,
    SeckillStatus,
)
from app.schemas.product import (
    ProductDetailResponse,
    ProductPromotionPreview,
    ProductResponse,
    ProductSeckillPreview,
    ProductSkuPayload,
    ProductSkuResponse,
    ProductSkuSpecOptionResponse,
    ProductSpecPayload,
    ProductSpecResponse,
    ProductSpecValueResponse,
)
from app.services.freight_pricing import get_default_freight_template_id


PRODUCT_DETAIL_OPTIONS = (
    selectinload(Product.specs).selectinload(ProductSpec.values),
    selectinload(Product.skus).selectinload(ProductSku.value_links).selectinload(ProductSkuValue.spec_value),
)


def get_product_or_404(db: Session, product_id: int, *, with_details: bool = False, for_update: bool = False) -> Product:
    if with_details or for_update:
        stmt = select(Product).where(Product.id == product_id)
        if with_details or for_update:
            stmt = stmt.options(*PRODUCT_DETAIL_OPTIONS)
        if for_update:
            stmt = stmt.with_for_update()
        product = db.scalar(stmt)
    else:
        product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


def get_product_sku_or_404(db: Session, product_id: int, sku_id: int, *, for_update: bool = False) -> ProductSku:
    stmt = (
        select(ProductSku)
        .options(selectinload(ProductSku.value_links).selectinload(ProductSkuValue.spec_value))
        .where(ProductSku.id == sku_id, ProductSku.product_id == product_id)
    )
    if for_update:
        stmt = stmt.with_for_update()
    sku = db.scalar(stmt)
    if sku is None:
        raise HTTPException(status_code=404, detail="SKU not found")
    return sku


def resolve_requested_or_default_sku(product: Product, sku_id: int | None = None) -> ProductSku:
    if sku_id is None:
        sku = next((item for item in product.skus if item.is_default), None) or (product.skus[0] if product.skus else None)
        if sku is None:
            raise HTTPException(status_code=400, detail="Product has no SKU configured")
        return sku
    for sku in product.skus:
        if sku.id == sku_id:
            return sku
    raise HTTPException(status_code=404, detail="SKU not found")


def serialize_sku_specs(sku: ProductSku) -> list[dict[str, int | str]]:
    specs: list[dict[str, int | str]] = []
    sorted_links = sorted(
        sku.value_links,
        key=lambda item: (
            item.spec_value.spec.sort_order,
            item.spec_value.sort_order,
            item.spec_value.id,
        ),
    )
    for link in sorted_links:
        spec_value = link.spec_value
        specs.append(
            {
                "spec_id": spec_value.spec.id,
                "spec_name": spec_value.spec.name,
                "spec_value_id": spec_value.id,
                "spec_value": spec_value.value,
            }
        )
    return specs


def build_product_summary_response(product: Product, default_freight_template_id: int | None = None) -> ProductResponse:
    response = ProductResponse.model_validate(product)
    return response.model_copy(
        update={
            "sku_count": len(product.skus),
            "freight_template_id": product.freight_template_id or default_freight_template_id,
        }
    )


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _discounted_price(base_price: Decimal, template: CouponTemplate) -> Decimal:
    if template.type == CouponTemplateType.rate:
        return max(Decimal("0"), (base_price * Decimal(str(template.value)) / Decimal("100")).quantize(Decimal("0.01")))
    return max(Decimal("0"), (base_price - Decimal(str(template.value))).quantize(Decimal("0.01")))


def _format_money_text(value: Decimal) -> str:
    return format(value.quantize(Decimal("0.01")), "f").rstrip("0").rstrip(".")


def _promotion_badge_text(template: CouponTemplate) -> str:
    value = Decimal(str(template.value))
    if template.type == CouponTemplateType.rate:
        return f"{_format_money_text(value)}折券"
    if Decimal(str(template.min_order_amount or 0)) > 0:
        return f"满{_format_money_text(Decimal(str(template.min_order_amount)))}减{_format_money_text(value)}"
    return f"立减{_format_money_text(value)}"


def build_product_marketing_preview_map(db: Session, products: list[Product]) -> dict[int, dict[str, ProductPromotionPreview | ProductSeckillPreview | None]]:
    if not products:
        return {}
    product_ids = [product.id for product in products]
    product_map = {product.id: product for product in products}
    preview_map: dict[int, dict[str, ProductPromotionPreview | ProductSeckillPreview | None]] = {
        product.id: {"promotion_preview": None, "seckill_preview": None}
        for product in products
    }

    coupon_templates = db.scalars(
        select(CouponTemplate).where(
            CouponTemplate.enabled.is_(True),
            CouponTemplate.goods_scope.in_([CouponGoodsScope.products, CouponGoodsScope.category]),
        )
    ).all()
    for product in products:
        matched_templates = []
        for template in coupon_templates:
            scope_ids = set((template.scope_detail or {}).get("ids") or [])
            if template.goods_scope == CouponGoodsScope.products and product.id not in scope_ids:
                continue
            if template.goods_scope == CouponGoodsScope.category and product.category_id not in scope_ids:
                continue
            matched_templates.append(template)
        if not matched_templates:
            continue
        best_template = min(
            matched_templates,
            key=lambda template: _discounted_price(Decimal(str(product.price)), template),
        )
        discounted_price = _discounted_price(Decimal(str(product.price)), best_template)
        preview_map[product.id]["promotion_preview"] = ProductPromotionPreview(
            template_id=best_template.id,
            template_name=best_template.name,
            goods_scope=best_template.goods_scope,
            template_type=best_template.type,
            value=Decimal(str(best_template.value)),
            min_order_amount=Decimal(str(best_template.min_order_amount)),
            badge_text=_promotion_badge_text(best_template),
            discount_label=f"优惠价 {_format_money_text(discounted_price)}",
            discounted_price=discounted_price,
        )

    now = _now_utc()
    seckill_stmt = select(Seckill).where(
        Seckill.enabled.is_(True),
        Seckill.product_id.in_(product_ids),
        Seckill.end_time > now,
    )
    seckills = db.scalars(seckill_stmt).all()
    for activity in seckills:
        current = preview_map.get(activity.product_id, {}).get("seckill_preview")
        candidate = ProductSeckillPreview(
            activity_id=activity.id,
            status=activity.status,
            label="秒杀特价" if activity.status == SeckillStatus.ongoing else "即将秒杀",
            seckill_price=Decimal(str(activity.seckill_price)),
            original_price=Decimal(str(product_map[activity.product_id].price)),
            start_time=activity.start_time,
            end_time=activity.end_time,
        )
        if current is None or candidate.seckill_price < current.seckill_price:
            preview_map[activity.product_id]["seckill_preview"] = candidate
    return preview_map


def build_product_detail_response(product: Product, default_freight_template_id: int | None = None) -> ProductDetailResponse:
    base = build_product_summary_response(product, default_freight_template_id)
    spec_responses = [
        ProductSpecResponse(
            id=spec.id,
            name=spec.name,
            sort_order=spec.sort_order,
            values=[
                ProductSpecValueResponse(id=value.id, value=value.value, sort_order=value.sort_order)
                for value in sorted(spec.values, key=lambda item: (item.sort_order, item.id))
            ],
        )
        for spec in sorted(product.specs, key=lambda item: (item.sort_order, item.id))
    ]
    sku_responses = [
        ProductSkuResponse(
            id=sku.id,
            product_id=sku.product_id,
            sku_code=sku.sku_code,
            title=sku.title,
            price=Decimal(str(sku.price)),
            market_price=Decimal(str(sku.market_price)) if sku.market_price is not None else None,
            stock=sku.stock,
            image=sku.image,
            is_default=sku.is_default,
            spec_value_ids=[item["spec_value_id"] for item in serialize_sku_specs(sku)],
            specs=[ProductSkuSpecOptionResponse(**item) for item in serialize_sku_specs(sku)],
        )
        for sku in sorted(product.skus, key=lambda item: item.id)
    ]
    return ProductDetailResponse(**base.model_dump(), specs=spec_responses, skus=sku_responses)


def sync_product_catalog(db: Session, product: Product, specs_payload: list[ProductSpecPayload], skus_payload: list[ProductSkuPayload]) -> None:
    product.specs.clear()
    product.skus.clear()
    db.flush()

    spec_value_by_id: dict[int, ProductSpecValue] = {}
    spec_value_by_name: dict[tuple[str, str], ProductSpecValue] = {}
    created_specs: list[ProductSpec] = []
    seen_spec_names: set[str] = set()

    for spec_index, spec_payload in enumerate(specs_payload):
        spec_name = spec_payload.name.strip()
        if not spec_name:
            raise HTTPException(status_code=400, detail="Spec name cannot be empty")
        if spec_name in seen_spec_names:
            raise HTTPException(status_code=400, detail=f"Duplicate spec name: {spec_name}")
        seen_spec_names.add(spec_name)
        created_spec = ProductSpec(product=product, name=spec_name, sort_order=spec_payload.sort_order or spec_index)
        seen_values: set[str] = set()
        for value_index, value_payload in enumerate(spec_payload.values):
            spec_value_text = value_payload.value.strip()
            if not spec_value_text:
                raise HTTPException(status_code=400, detail="Spec value cannot be empty")
            if spec_value_text in seen_values:
                raise HTTPException(status_code=400, detail=f"Duplicate spec value: {spec_name}/{spec_value_text}")
            seen_values.add(spec_value_text)
            created_value = ProductSpecValue(value=spec_value_text, sort_order=value_payload.sort_order or value_index)
            created_spec.values.append(created_value)
        if not created_spec.values:
            raise HTTPException(status_code=400, detail=f"Spec {spec_name} must contain at least one value")
        created_specs.append(created_spec)
        product.specs.append(created_spec)

    db.flush()

    for spec in created_specs:
        for value in spec.values:
            spec_value_by_id[value.id] = value
            spec_value_by_name[(spec.name, value.value)] = value

    sku_payloads = skus_payload
    if not sku_payloads:
        sku_payloads = [
            ProductSkuPayload(
                sku_code=None,
                title="默认规格",
                price=Decimal(str(product.price)),
                market_price=Decimal(str(product.market_price)) if product.market_price is not None else None,
                stock=product.stock,
                image=product.cover_image,
                spec_value_ids=[],
                specs=[],
            )
        ]

    seen_sku_codes: set[str] = set()
    created_skus: list[ProductSku] = []
    for sku_index, sku_payload in enumerate(sku_payloads):
        resolved_values: list[ProductSpecValue] = []
        if sku_payload.spec_value_ids:
            for spec_value_id in sku_payload.spec_value_ids:
                spec_value = spec_value_by_id.get(spec_value_id)
                if spec_value is None:
                    raise HTTPException(status_code=400, detail=f"Invalid spec value id: {spec_value_id}")
                resolved_values.append(spec_value)
        elif sku_payload.specs:
            for selected in sku_payload.specs:
                spec_value = spec_value_by_name.get((selected.spec_name.strip(), selected.spec_value.strip()))
                if spec_value is None:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Invalid SKU spec combination: {selected.spec_name}/{selected.spec_value}",
                    )
                resolved_values.append(spec_value)

        if len(resolved_values) != len(created_specs):
            if created_specs:
                raise HTTPException(status_code=400, detail="Each SKU must map exactly one value for every spec")
            resolved_values = []

        if created_specs:
            spec_ids = {item.spec_id for item in resolved_values}
            if len(spec_ids) != len(created_specs):
                raise HTTPException(status_code=400, detail="Each SKU must contain unique spec values")

        sku_code = (sku_payload.sku_code or "").strip() or f"{product.slug.upper().replace('-', '_')}-{uuid4().hex[:8]}"
        if sku_code in seen_sku_codes:
            raise HTTPException(status_code=400, detail=f"Duplicate SKU code: {sku_code}")
        seen_sku_codes.add(sku_code)

        title = sku_payload.title
        if not title:
            title = " / ".join(item.value for item in sorted(resolved_values, key=lambda value: (value.spec.sort_order, value.sort_order)))
        created_sku = ProductSku(
            product=product,
            sku_code=sku_code,
            title=title or "默认规格",
            price=sku_payload.price,
            market_price=sku_payload.market_price,
            stock=sku_payload.stock,
            image=sku_payload.image,
            is_default=not created_specs and sku_index == 0,
        )
        created_sku.value_links = [ProductSkuValue(spec_value=item) for item in resolved_values]
        created_skus.append(created_sku)
        product.skus.append(created_sku)

    if not created_skus:
        raise HTTPException(status_code=400, detail="At least one SKU is required")

    product.price = min(Decimal(str(item.price)) for item in created_skus)
    market_prices = [Decimal(str(item.market_price)) for item in created_skus if item.market_price is not None]
    product.market_price = max(market_prices) if market_prices else None
    product.stock = sum(item.stock for item in created_skus)
    primary_image = next((item.image for item in created_skus if item.image), None)
    if primary_image:
        product.cover_image = primary_image
