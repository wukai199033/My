from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_active_user, get_db, require_permission
from app.api.v1.cart import resolve_customer_for_user
from app.models.entities import Product, User
from app.schemas.pagination import PaginatedResponse
from app.schemas.product import ProductDetailResponse, ProductResponse
from app.schemas.points import PointsRecordResponse
from app.schemas.points_exchange import (
    PointsExchangeDashboardResponse,
    PointsExchangeOrderCreateRequest,
    PointsExchangeSettingsResponse,
    PointsExchangeSettingsUpdate,
)
from app.schemas.order import OrderResponse
from app.services.after_sale_enterprise import ensure_idempotency
from app.services.points import list_points_records_stmt
from app.services.points_exchange import (
    build_points_exchange_dashboard,
    build_points_exchange_settings_response,
    create_points_exchange_order,
    ensure_points_exchange_enabled,
    get_or_create_points_exchange_settings,
    record_points_exchange_visit,
    validate_points_exchange_product,
)
from app.services.product_catalog import (
    PRODUCT_DETAIL_OPTIONS,
    build_product_detail_response,
    build_product_summary_response,
    get_product_or_404,
)
from app.services.freight_pricing import get_default_freight_template_id

settings_router = APIRouter(prefix="/settings/points-exchange", tags=["points-exchange"])
admin_router = APIRouter(prefix="/points-exchange", tags=["points-exchange"])
store_router = APIRouter(prefix="/store/points-exchange", tags=["storefront-points-exchange"])


@settings_router.get("", response_model=PointsExchangeSettingsResponse, summary="Get points exchange settings")
def get_points_exchange_settings(
    _: User = Depends(require_permission("product:read")),
    db: Session = Depends(get_db),
) -> PointsExchangeSettingsResponse:
    return build_points_exchange_settings_response(get_or_create_points_exchange_settings(db))


@settings_router.put("", response_model=PointsExchangeSettingsResponse, summary="Update points exchange settings")
def update_points_exchange_settings(
    payload: PointsExchangeSettingsUpdate,
    current_user: User = Depends(require_permission("product:update")),
    db: Session = Depends(get_db),
) -> PointsExchangeSettingsResponse:
    setting = get_or_create_points_exchange_settings(db)
    setting.enabled = payload.enabled
    setting.rules_text = payload.rules_text
    setting.updated_by = current_user.id
    db.commit()
    db.refresh(setting)
    return build_points_exchange_settings_response(setting)


@admin_router.get("/dashboard", response_model=PointsExchangeDashboardResponse, summary="Get points exchange dashboard")
def get_points_exchange_dashboard(
    _: User = Depends(require_permission("order:read")),
    db: Session = Depends(get_db),
) -> PointsExchangeDashboardResponse:
    return build_points_exchange_dashboard(db)


@store_router.get("/settings", response_model=PointsExchangeSettingsResponse, summary="Get storefront points exchange settings")
def get_store_points_exchange_settings(db: Session = Depends(get_db)) -> PointsExchangeSettingsResponse:
    return build_points_exchange_settings_response(get_or_create_points_exchange_settings(db))


@store_router.get("/products", response_model=PaginatedResponse[ProductResponse], summary="List points exchange products")
def list_points_exchange_products(
    category_id: int | None = Query(default=None),
    keyword: str | None = Query(default=None),
    min_points: int | None = Query(default=None, ge=0),
    max_points: int | None = Query(default=None, ge=0),
    recommend_only: bool = Query(default=False),
    sort: str = Query(default="recommended"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ProductResponse]:
    ensure_points_exchange_enabled(db)
    conditions = [Product.status == "active", Product.is_points_exchange_enabled.is_(True)]
    if category_id is not None:
        conditions.append(Product.category_id == category_id)
    if keyword:
        like = f"%{keyword.strip()}%"
        conditions.append(Product.name.ilike(like))
    if min_points is not None:
        conditions.append(Product.points_exchange_points >= min_points)
    if max_points is not None:
        conditions.append(Product.points_exchange_points <= max_points)
    if recommend_only:
        conditions.append(Product.points_exchange_recommend.is_(True))
    stmt = select(Product).options(selectinload(Product.skus)).where(*conditions)

    if sort == "points_asc":
        stmt = stmt.order_by(Product.points_exchange_points.asc(), Product.points_exchange_sort_order.asc(), Product.id.desc())
    elif sort == "points_desc":
        stmt = stmt.order_by(Product.points_exchange_points.desc(), Product.points_exchange_sort_order.asc(), Product.id.desc())
    elif sort == "newest":
        stmt = stmt.order_by(Product.created_at.desc(), Product.id.desc())
    else:
        stmt = stmt.order_by(
            Product.points_exchange_recommend.desc(),
            Product.points_exchange_sort_order.asc(),
            Product.points_exchange_points.asc(),
            Product.id.desc(),
        )
    total = db.scalar(select(func.count(Product.id)).where(*conditions)) or 0
    items = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    default_freight_template_id = get_default_freight_template_id(db)
    return PaginatedResponse(
        items=[build_product_summary_response(item, default_freight_template_id) for item in items],
        total=int(total or 0),
        page=page,
        page_size=page_size,
    )


@store_router.get("/products/{product_id}", response_model=ProductDetailResponse, summary="Get points exchange product detail")
def get_points_exchange_product_detail(product_id: int, db: Session = Depends(get_db)) -> ProductDetailResponse:
    ensure_points_exchange_enabled(db)
    product = get_product_or_404(db, product_id, with_details=True)
    validate_points_exchange_product(product)
    return build_product_detail_response(product, get_default_freight_template_id(db))


@store_router.post("/products/{product_id}/visit", response_model=dict[str, str], summary="Record points exchange product visit")
def create_points_exchange_visit(
    product_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    customer = resolve_customer_for_user(db, current_user)
    product = get_product_or_404(db, product_id, with_details=False)
    validate_points_exchange_product(product)
    record_points_exchange_visit(db, product_id=product_id, customer_id=customer.id)
    return {"detail": "ok"}


@store_router.post("/orders", response_model=OrderResponse, summary="Create points exchange order")
def create_store_points_exchange_order(
    payload: PointsExchangeOrderCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> OrderResponse:
    ensure_idempotency(request.headers.get("X-Idempotency-Key"), namespace="points-exchange:create-order")
    customer = resolve_customer_for_user(db, current_user)
    order = create_points_exchange_order(
        db,
        current_user=current_user,
        customer=customer,
        product_id=payload.product_id,
        sku_id=payload.sku_id,
        quantity=payload.quantity,
        address_id=payload.address_id,
        remark=payload.remark,
    )
    return order


@store_router.get("/points-records", response_model=list[PointsRecordResponse], summary="List storefront points records")
def list_store_points_records(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> list[PointsRecordResponse]:
    customer = resolve_customer_for_user(db, current_user)
    stmt = list_points_records_stmt(customer.id)
    return [PointsRecordResponse.model_validate(item) for item in db.scalars(stmt.limit(100)).all()]
