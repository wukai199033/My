from __future__ import annotations

from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_db, require_permission
from app.api.v1.uploads import build_product_image_upload_credentials
from app.models.entities import Product, ProductCategory, User
from app.schemas.pagination import PaginatedResponse
from app.schemas.product import (
    ProductCategoryCreate,
    ProductCategoryResponse,
    ProductCategoryUpdate,
    ProductCreate,
    ProductDetailResponse,
    ProductResponse,
    ProductUpdate,
    StockAdjustRequest,
)
from app.services.product_catalog import (
    PRODUCT_DETAIL_OPTIONS,
    build_product_detail_response,
    build_product_marketing_preview_map,
    build_product_summary_response,
    get_product_or_404,
    sync_product_catalog,
)
from app.services.freight_pricing import get_default_freight_template_id
from app.utils.pagination import apply_sorting, paginate_query

router = APIRouter(prefix="/products", tags=["products"])
category_router = APIRouter(prefix="/product-categories", tags=["product-categories"])
public_category_router = APIRouter(prefix="/categories", tags=["product-categories"])


def get_category_or_404(db: Session, category_id: int) -> ProductCategory:
    category = db.get(ProductCategory, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")
    return category


def list_category_entities(db: Session) -> list[ProductCategory]:
    return db.scalars(select(ProductCategory).order_by(ProductCategory.sort_order.asc(), ProductCategory.id.asc())).all()


def build_category_response(
    category: ProductCategory,
    *,
    product_count: int | None = None,
    children: list[ProductCategoryResponse] | None = None,
) -> ProductCategoryResponse:
    return ProductCategoryResponse(
        id=category.id,
        name=category.name,
        code=category.code,
        description=category.description,
        parent_id=category.parent_id,
        sort_order=category.sort_order,
        product_count=product_count,
        children=children or [],
    )


def build_category_tree(
    categories: list[ProductCategory],
    *,
    product_count_map: dict[int, int] | None = None,
) -> list[ProductCategoryResponse]:
    nodes = {
        category.id: build_category_response(category, product_count=(product_count_map or {}).get(category.id))
        for category in categories
    }
    roots: list[ProductCategoryResponse] = []
    for category in categories:
        node = nodes[category.id]
        if category.parent_id and category.parent_id in nodes:
            nodes[category.parent_id].children.append(node)
        else:
            roots.append(node)
    return roots


def validate_category_parent(
    db: Session,
    parent_id: int | None,
    *,
    current_category_id: int | None = None,
) -> ProductCategory | None:
    if parent_id is None:
        return None
    if current_category_id is not None and parent_id == current_category_id:
        raise HTTPException(status_code=400, detail="Category cannot be its own parent")
    parent = get_category_or_404(db, parent_id)
    ancestor = parent
    while ancestor.parent_id is not None:
        if current_category_id is not None and ancestor.parent_id == current_category_id:
            raise HTTPException(status_code=400, detail="Category parent would create a cycle")
        ancestor = get_category_or_404(db, ancestor.parent_id)
    return parent


def validate_category_uniqueness(
    db: Session,
    *,
    name: str | None = None,
    code: str | None = None,
    exclude_category_id: int | None = None,
) -> None:
    conditions = []
    if name is not None:
        conditions.append(ProductCategory.name == name)
    if code is not None:
        conditions.append(ProductCategory.code == code)
    if not conditions:
        return
    stmt = select(ProductCategory).where(or_(*conditions))
    if exclude_category_id is not None:
        stmt = stmt.where(ProductCategory.id != exclude_category_id)
    duplicate = db.scalar(stmt)
    if duplicate is not None:
        raise HTTPException(status_code=409, detail="Category name or code already exists")


def parse_id_list(raw_value: str | None) -> list[int]:
    if not raw_value:
        return []
    parsed_ids: list[int] = []
    for item in raw_value.split(","):
        normalized = item.strip()
        if not normalized:
            continue
        try:
            parsed_ids.append(int(normalized))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=f"Invalid ID value: {normalized}") from exc
    return list(dict.fromkeys(parsed_ids))


def build_category_product_count_map(db: Session, category_ids: list[int] | None = None) -> dict[int, int]:
    stmt = (
        select(Product.category_id, func.count(Product.id))
        .where(Product.category_id.is_not(None), Product.status == "active")
        .group_by(Product.category_id)
    )
    if category_ids:
        stmt = stmt.where(Product.category_id.in_(category_ids))
    rows = db.execute(stmt).all()
    return {int(category_id): int(product_count) for category_id, product_count in rows if category_id is not None}


@category_router.get("", response_model=list[ProductCategoryResponse], summary="List product categories")
def list_categories(
    _: User = Depends(require_permission("product_category:read")),
    db: Session = Depends(get_db),
) -> list[ProductCategoryResponse]:
    return [build_category_response(category) for category in list_category_entities(db)]


@category_router.get("/tree", response_model=list[ProductCategoryResponse], summary="List product categories as a tree")
def list_category_tree(
    _: User = Depends(require_permission("product_category:read")),
    db: Session = Depends(get_db),
) -> list[ProductCategoryResponse]:
    return build_category_tree(list_category_entities(db))


@category_router.get("/{category_id}", response_model=ProductCategoryResponse, summary="Get product category detail")
def get_category(
    category_id: int,
    _: User = Depends(require_permission("product_category:read")),
    db: Session = Depends(get_db),
) -> ProductCategoryResponse:
    return build_category_response(get_category_or_404(db, category_id))


@public_category_router.get("", response_model=list[ProductCategoryResponse], summary="List product categories for storefront")
def list_public_categories(
    ids: str | None = Query(default=None),
    include_product_count: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[ProductCategoryResponse]:
    requested_ids = set(parse_id_list(ids))
    categories = list_category_entities(db)
    if requested_ids:
        categories = [category for category in categories if category.id in requested_ids]
    product_count_map = build_category_product_count_map(db, [category.id for category in categories]) if include_product_count else {}
    return [build_category_response(category, product_count=product_count_map.get(category.id)) for category in categories]


@public_category_router.get("/tree", response_model=list[ProductCategoryResponse], summary="List product categories tree for storefront")
def list_public_category_tree(
    include_product_count: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[ProductCategoryResponse]:
    categories = list_category_entities(db)
    product_count_map = build_category_product_count_map(db, [category.id for category in categories]) if include_product_count else {}
    return build_category_tree(categories, product_count_map=product_count_map)


@category_router.post("", response_model=ProductCategoryResponse, summary="Create a product category")
def create_category(
    payload: ProductCategoryCreate,
    _: User = Depends(require_permission("product_category:create")),
    db: Session = Depends(get_db),
) -> ProductCategoryResponse:
    validate_category_parent(db, payload.parent_id)
    validate_category_uniqueness(db, name=payload.name, code=payload.code)
    category = ProductCategory(
        name=payload.name,
        code=payload.code,
        description=payload.description,
        parent_id=payload.parent_id,
        sort_order=payload.sort_order,
    )
    db.add(category)
    db.commit()
    db.refresh(category)
    return build_category_response(category)


@category_router.put("/{category_id}", response_model=ProductCategoryResponse, summary="Update a product category")
def update_category(
    category_id: int,
    payload: ProductCategoryUpdate,
    _: User = Depends(require_permission("product_category:update")),
    db: Session = Depends(get_db),
) -> ProductCategoryResponse:
    category = get_category_or_404(db, category_id)
    updates = payload.model_dump(exclude_unset=True)
    if "parent_id" in updates:
        validate_category_parent(db, updates["parent_id"], current_category_id=category_id)
    validate_category_uniqueness(
        db,
        name=updates.get("name"),
        code=updates.get("code"),
        exclude_category_id=category_id,
    )
    for key, value in updates.items():
        setattr(category, key, value)
    db.commit()
    db.refresh(category)
    return build_category_response(category)


@category_router.delete("/{category_id}", status_code=204, response_class=Response, summary="Delete a product category")
def delete_category(
    category_id: int,
    _: User = Depends(require_permission("product_category:delete")),
    db: Session = Depends(get_db),
) -> Response:
    category = get_category_or_404(db, category_id)
    child_exists = db.scalar(select(ProductCategory.id).where(ProductCategory.parent_id == category_id).limit(1))
    if child_exists is not None:
        raise HTTPException(status_code=409, detail="Category has child categories")
    product_exists = db.scalar(select(Product.id).where(Product.category_id == category_id).limit(1))
    if product_exists is not None:
        raise HTTPException(status_code=409, detail="Category is referenced by products")
    db.delete(category)
    db.commit()
    return Response(status_code=204)


@router.get("", response_model=PaginatedResponse[ProductResponse], summary="List products")
def list_products(
    category_id: int | None = Query(default=None),
    ids: str | None = Query(default=None, description="Comma separated product ids"),
    status: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
    recommend: bool | None = Query(default=None, description="When true, prefer best-selling products"),
    marketing_source: str | None = Query(default=None, description="promotion | seckill"),
    sort: str | None = Query(default=None, description="newest | sales | price_asc | price_desc"),
    min_price: float | None = Query(default=None, ge=0),
    max_price: float | None = Query(default=None, ge=0),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    sort_by: str = Query(default="id"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ProductResponse]:
    stmt = select(Product).options(selectinload(Product.skus))
    product_ids = parse_id_list(ids)
    if product_ids:
        stmt = stmt.where(Product.id.in_(product_ids))
    if category_id is not None:
        stmt = stmt.where(Product.category_id == category_id)
    if status:
        stmt = stmt.where(Product.status == status)
    if keyword:
        stmt = stmt.where(or_(Product.name.ilike(f"%{keyword}%"), Product.slug.ilike(f"%{keyword}%")))
    if marketing_source == "promotion":
        from app.models.entities import CouponGoodsScope, CouponTemplate

        templates = db.scalars(
            select(CouponTemplate).where(
                CouponTemplate.enabled.is_(True),
                CouponTemplate.goods_scope.in_([CouponGoodsScope.products, CouponGoodsScope.category]),
            )
        ).all()
        product_ids_from_template: set[int] = set()
        category_ids_from_template: set[int] = set()
        for template in templates:
            scope_ids = {int(item) for item in ((template.scope_detail or {}).get("ids") or []) if isinstance(item, int | float | str)}
            if template.goods_scope == CouponGoodsScope.products:
                product_ids_from_template.update(scope_ids)
            elif template.goods_scope == CouponGoodsScope.category:
                category_ids_from_template.update(scope_ids)
        if not product_ids_from_template and not category_ids_from_template:
            stmt = stmt.where(Product.id == -1)
        else:
            promotion_conditions = []
            if product_ids_from_template:
                promotion_conditions.append(Product.id.in_(product_ids_from_template))
            if category_ids_from_template:
                promotion_conditions.append(Product.category_id.in_(category_ids_from_template))
            stmt = stmt.where(or_(*promotion_conditions))
    elif marketing_source == "seckill":
        from datetime import datetime, timezone

        from app.models.entities import Seckill

        now = datetime.now(timezone.utc)
        seckill_product_ids = select(Seckill.product_id).where(Seckill.enabled.is_(True), Seckill.end_time > now)
        stmt = stmt.where(Product.id.in_(seckill_product_ids))
    if min_price is not None:
        stmt = stmt.where(Product.price >= min_price)
    if max_price is not None:
        stmt = stmt.where(Product.price <= max_price)
    if sort == "newest":
        sort_by = "id"
        sort_order = "desc"
    elif sort == "sales":
        sort_by = "sales_count"
        sort_order = "desc"
    elif sort == "price_asc":
        sort_by = "price"
        sort_order = "asc"
    elif sort == "price_desc":
        sort_by = "price"
        sort_order = "desc"
    elif recommend:
        sort_by = "sales_count"
        sort_order = "desc"
    stmt = apply_sorting(stmt, Product, sort_by, sort_order, {"id", "name", "price", "stock", "sales_count", "status"})
    total, items = paginate_query(stmt, db, page, page_size)
    default_freight_template_id = get_default_freight_template_id(db)
    marketing_preview_map = build_product_marketing_preview_map(db, items)
    return PaginatedResponse(
        items=[
            build_product_summary_response(item, default_freight_template_id).model_copy(
                update=marketing_preview_map.get(item.id, {})
            )
            for item in items
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=ProductDetailResponse, summary="Create a product")
def create_product(
    payload: ProductCreate,
    _: User = Depends(require_permission("product:create")),
    db: Session = Depends(get_db),
) -> ProductDetailResponse:
    duplicate = db.scalar(select(Product).where(Product.slug == payload.slug))
    if duplicate is not None:
        raise HTTPException(status_code=409, detail="Product slug already exists")
    if payload.category_id is not None:
        category = db.get(ProductCategory, payload.category_id)
        if category is None:
            raise HTTPException(status_code=404, detail="Category not found")
    product_data = payload.model_dump(exclude={"specs", "skus"})
    product = Product(**product_data)
    db.add(product)
    db.flush()
    sync_product_catalog(db, product, payload.specs, payload.skus)
    db.commit()
    return build_product_detail_response(get_product_or_404(db, product.id, with_details=True), get_default_freight_template_id(db))


@router.get("/{product_id}", response_model=ProductDetailResponse, summary="Get product details")
def get_product(product_id: int, db: Session = Depends(get_db)) -> ProductDetailResponse:
    product = get_product_or_404(db, product_id, with_details=True)
    return build_product_detail_response(product, get_default_freight_template_id(db))


@router.patch("/{product_id}", response_model=ProductDetailResponse, summary="Update a product")
def update_product(
    product_id: int,
    payload: ProductUpdate,
    _: User = Depends(require_permission("product:update")),
    db: Session = Depends(get_db),
) -> ProductDetailResponse:
    product = get_product_or_404(db, product_id, with_details=True)
    if payload.category_id is not None:
        category = db.get(ProductCategory, payload.category_id)
        if category is None:
            raise HTTPException(status_code=404, detail="Category not found")
    if payload.slug and payload.slug != product.slug:
        duplicate = db.scalar(select(Product).where(Product.slug == payload.slug, Product.id != product_id))
        if duplicate is not None:
            raise HTTPException(status_code=409, detail="Product slug already exists")
    updates = payload.model_dump(exclude_unset=True, exclude={"specs", "skus"})
    for key, value in updates.items():
        setattr(product, key, value)
    if payload.specs is not None or payload.skus is not None:
        if payload.specs is None or payload.skus is None:
            raise HTTPException(status_code=400, detail="Product specs and skus must be submitted together")
        sync_product_catalog(db, product, payload.specs, payload.skus)
    db.commit()
    return build_product_detail_response(get_product_or_404(db, product.id, with_details=True), get_default_freight_template_id(db))


@router.delete("/{product_id}", response_model=ProductResponse, summary="Archive a product")
def delete_product(product_id: int, _: User = Depends(require_permission("product:delete")), db: Session = Depends(get_db)) -> ProductResponse:
    product = get_product_or_404(db, product_id, with_details=True)
    product.status = "archived"
    db.commit()
    return build_product_summary_response(get_product_or_404(db, product.id, with_details=True), get_default_freight_template_id(db))


@router.post("/{product_id}/stock", response_model=ProductResponse, summary="Adjust product inventory")
def adjust_stock(
    product_id: int,
    payload: StockAdjustRequest,
    _: User = Depends(require_permission("product:update")),
    db: Session = Depends(get_db),
) -> ProductResponse:
    product = get_product_or_404(db, product_id, with_details=True)
    if len(product.skus) > 1:
        raise HTTPException(status_code=400, detail="Multi-SKU product stock must be adjusted in the SKU editor")
    if product.stock + payload.delta < 0:
        raise HTTPException(status_code=400, detail="Insufficient stock")
    product.stock += payload.delta
    if product.skus:
        product.skus[0].stock = product.stock
    db.commit()
    return build_product_summary_response(get_product_or_404(db, product.id, with_details=True), get_default_freight_template_id(db))


@router.post("/uploads/product-image", summary="Reserve a product image upload URL")
def reserve_product_image_upload(_: User = Depends(require_permission("product:update"))) -> dict[str, str]:
    return build_product_image_upload_credentials()
