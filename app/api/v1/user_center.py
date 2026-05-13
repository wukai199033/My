from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_active_user, get_db, require_admin_user
from app.api.v1.cart import resolve_customer_for_user
from app.models.entities import Customer, MemberLevel, Order, User, UserAddress, UserCouponStatus
from app.schemas.member_level import MemberLevelCreate, MemberLevelResponse, MemberLevelUpdate
from app.schemas.user_center import (
    AvatarUploadData,
    AvatarUploadResponse,
    UserAddressCreate,
    UserAddressDefaultResponse,
    UserAddressListResponse,
    UserAddressSingleResponse,
    UserAddressUpdate,
    UserCouponCountData,
    UserCouponCountResponse,
    UserProfileData,
    UserProfileResponse,
    UserProfileUpdateRequest,
)
from app.services.coupons import list_customer_coupons
from app.services.member_levels import get_default_member_level, sync_customer_member_level
from app.services.object_storage import build_public_url, put_binary_object
from app.services.customer_service_profile_sync import broadcast_customer_profile_update
from app.services.regions import canonicalize_region_fields, merge_region_fields
from app.services.user_addresses import get_default_user_address, list_user_addresses, set_default_user_address

router = APIRouter(prefix="/user", tags=["user-center"])
member_level_router = APIRouter(prefix="/member-levels", tags=["member-levels"])

SENSITIVE_WORDS = ("admin", "客服", "官方", "test")
ALLOWED_AVATAR_TYPES = {"image/jpeg": ".jpg", "image/png": ".png"}
MAX_AVATAR_SIZE = 2 * 1024 * 1024


def _get_member_level_or_404(db: Session, member_level_id: int) -> MemberLevel:
    level = db.get(MemberLevel, member_level_id)
    if level is None:
        raise HTTPException(status_code=404, detail="Member level not found")
    return level


def _ensure_single_default_level(db: Session, current_id: int) -> None:
    levels = db.scalars(select(MemberLevel).where(MemberLevel.id != current_id)).all()
    for level in levels:
        if level.is_default:
            level.is_default = False


def _build_profile_data(db: Session, current_user: User) -> UserProfileData:
    customer = resolve_customer_for_user(db, current_user)
    if customer.member_level is None:
        sync_customer_member_level(db, customer)
        db.refresh(customer)
    coupons = list_customer_coupons(db, customer.id)
    order_count = db.scalar(select(func.count(Order.id)).where(Order.customer_id == customer.id)) or 0
    available_coupon_count = sum(1 for item in coupons if item.status == UserCouponStatus.available)
    return UserProfileData(
        user_id=current_user.id,
        customer_id=customer.id,
        username=current_user.username,
        email=current_user.email,
        phone=current_user.phone,
        avatar_url=customer.avatar_url,
        level=customer.member_level,
        coupon_count=len(coupons),
        available_coupon_count=available_coupon_count,
        order_count=int(order_count),
    )


@router.get("/profile", response_model=UserProfileResponse, summary="Get current user profile")
def get_profile(current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)) -> UserProfileResponse:
    return UserProfileResponse(data=_build_profile_data(db, current_user))


@router.patch("/profile", response_model=UserProfileResponse, summary="Update current user profile")
def update_profile(
    payload: UserProfileUpdateRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    updates = payload.model_dump(exclude_unset=True)
    if payload.username is not None and any(word in payload.username for word in SENSITIVE_WORDS):
        raise HTTPException(status_code=400, detail="Nickname contains blocked words")
    if "phone" in updates and updates["phone"]:
        duplicate = db.scalar(select(User).where(User.phone == updates["phone"], User.id != current_user.id))
        if duplicate is not None:
            raise HTTPException(status_code=409, detail="Phone already exists")
    customer = resolve_customer_for_user(db, current_user)
    if payload.username is not None:
        current_user.username = payload.username
        customer.name = payload.username
    if payload.phone is not None:
        current_user.phone = payload.phone
        customer.phone = payload.phone
    db.commit()
    db.refresh(current_user)
    db.refresh(customer)
    broadcast_customer_profile_update(db, customer_id=customer.id, name=customer.name, avatar_url=customer.avatar_url)
    return UserProfileResponse(data=_build_profile_data(db, current_user))


@router.get("/coupon/count", response_model=UserCouponCountResponse, summary="Get available coupon count")
def get_coupon_count(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> UserCouponCountResponse:
    customer = resolve_customer_for_user(db, current_user)
    coupons = list_customer_coupons(db, customer.id)
    available_coupon_count = sum(1 for item in coupons if item.status == UserCouponStatus.available)
    return UserCouponCountResponse(data=UserCouponCountData(available_coupon_count=available_coupon_count))


@router.post("/avatar/upload", response_model=AvatarUploadResponse, summary="Upload current user avatar")
async def upload_avatar(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> AvatarUploadResponse:
    content_type = file.content_type or ""
    if content_type not in ALLOWED_AVATAR_TYPES:
        raise HTTPException(status_code=400, detail="Only JPEG and PNG are supported")
    payload = await file.read()
    if not payload:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    if len(payload) > MAX_AVATAR_SIZE:
        raise HTTPException(status_code=400, detail="Avatar size must be less than or equal to 2 MB")

    suffix = ALLOWED_AVATAR_TYPES[content_type]
    object_key = f"avatars/{uuid4().hex}{suffix}"
    put_binary_object(object_key, payload, content_type)
    avatar_url = build_public_url(object_key)

    customer = resolve_customer_for_user(db, current_user)
    customer.avatar_url = avatar_url
    db.commit()
    db.refresh(customer)
    broadcast_customer_profile_update(db, customer_id=customer.id, name=customer.name, avatar_url=customer.avatar_url)
    return AvatarUploadResponse(data=AvatarUploadData(avatar_url=avatar_url))


@router.get("/address", response_model=UserAddressListResponse, summary="List current user addresses")
def get_addresses(current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)) -> UserAddressListResponse:
    customer = resolve_customer_for_user(db, current_user)
    return UserAddressListResponse(data=list_user_addresses(db, customer.id))


@router.post("/address", response_model=UserAddressSingleResponse, summary="Create current user address")
def create_address(
    payload: UserAddressCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> UserAddressSingleResponse:
    customer = resolve_customer_for_user(db, current_user)
    address = UserAddress(customer_id=customer.id, **canonicalize_region_fields(payload.model_dump()))
    db.add(address)
    db.flush()
    if payload.is_default or get_default_user_address(db, customer.id) is None:
        set_default_user_address(db, address)
    db.commit()
    db.refresh(address)
    return UserAddressSingleResponse(data=address)


@router.put("/address/{address_id}", response_model=UserAddressSingleResponse, summary="Update current user address")
def update_address(
    address_id: int,
    payload: UserAddressUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> UserAddressSingleResponse:
    customer = resolve_customer_for_user(db, current_user)
    address = db.scalar(select(UserAddress).where(UserAddress.id == address_id, UserAddress.customer_id == customer.id))
    if address is None:
        raise HTTPException(status_code=404, detail="Address not found")
    updates = merge_region_fields(
        {
            "province_code": address.province_code,
            "city_code": address.city_code,
            "district_code": address.district_code,
            "province": address.province,
            "city": address.city,
            "district": address.district,
        },
        payload.model_dump(exclude_unset=True),
    )
    for key, value in updates.items():
        setattr(address, key, value)
    if payload.is_default:
        set_default_user_address(db, address)
    db.commit()
    db.refresh(address)
    return UserAddressSingleResponse(data=address)


@router.delete("/address/{address_id}", response_model=UserAddressListResponse, summary="Delete current user address")
def delete_address(
    address_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> UserAddressListResponse:
    customer = resolve_customer_for_user(db, current_user)
    address = db.scalar(select(UserAddress).where(UserAddress.id == address_id, UserAddress.customer_id == customer.id))
    if address is None:
        raise HTTPException(status_code=404, detail="Address not found")
    was_default = address.is_default
    db.delete(address)
    db.flush()
    if was_default:
        fallback = db.scalar(select(UserAddress).where(UserAddress.customer_id == customer.id).order_by(UserAddress.id.asc()))
        if fallback is not None:
            set_default_user_address(db, fallback)
    db.commit()
    return UserAddressListResponse(data=list_user_addresses(db, customer.id))


@router.post("/address/{address_id}/default", response_model=UserAddressSingleResponse, summary="Set default current user address")
def set_address_default(
    address_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> UserAddressSingleResponse:
    customer = resolve_customer_for_user(db, current_user)
    address = db.scalar(select(UserAddress).where(UserAddress.id == address_id, UserAddress.customer_id == customer.id))
    if address is None:
        raise HTTPException(status_code=404, detail="Address not found")
    set_default_user_address(db, address)
    db.commit()
    db.refresh(address)
    return UserAddressSingleResponse(data=address)


@router.get("/address/default", response_model=UserAddressDefaultResponse, summary="Get default current user address")
def get_address_default(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> UserAddressDefaultResponse:
    customer = resolve_customer_for_user(db, current_user)
    return UserAddressDefaultResponse(data=get_default_user_address(db, customer.id))


@member_level_router.get("", response_model=list[MemberLevelResponse], summary="List member levels")
def list_member_levels(_: User = Depends(require_admin_user), db: Session = Depends(get_db)) -> list[MemberLevel]:
    return db.scalars(select(MemberLevel).order_by(MemberLevel.min_points.asc(), MemberLevel.sort_order.asc(), MemberLevel.id.asc())).all()


@member_level_router.post("", response_model=MemberLevelResponse, summary="Create member level")
def create_member_level(
    payload: MemberLevelCreate,
    _: User = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> MemberLevel:
    duplicate = db.scalar(select(MemberLevel).where((MemberLevel.name == payload.name) | (MemberLevel.code == payload.code)))
    if duplicate is not None:
        raise HTTPException(status_code=409, detail="Member level name or code already exists")
    level = MemberLevel(**payload.model_dump())
    db.add(level)
    db.flush()
    if payload.is_default:
        _ensure_single_default_level(db, level.id)
    db.commit()
    db.refresh(level)
    return level


@member_level_router.patch("/{member_level_id}", response_model=MemberLevelResponse, summary="Update member level")
def update_member_level(
    member_level_id: int,
    payload: MemberLevelUpdate,
    _: User = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> MemberLevel:
    level = _get_member_level_or_404(db, member_level_id)
    updates = payload.model_dump(exclude_unset=True)
    for key, value in updates.items():
        setattr(level, key, value)
    if payload.is_default:
        _ensure_single_default_level(db, level.id)
    db.commit()
    db.refresh(level)
    customers = db.scalars(select(Customer)).all()
    for customer in customers:
        sync_customer_member_level(db, customer)
    db.commit()
    return level


@member_level_router.delete("/{member_level_id}", response_model=dict[str, str], summary="Delete member level")
def delete_member_level(
    member_level_id: int,
    _: User = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    level = _get_member_level_or_404(db, member_level_id)
    replacement = get_default_member_level(db)
    customers = db.scalars(select(Customer).where(Customer.member_level_id == level.id)).all()
    for customer in customers:
        customer.member_level = replacement if replacement is not None and replacement.id != level.id else None
    db.delete(level)
    db.commit()
    return {"detail": "Member level deleted"}
