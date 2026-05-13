from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import UserAddress


def list_user_addresses(db: Session, customer_id: int) -> list[UserAddress]:
    return db.scalars(select(UserAddress).where(UserAddress.customer_id == customer_id).order_by(UserAddress.is_default.desc(), UserAddress.id.desc())).all()


def get_default_user_address(db: Session, customer_id: int) -> UserAddress | None:
    return db.scalar(
        select(UserAddress)
        .where(UserAddress.customer_id == customer_id, UserAddress.is_default.is_(True))
        .order_by(UserAddress.id.desc())
    )


def ensure_single_default_user_address(db: Session, customer_id: int, current_id: int) -> None:
    addresses = db.scalars(select(UserAddress).where(UserAddress.customer_id == customer_id, UserAddress.id != current_id)).all()
    for address in addresses:
        if address.is_default:
            address.is_default = False


def set_default_user_address(db: Session, address: UserAddress) -> None:
    ensure_single_default_user_address(db, address.customer_id, address.id)
    address.is_default = True
    db.flush()


def is_address_complete(address: UserAddress | None) -> bool:
    if address is None:
        return False
    return all(
        [
            address.contact.strip(),
            address.phone.strip(),
            address.province.strip(),
            address.city.strip(),
            address.district.strip(),
            address.detail.strip(),
        ]
    )


def resolve_order_address_or_400(db: Session, customer_id: int, address_id: int | None = None) -> UserAddress:
    if address_id is not None:
        address = db.scalar(select(UserAddress).where(UserAddress.id == address_id, UserAddress.customer_id == customer_id))
    else:
        address = get_default_user_address(db, customer_id)
    if address is None:
        raise HTTPException(status_code=400, detail="Please add a default shipping address first")
    if not is_address_complete(address):
        raise HTTPException(status_code=400, detail="Default shipping address is incomplete")
    return address
