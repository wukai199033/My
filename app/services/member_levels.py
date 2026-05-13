from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import Customer, MemberLevel


def get_default_member_level(db: Session) -> MemberLevel | None:
    return db.scalar(
        select(MemberLevel)
        .where(MemberLevel.enabled.is_(True))
        .order_by(MemberLevel.is_default.desc(), MemberLevel.min_points.asc(), MemberLevel.sort_order.asc(), MemberLevel.id.asc())
    )


def resolve_member_level_for_points(db: Session, points: int) -> MemberLevel | None:
    return db.scalar(
        select(MemberLevel)
        .where(MemberLevel.enabled.is_(True), MemberLevel.min_points <= points)
        .order_by(MemberLevel.min_points.desc(), MemberLevel.sort_order.desc(), MemberLevel.id.desc())
    ) or get_default_member_level(db)


def sync_customer_member_level(db: Session, customer: Customer) -> MemberLevel | None:
    level = resolve_member_level_for_points(db, customer.points)
    customer.member_level = level
    db.flush()
    return level
