from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_permission
from app.models.entities import Order, Promotion, User
from app.schemas.pagination import PaginatedResponse
from app.schemas.promotion import PromotionCreate, PromotionResponse, PromotionUpdate
from app.utils.pagination import apply_sorting, paginate_query

router = APIRouter(prefix="/promotions", tags=["promotions"])


@router.get("", response_model=PaginatedResponse[PromotionResponse], summary="List promotions")
def list_promotions(
    is_active: bool | None = Query(default=None),
    keyword: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    sort_by: str = Query(default="id"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    _: User = Depends(require_permission("promotion:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[PromotionResponse]:
    stmt = select(Promotion)
    if is_active is not None:
        stmt = stmt.where(Promotion.is_active == is_active)
    if keyword:
        stmt = stmt.where(or_(Promotion.name.ilike(f"%{keyword}%"), Promotion.code.ilike(f"%{keyword}%")))
    stmt = apply_sorting(stmt, Promotion, sort_by, sort_order, {"id", "name", "code", "discount_value", "is_active"})
    total, items = paginate_query(stmt, db, page, page_size)
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


@router.post("", response_model=PromotionResponse, summary="Create a promotion")
def create_promotion(
    payload: PromotionCreate,
    _: User = Depends(require_permission("promotion:create")),
    db: Session = Depends(get_db),
) -> Promotion:
    duplicate = db.scalar(select(Promotion).where(Promotion.code == payload.code))
    if duplicate is not None:
        raise HTTPException(status_code=409, detail="Promotion code already exists")
    promotion = Promotion(**payload.model_dump())
    db.add(promotion)
    db.commit()
    db.refresh(promotion)
    return promotion


@router.get("/{promotion_id}", response_model=PromotionResponse, summary="Get promotion details")
def get_promotion(
    promotion_id: int,
    _: User = Depends(require_permission("promotion:read")),
    db: Session = Depends(get_db),
) -> Promotion:
    promotion = db.get(Promotion, promotion_id)
    if promotion is None:
        raise HTTPException(status_code=404, detail="Promotion not found")
    return promotion


@router.patch("/{promotion_id}", response_model=PromotionResponse, summary="Update a promotion")
def update_promotion(
    promotion_id: int,
    payload: PromotionUpdate,
    _: User = Depends(require_permission("promotion:update")),
    db: Session = Depends(get_db),
) -> Promotion:
    promotion = db.get(Promotion, promotion_id)
    if promotion is None:
        raise HTTPException(status_code=404, detail="Promotion not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(promotion, key, value)
    db.commit()
    db.refresh(promotion)
    return promotion


@router.delete("/{promotion_id}", response_model=dict[str, str], summary="Delete a promotion")
def delete_promotion(
    promotion_id: int,
    _: User = Depends(require_permission("promotion:delete")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    promotion = db.get(Promotion, promotion_id)
    if promotion is None:
        raise HTTPException(status_code=404, detail="Promotion not found")
    linked_order = db.scalar(select(Order).where(Order.promotion_id == promotion.id))
    if linked_order is not None:
        raise HTTPException(status_code=409, detail="Promotion linked to orders cannot be deleted")
    db.delete(promotion)
    db.commit()
    return {"detail": "Promotion deleted"}
