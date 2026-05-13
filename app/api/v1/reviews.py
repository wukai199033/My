from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_active_user, get_db, get_optional_current_active_user, require_admin_user
from app.api.v1.cart import resolve_customer_for_user
from app.models.entities import (
    Customer,
    FeedbackEntry,
    FeedbackStatus,
    Order,
    OrderItem,
    OrderStatus,
    PaymentStatus,
    Product,
    ProductReview,
    ProductReviewLike,
    ReviewStatus,
    User,
)
from app.schemas.pagination import PaginatedResponse
from app.schemas.review import (
    AdminFeedbackResponse,
    AdminFeedbackUpdateRequest,
    AdminReviewLikeResponse,
    AdminReviewResponse,
    AdminReviewUpdateRequest,
    FeedbackEntryResponse,
    FeedbackSubmitRequest,
    ProductReviewCreateRequest,
    ProductReviewListResponse,
    ProductReviewResponse,
    ReviewAuthor,
    ReviewImageUploadData,
    ReviewImageUploadResponse,
    ReviewLikeToggleResponse,
    ReviewPermissionItem,
    ReviewPermissionResponse,
    ReviewSummary,
    ReviewSummaryBreakdownItem,
)
from app.services.object_storage import build_public_url, put_binary_object

router = APIRouter(prefix="/store", tags=["store-reviews"])
admin_router = APIRouter(tags=["admin-reviews"])

ALLOWED_IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
MAX_UPLOAD_SIZE = 4 * 1024 * 1024


def _validate_upload(file: UploadFile) -> str:
    content_type = file.content_type or ""
    suffix = ALLOWED_IMAGE_TYPES.get(content_type)
    if not suffix:
        raise HTTPException(status_code=400, detail="Only JPEG, PNG and WEBP are supported")
    return suffix


async def _save_upload(file: UploadFile, prefix: str) -> str:
    suffix = _validate_upload(file)
    payload = await file.read()
    if not payload:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    if len(payload) > MAX_UPLOAD_SIZE:
        raise HTTPException(status_code=400, detail="Image size must be less than or equal to 4 MB")
    object_key = f"{prefix}/{uuid4().hex}{suffix}"
    put_binary_object(object_key, payload, file.content_type or "application/octet-stream")
    return build_public_url(object_key)


def _normalize_sort_order(sort_order: str | None) -> str:
    return "asc" if (sort_order or "").lower() == "asc" else "desc"


def _parse_sort_rules(
    *,
    sort: str | None,
    sort_by: str | None,
    sort_order: str | None,
    allowed_fields: set[str],
    default_rules: list[tuple[str, str]],
) -> list[tuple[str, str]]:
    parsed_rules: list[tuple[str, str]] = []
    seen_fields: set[str] = set()
    if sort:
        for raw_rule in sort.split(","):
            token = raw_rule.strip()
            if not token:
                continue
            field, _, order = token.partition(":")
            normalized_field = field.strip()
            if normalized_field not in allowed_fields or normalized_field in seen_fields:
                continue
            parsed_rules.append((normalized_field, _normalize_sort_order(order or None)))
            seen_fields.add(normalized_field)
    elif sort_by and sort_by in allowed_fields:
        parsed_rules.append((sort_by, _normalize_sort_order(sort_order)))
    return parsed_rules or default_rules


def _serialize_sku_specs(sku_specs: list[dict[str, Any]] | None) -> str | None:
    if not sku_specs:
        return None
    parts: list[str] = []
    for item in sku_specs:
        if not isinstance(item, dict):
            continue
        spec_name = str(item.get("spec_name") or "").strip()
        spec_value = str(item.get("spec_value") or "").strip()
        if spec_name and spec_value:
            parts.append(f"{spec_name}:{spec_value}")
        elif spec_value:
            parts.append(spec_value)
    return " / ".join(parts) or None


def _is_reviewable_order(order: Order) -> bool:
    return order.payment_status == PaymentStatus.success or order.status in {
        OrderStatus.paid,
        OrderStatus.shipped,
        OrderStatus.completed,
    }


def _build_author(review: ProductReview) -> ReviewAuthor:
    customer = review.customer
    nickname = "匿名用户" if review.is_anonymous else (customer.name or customer.email or customer.phone or f"用户{customer.id}")
    avatar_url = None if review.is_anonymous else customer.avatar_url
    return ReviewAuthor(nickname=nickname, avatar_url=avatar_url)


def _build_review_response(review: ProductReview, liked: bool = False) -> ProductReviewResponse:
    return ProductReviewResponse(
        id=review.id,
        product_id=review.product_id,
        order_id=review.order_id,
        order_item_id=review.order_item_id,
        rating=review.rating,
        content=review.content,
        images=review.images or [],
        is_anonymous=review.is_anonymous,
        status=review.status,
        like_count=review.like_count,
        liked=liked,
        created_at=review.created_at,
        author=_build_author(review),
    )


def _build_admin_review_response(review: ProductReview) -> AdminReviewResponse:
    customer = review.customer
    order = review.order
    account = customer.email or customer.phone
    return AdminReviewResponse(
        id=review.id,
        product_id=review.product_id,
        product_name=review.product.name,
        order_id=review.order_id,
        order_no=order.order_no if order else "-",
        order_item_id=review.order_item_id,
        rating=review.rating,
        content=review.content,
        images=review.images or [],
        is_anonymous=review.is_anonymous,
        status=review.status,
        like_count=review.like_count,
        customer_id=review.customer_id,
        customer_name=customer.name or customer.email or customer.phone or f"用户{customer.id}",
        customer_account=account,
        created_at=review.created_at,
    )


def _build_admin_feedback_response(entry: FeedbackEntry) -> AdminFeedbackResponse:
    customer = entry.customer
    account = customer.email or customer.phone
    return AdminFeedbackResponse(
        id=entry.id,
        customer_id=entry.customer_id,
        customer_name=customer.name or customer.email or customer.phone or f"用户{customer.id}",
        customer_account=account,
        type=entry.type,
        content=entry.content,
        images=entry.images or [],
        contact=entry.contact,
        status=entry.status,
        created_at=entry.created_at,
    )


def _build_admin_review_like_response(review_like: ProductReviewLike) -> AdminReviewLikeResponse:
    review = review_like.review
    customer = review_like.customer
    order_item = review.order_item
    account = customer.email or customer.phone
    product_name = order_item.product_name if order_item else review.product.name
    return AdminReviewLikeResponse(
        id=review_like.id,
        review_id=review_like.review_id,
        review_content=review.content,
        like_count=review.like_count,
        customer_id=review_like.customer_id,
        customer_name=customer.name or customer.email or customer.phone or f"用户{customer.id}",
        customer_account=account,
        product_id=review.product_id,
        product_name=product_name,
        sku_id=order_item.sku_id if order_item else None,
        sku_code=order_item.sku_code if order_item else None,
        spec_summary=_serialize_sku_specs(order_item.sku_specs if order_item else None),
        created_at=review_like.created_at,
    )


def _build_summary(db: Session, product_id: int) -> ReviewSummary:
    rows = db.execute(
        select(ProductReview.rating, func.count(ProductReview.id))
        .where(ProductReview.product_id == product_id, ProductReview.status == ReviewStatus.published)
        .group_by(ProductReview.rating)
    ).all()
    counts = {int(rating): int(count) for rating, count in rows}
    total_reviews = sum(counts.values())
    weighted_sum = sum(star * count for star, count in counts.items())
    average = Decimal("0.0")
    if total_reviews:
        average = (Decimal(weighted_sum) / Decimal(total_reviews)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    breakdown: list[ReviewSummaryBreakdownItem] = []
    for star in range(5, 0, -1):
        count = counts.get(star, 0)
        percentage = Decimal("0.0")
        if total_reviews:
            percentage = (Decimal(count) * Decimal("100") / Decimal(total_reviews)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        breakdown.append(ReviewSummaryBreakdownItem(star=star, count=count, percentage=percentage))
    latest_count = sum(counts.get(star, 0) for star in (4, 5))
    return ReviewSummary(
        average_rating=average,
        total_reviews=total_reviews,
        latest_count=latest_count,
        breakdown=breakdown,
    )


def _build_permission_response(db: Session, customer: Customer, product_id: int) -> ReviewPermissionResponse:
    stmt = (
        select(OrderItem)
        .join(Order, Order.id == OrderItem.order_id)
        .options(joinedload(OrderItem.order))
        .where(Order.customer_id == customer.id, OrderItem.product_id == product_id)
        .order_by(OrderItem.id.desc())
    )
    items = db.scalars(stmt).all()
    pending_items: list[ReviewPermissionItem] = []
    for item in items:
        order = item.order
        if order is None or not _is_reviewable_order(order):
            continue
        existing = db.scalar(select(ProductReview.id).where(ProductReview.order_item_id == item.id))
        if existing is not None:
            continue
        sku_specs = item.sku_specs or []
        sku_label = " / ".join(str(spec.get("spec_value", "")) for spec in sku_specs if spec.get("spec_value")) or item.sku_code
        pending_items.append(
            ReviewPermissionItem(
                order_id=order.id,
                order_item_id=item.id,
                order_no=order.order_no,
                sku_label=sku_label or None,
                product_name=item.product_name,
                product_image=item.sku_image,
            )
        )
    return ReviewPermissionResponse(can_review=bool(pending_items), pending_items=pending_items)


@router.post("/uploads/review-image", response_model=ReviewImageUploadResponse, summary="Upload storefront review image")
async def upload_review_image(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> ReviewImageUploadResponse:
    resolve_customer_for_user(db, current_user)
    image_url = await _save_upload(file, "reviews")
    return ReviewImageUploadResponse(data=ReviewImageUploadData(image_url=image_url))


@router.post("/uploads/feedback-image", response_model=ReviewImageUploadResponse, summary="Upload storefront feedback image")
async def upload_feedback_image(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> ReviewImageUploadResponse:
    resolve_customer_for_user(db, current_user)
    image_url = await _save_upload(file, "feedback")
    return ReviewImageUploadResponse(data=ReviewImageUploadData(image_url=image_url))


@router.post("/uploads/after-sale-image", response_model=ReviewImageUploadResponse, summary="Upload storefront after-sale evidence image")
async def upload_after_sale_image(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> ReviewImageUploadResponse:
    resolve_customer_for_user(db, current_user)
    image_url = await _save_upload(file, "after-sales")
    return ReviewImageUploadResponse(data=ReviewImageUploadData(image_url=image_url))


@router.get("/products/{product_id}/review-permission", response_model=ReviewPermissionResponse, summary="Get current user review permission for product")
def get_review_permission(
    product_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> ReviewPermissionResponse:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    customer = resolve_customer_for_user(db, current_user)
    return _build_permission_response(db, customer, product_id)


@router.get("/products/{product_id}/reviews", response_model=ProductReviewListResponse, summary="List storefront product reviews")
def list_product_reviews(
    product_id: int,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    sort_by: str = Query(default="latest"),
    current_user: User | None = Depends(get_optional_current_active_user),
    db: Session = Depends(get_db),
) -> ProductReviewListResponse:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    customer = resolve_customer_for_user(db, current_user) if current_user is not None else None
    stmt = (
        select(ProductReview)
        .options(joinedload(ProductReview.customer))
        .where(ProductReview.product_id == product_id, ProductReview.status == ReviewStatus.published)
    )
    if sort_by == "likes":
        stmt = stmt.order_by(ProductReview.like_count.desc(), ProductReview.id.desc())
    else:
        sort_by = "latest"
        stmt = stmt.order_by(ProductReview.created_at.desc(), ProductReview.id.desc())
    total = db.scalar(select(func.count(ProductReview.id)).where(ProductReview.product_id == product_id, ProductReview.status == ReviewStatus.published)) or 0
    reviews = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    liked_review_ids: set[int] = set()
    if customer is not None and reviews:
        liked_review_ids = set(
            db.scalars(
                select(ProductReviewLike.review_id).where(
                    ProductReviewLike.customer_id == customer.id,
                    ProductReviewLike.review_id.in_([review.id for review in reviews]),
                )
            ).all()
        )
    return ProductReviewListResponse(
        items=[_build_review_response(review, review.id in liked_review_ids) for review in reviews],
        total=int(total),
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        summary=_build_summary(db, product_id),
    )


@router.post("/reviews", response_model=ProductReviewResponse, summary="Create storefront product review")
def create_product_review(
    payload: ProductReviewCreateRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> ProductReviewResponse:
    customer = resolve_customer_for_user(db, current_user)
    product = db.get(Product, payload.product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    order = db.scalar(select(Order).where(Order.id == payload.order_id, Order.customer_id == customer.id))
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if not _is_reviewable_order(order):
        raise HTTPException(status_code=400, detail="Order is not eligible for review")
    order_item = db.scalar(
        select(OrderItem).where(
            OrderItem.id == payload.order_item_id,
            OrderItem.order_id == order.id,
            OrderItem.product_id == payload.product_id,
        )
    )
    if order_item is None:
        raise HTTPException(status_code=404, detail="Order item not found")
    exists = db.scalar(select(ProductReview.id).where(ProductReview.order_item_id == order_item.id))
    if exists is not None:
        raise HTTPException(status_code=409, detail="This order item has already been reviewed")
    review = ProductReview(
        product_id=payload.product_id,
        order_id=order.id,
        order_item_id=order_item.id,
        customer_id=customer.id,
        rating=payload.rating,
        content=payload.content,
        images=payload.images,
        is_anonymous=payload.is_anonymous,
        status=ReviewStatus.published,
    )
    db.add(review)
    db.commit()
    db.refresh(review)
    review = db.scalar(select(ProductReview).options(joinedload(ProductReview.customer)).where(ProductReview.id == review.id))
    assert review is not None
    return _build_review_response(review, liked=False)


@router.post("/reviews/{review_id}/like", response_model=ReviewLikeToggleResponse, summary="Toggle storefront review like")
def toggle_review_like(
    review_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> ReviewLikeToggleResponse:
    customer = resolve_customer_for_user(db, current_user)
    review = db.scalar(select(ProductReview).where(ProductReview.id == review_id, ProductReview.status == ReviewStatus.published))
    if review is None:
        raise HTTPException(status_code=404, detail="Review not found")
    existing = db.scalar(select(ProductReviewLike).where(ProductReviewLike.review_id == review_id, ProductReviewLike.customer_id == customer.id))
    if existing is None:
        db.add(ProductReviewLike(review_id=review_id, customer_id=customer.id))
        review.like_count += 1
        liked = True
    else:
        db.delete(existing)
        review.like_count = max(0, review.like_count - 1)
        liked = False
    db.commit()
    return ReviewLikeToggleResponse(review_id=review_id, liked=liked, like_count=review.like_count)


@router.post("/feedbacks", response_model=FeedbackEntryResponse, summary="Submit storefront feedback")
def submit_feedback(
    payload: FeedbackSubmitRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> FeedbackEntryResponse:
    customer = resolve_customer_for_user(db, current_user)
    entry = FeedbackEntry(
        customer_id=customer.id,
        type=payload.type,
        content=payload.content,
        images=payload.images,
        contact=payload.contact,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return FeedbackEntryResponse.model_validate(entry)


@admin_router.get("/reviews", response_model=PaginatedResponse[AdminReviewResponse], summary="List reviews for admin")
def list_admin_reviews(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    keyword: str | None = Query(default=None),
    status: ReviewStatus | None = Query(default=None),
    sort_by: str = Query(default="created_at"),
    sort_order: str = Query(default="desc"),
    _: User = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AdminReviewResponse]:
    stmt = (
        select(ProductReview)
        .options(
            joinedload(ProductReview.customer),
            joinedload(ProductReview.order),
            joinedload(ProductReview.product),
        )
    )
    if keyword:
        like_keyword = f"%{keyword.strip()}%"
        stmt = stmt.join(ProductReview.product).join(ProductReview.customer).join(ProductReview.order).where(
            or_(
                Product.name.ilike(like_keyword),
                ProductReview.content.ilike(like_keyword),
                Customer.name.ilike(like_keyword),
                Customer.email.ilike(like_keyword),
                Customer.phone.ilike(like_keyword),
                Order.order_no.ilike(like_keyword),
            )
        )
    if status is not None:
        stmt = stmt.where(ProductReview.status == status)
    review_subquery = stmt.subquery()
    total = db.scalar(select(func.count()).select_from(review_subquery)) or 0
    order_column = ProductReview.like_count if sort_by == "like_count" else ProductReview.created_at
    if sort_order == "asc":
        stmt = stmt.order_by(order_column.asc(), ProductReview.id.asc())
    else:
        stmt = stmt.order_by(order_column.desc(), ProductReview.id.desc())
    items = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    return PaginatedResponse[AdminReviewResponse](
        items=[_build_admin_review_response(review) for review in items],
        total=int(total),
        page=page,
        page_size=page_size,
    )


@admin_router.patch("/reviews/{review_id}", response_model=AdminReviewResponse, summary="Update review status for admin")
def update_admin_review(
    review_id: int,
    payload: AdminReviewUpdateRequest,
    _: User = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> AdminReviewResponse:
    review = db.scalar(
        select(ProductReview)
        .options(joinedload(ProductReview.customer), joinedload(ProductReview.order), joinedload(ProductReview.product))
        .where(ProductReview.id == review_id)
    )
    if review is None:
        raise HTTPException(status_code=404, detail="Review not found")
    review.status = payload.status
    db.commit()
    db.refresh(review)
    return _build_admin_review_response(review)


@admin_router.get("/feedbacks", response_model=PaginatedResponse[AdminFeedbackResponse], summary="List feedback entries for admin")
def list_admin_feedbacks(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    keyword: str | None = Query(default=None),
    status: FeedbackStatus | None = Query(default=None),
    feedback_type: str | None = Query(default=None),
    sort: str | None = Query(default=None, description="Multi-field sort, e.g. created_at:desc,status:asc"),
    sort_by: str | None = Query(default=None, description="Single-field sort fallback"),
    sort_order: str = Query(default="desc"),
    _: User = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AdminFeedbackResponse]:
    stmt = select(FeedbackEntry).options(joinedload(FeedbackEntry.customer))
    if keyword:
        like_keyword = f"%{keyword.strip()}%"
        stmt = stmt.join(FeedbackEntry.customer).where(
            or_(
                FeedbackEntry.content.ilike(like_keyword),
                Customer.name.ilike(like_keyword),
                Customer.email.ilike(like_keyword),
                Customer.phone.ilike(like_keyword),
            )
        )
    if status is not None:
        stmt = stmt.where(FeedbackEntry.status == status)
    if feedback_type:
        stmt = stmt.where(FeedbackEntry.type == feedback_type)
    feedback_subquery = stmt.subquery()
    total = db.scalar(select(func.count()).select_from(feedback_subquery)) or 0
    sort_rules = _parse_sort_rules(
        sort=sort,
        sort_by=sort_by,
        sort_order=sort_order,
        allowed_fields={"created_at", "status", "customer_id", "type", "id"},
        default_rules=[("created_at", "desc")],
    )
    order_clauses: list[Any] = []
    for field, direction in sort_rules:
        column = {
            "created_at": FeedbackEntry.created_at,
            "status": FeedbackEntry.status,
            "customer_id": FeedbackEntry.customer_id,
            "type": FeedbackEntry.type,
            "id": FeedbackEntry.id,
        }[field]
        order_clauses.append(column.asc() if direction == "asc" else column.desc())
    if not any(field == "id" for field, _ in sort_rules):
        order_clauses.append(FeedbackEntry.id.desc())
    stmt = stmt.order_by(*order_clauses)
    items = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    return PaginatedResponse[AdminFeedbackResponse](
        items=[_build_admin_feedback_response(entry) for entry in items],
        total=int(total),
        page=page,
        page_size=page_size,
    )


@admin_router.get("/review-likes", response_model=PaginatedResponse[AdminReviewLikeResponse], summary="List review likes for admin")
def list_admin_review_likes(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    keyword: str | None = Query(default=None),
    sort: str | None = Query(default=None, description="Multi-field sort, e.g. created_at:desc,like_count:desc"),
    sort_by: str | None = Query(default=None, description="Single-field sort fallback"),
    sort_order: str = Query(default="desc"),
    _: User = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AdminReviewLikeResponse]:
    stmt = (
        select(ProductReviewLike)
        .join(ProductReviewLike.review)
        .join(ProductReview.order_item)
        .join(ProductReviewLike.customer)
        .options(
            joinedload(ProductReviewLike.customer),
            joinedload(ProductReviewLike.review).joinedload(ProductReview.order_item),
            joinedload(ProductReviewLike.review).joinedload(ProductReview.product),
        )
    )
    if keyword:
        like_keyword = f"%{keyword.strip()}%"
        stmt = stmt.where(
            or_(
                ProductReview.content.ilike(like_keyword),
                OrderItem.product_name.ilike(like_keyword),
                OrderItem.sku_code.ilike(like_keyword),
                Customer.name.ilike(like_keyword),
                Customer.email.ilike(like_keyword),
                Customer.phone.ilike(like_keyword),
                cast(OrderItem.sku_specs, String).ilike(like_keyword),
            )
        )
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    sort_rules = _parse_sort_rules(
        sort=sort,
        sort_by=sort_by,
        sort_order=sort_order,
        allowed_fields={"created_at", "like_count", "review_id", "customer_id", "product", "sku", "spec", "id"},
        default_rules=[("created_at", "desc")],
    )
    order_clauses: list[Any] = []
    for field, direction in sort_rules:
        column = {
            "created_at": ProductReviewLike.created_at,
            "like_count": ProductReview.like_count,
            "review_id": ProductReviewLike.review_id,
            "customer_id": ProductReviewLike.customer_id,
            "product": func.lower(func.coalesce(OrderItem.product_name, "")),
            "sku": func.lower(func.coalesce(OrderItem.sku_code, "")),
            "spec": func.lower(func.coalesce(cast(OrderItem.sku_specs, String), "")),
            "id": ProductReviewLike.id,
        }[field]
        order_clauses.append(column.asc() if direction == "asc" else column.desc())
    if not any(field == "id" for field, _ in sort_rules):
        order_clauses.append(ProductReviewLike.id.desc())
    items = db.scalars(stmt.order_by(*order_clauses).offset((page - 1) * page_size).limit(page_size)).all()
    return PaginatedResponse[AdminReviewLikeResponse](
        items=[_build_admin_review_like_response(item) for item in items],
        total=int(total),
        page=page,
        page_size=page_size,
    )


@admin_router.patch("/feedbacks/{feedback_id}", response_model=AdminFeedbackResponse, summary="Update feedback status for admin")
def update_admin_feedback(
    feedback_id: int,
    payload: AdminFeedbackUpdateRequest,
    _: User = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> AdminFeedbackResponse:
    entry = db.scalar(select(FeedbackEntry).options(joinedload(FeedbackEntry.customer)).where(FeedbackEntry.id == feedback_id))
    if entry is None:
        raise HTTPException(status_code=404, detail="Feedback not found")
    entry.status = payload.status
    db.commit()
    db.refresh(entry)
    return _build_admin_feedback_response(entry)
