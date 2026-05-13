from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_admin_user, require_permission
from app.models.entities import Customer, MemberLevel, Order, User
from app.schemas.cart import CartItemResponse
from app.schemas.favorite import FavoriteItemResponse
from app.schemas.pagination import PaginatedResponse
from app.schemas.customer import CustomerCreate, CustomerResponse, CustomerUpdate
from app.schemas.points import PointsAdjustRequest, PointsAdjustResponse, PointsRecordResponse
from app.api.v1.cart import build_cart_item_response, get_customer_cart_items
from app.services.favorites import build_favorite_item_response, get_customer_favorite_items
from app.services.member_levels import sync_customer_member_level
from app.services.points import list_points_records_stmt, update_points
from app.utils.pagination import apply_sorting, paginate_query

router = APIRouter(prefix="/customers", tags=["customers"])


@router.get("", response_model=PaginatedResponse[CustomerResponse], summary="List customers")
def list_customers(
    keyword: str | None = Query(default=None),
    tag: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    sort_by: str = Query(default="id"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    _: User = Depends(require_permission("customer:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[CustomerResponse]:
    stmt = select(Customer)
    if keyword:
        stmt = stmt.where(
            or_(
                Customer.name.ilike(f"%{keyword}%"),
                Customer.phone.ilike(f"%{keyword}%"),
                Customer.email.ilike(f"%{keyword}%"),
            )
        )
    if tag:
        stmt = stmt.where(Customer.tags.contains([tag]))
    stmt = apply_sorting(stmt, Customer, sort_by, sort_order, {"id", "name", "email", "phone"})
    total, items = paginate_query(stmt, db, page, page_size)
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


@router.post("", response_model=CustomerResponse, summary="Create a customer")
def create_customer(
    payload: CustomerCreate,
    _: User = Depends(require_permission("customer:create")),
    db: Session = Depends(get_db),
) -> Customer:
    duplicate_filters = []
    if payload.phone:
        duplicate_filters.append(Customer.phone == payload.phone)
    if payload.email:
        duplicate_filters.append(Customer.email == payload.email)
    duplicate = db.scalar(select(Customer).where(or_(*duplicate_filters))) if duplicate_filters else None
    if duplicate is not None:
        raise HTTPException(status_code=409, detail="Customer phone or email already exists")
    if payload.member_level_id is not None and db.get(MemberLevel, payload.member_level_id) is None:
        raise HTTPException(status_code=404, detail="Member level not found")
    customer = Customer(**payload.model_dump())
    db.add(customer)
    db.flush()
    if payload.member_level_id is None:
        sync_customer_member_level(db, customer)
    db.commit()
    db.refresh(customer)
    return customer


@router.get("/{customer_id}", response_model=CustomerResponse, summary="Get customer details")
def get_customer(
    customer_id: int,
    _: User = Depends(require_permission("customer:read")),
    db: Session = Depends(get_db),
) -> Customer:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer


@router.get("/{customer_id}/cart", response_model=list[CartItemResponse], summary="Get current cart items for a customer")
def get_customer_cart(
    customer_id: int,
    _: User = Depends(require_permission("customer:read")),
    db: Session = Depends(get_db),
) -> list[CartItemResponse]:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return [build_cart_item_response(item) for item in get_customer_cart_items(db, customer.id)]


@router.get("/{customer_id}/favorites", response_model=list[FavoriteItemResponse], summary="Get current favorite items for a customer")
def get_customer_favorites(
    customer_id: int,
    _: User = Depends(require_permission("customer:read")),
    db: Session = Depends(get_db),
) -> list[FavoriteItemResponse]:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return [build_favorite_item_response(item) for item in get_customer_favorite_items(db, customer.id)]


@router.post(
    "/{customer_id}/points/adjust",
    response_model=PointsAdjustResponse,
    summary="Adjust customer points",
    description="仅管理员可手动增减客户积分，正数为增加，负数为扣减。",
)
def adjust_customer_points(
    customer_id: int,
    payload: PointsAdjustRequest,
    _: User = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> PointsAdjustResponse:
    if payload.points_change == 0:
        raise HTTPException(status_code=400, detail="积分变动值不能为 0")
    new_balance = update_points(
        db=db,
        customer_id=customer_id,
        points_change=payload.points_change,
        type="adjust",
        description=payload.description,
        source="admin",
    )
    db.commit()
    return PointsAdjustResponse(customer_id=customer_id, points=new_balance)


@router.get(
    "/{customer_id}/points/records",
    response_model=PaginatedResponse[PointsRecordResponse],
    summary="List customer points records",
    description="查询客户积分变动明细，支持分页和按变动类型筛选。",
)
def list_customer_points_records(
    customer_id: int,
    page: int = Query(default=1, ge=1, description="页码"),
    page_size: int = Query(default=10, ge=1, le=100, description="每页条数"),
    type: str | None = Query(default=None, pattern="^(earn|spend|adjust)$", description="积分变动类型筛选"),
    _: User = Depends(require_permission("customer:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[PointsRecordResponse]:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    stmt = list_points_records_stmt(customer_id, points_type=type)
    total, items = paginate_query(stmt, db, page, page_size)
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


@router.patch("/{customer_id}", response_model=CustomerResponse, summary="Update a customer")
def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    _: User = Depends(require_permission("customer:update")),
    db: Session = Depends(get_db),
) -> Customer:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    updates = payload.model_dump(exclude_unset=True)
    duplicate_filters = []
    if updates.get("phone"):
        duplicate_filters.append(Customer.phone == updates["phone"])
    if updates.get("email"):
        duplicate_filters.append(Customer.email == updates["email"])
    if duplicate_filters:
        duplicate = db.scalar(
            select(Customer).where(
                Customer.id != customer.id,
                or_(*duplicate_filters),
            )
        )
        if duplicate is not None:
            raise HTTPException(status_code=409, detail="Customer phone or email already exists")
    if updates.get("member_level_id") is not None and db.get(MemberLevel, updates["member_level_id"]) is None:
        raise HTTPException(status_code=404, detail="Member level not found")
    for key, value in updates.items():
        setattr(customer, key, value)
    if updates.get("member_level_id") is None:
        sync_customer_member_level(db, customer)
    db.commit()
    db.refresh(customer)
    return customer


@router.delete("/{customer_id}", response_model=dict[str, str], summary="Delete a customer")
def delete_customer(
    customer_id: int,
    _: User = Depends(require_permission("customer:delete")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    existing_order = db.scalar(select(Order).where(Order.customer_id == customer.id))
    if existing_order is not None:
        raise HTTPException(status_code=409, detail="Customer with orders cannot be deleted")
    db.delete(customer)
    db.commit()
    return {"detail": "Customer deleted"}
