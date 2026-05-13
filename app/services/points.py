from __future__ import annotations

from contextlib import contextmanager
from decimal import Decimal, ROUND_DOWN

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.core.exceptions import APIError
from app.models.entities import Customer, Order, OrderBusinessType, PointsRecord, PointsRule
from app.services.member_levels import sync_customer_member_level

DEFAULT_POINTS_RULES: dict[str, dict[str, str | bool]] = {
    "order_per_yuan": {
        "rule_value": "1",
        "description": "消费1元积1分",
        "enabled": True,
    },
    "sign_in_points": {
        "rule_value": "5",
        "description": "签到积分数",
        "enabled": True,
    },
}


class InsufficientPointsException(APIError):
    def __init__(self, detail: str = "积分不足") -> None:
        super().__init__(status_code=400, detail=detail)


@contextmanager
def _transaction_scope(db: Session):
    owns_transaction = not db.in_transaction()
    context = db.begin() if owns_transaction else db.begin_nested()
    with context:
        yield
    if not owns_transaction:
        db.flush()


def _sync_default_rules(db: Session) -> None:
    existing_rules = {rule.rule_key: rule for rule in db.scalars(select(PointsRule)).all()}
    for rule_key, definition in DEFAULT_POINTS_RULES.items():
        if rule_key in existing_rules:
            continue
        db.add(
            PointsRule(
                rule_key=rule_key,
                rule_value=str(definition["rule_value"]),
                description=str(definition["description"]),
                enabled=bool(definition["enabled"]),
            )
        )
    db.flush()


def list_points_rules(db: Session) -> list[PointsRule]:
    with _transaction_scope(db):
        _sync_default_rules(db)
    return db.scalars(select(PointsRule).order_by(PointsRule.id.asc())).all()


def update_points_rules(db: Session, updates: list[dict[str, str | bool | None]]) -> list[PointsRule]:
    with _transaction_scope(db):
        _sync_default_rules(db)
        rules = {rule.rule_key: rule for rule in db.scalars(select(PointsRule)).all()}
        for item in updates:
            rule_key = str(item["rule_key"])
            rule = rules.get(rule_key)
            if rule is None:
                rule = PointsRule(rule_key=rule_key, rule_value="0")
                db.add(rule)
                rules[rule_key] = rule
            rule.rule_value = str(item["rule_value"])
            rule.description = str(item["description"]) if item.get("description") is not None else None
            rule.enabled = bool(item["enabled"])
    return db.scalars(select(PointsRule).order_by(PointsRule.id.asc())).all()


def get_points_rule_map(db: Session) -> dict[str, PointsRule]:
    rules = list_points_rules(db)
    return {rule.rule_key: rule for rule in rules}


def update_points(
    db: Session,
    customer_id: int,
    points_change: int,
    type: str,
    description: str,
    source: str,
) -> int:
    with _transaction_scope(db):
        customer = db.scalar(select(Customer).where(Customer.id == customer_id).with_for_update())
        if customer is None:
            raise APIError(status_code=404, detail="Customer not found")

        next_balance = customer.points + points_change
        if next_balance < 0:
            raise InsufficientPointsException(f"客户 {customer_id} 积分不足，当前可用积分为 {customer.points}")

        customer.points = next_balance
        sync_customer_member_level(db, customer)
        db.add(
            PointsRecord(
                customer_id=customer.id,
                type=type,
                points_change=points_change,
                balance_after=next_balance,
                description=description,
                source=source,
            )
        )
    return next_balance


def list_points_records_stmt(customer_id: int, *, points_type: str | None = None) -> Select[tuple[PointsRecord]]:
    stmt = select(PointsRecord).where(PointsRecord.customer_id == customer_id)
    if points_type:
        stmt = stmt.where(PointsRecord.type == points_type)
    return stmt.order_by(PointsRecord.created_at.desc(), PointsRecord.id.desc())


def calculate_order_points(db: Session, payable_amount: Decimal | float | str) -> int:
    rules = get_points_rule_map(db)
    order_rule = rules["order_per_yuan"]
    if not order_rule.enabled:
        return 0
    rate = Decimal(order_rule.rule_value)
    amount = Decimal(str(payable_amount))
    earned_points = (amount * rate).to_integral_value(rounding=ROUND_DOWN)
    return int(earned_points)


def award_order_points(db: Session, order: Order) -> int | None:
    if order.business_type == OrderBusinessType.points_exchange:
        return order.customer.points
    description = f"订单 {order.order_no} 支付积分"
    existing_record = db.scalar(
        select(PointsRecord.id).where(
            PointsRecord.customer_id == order.customer_id,
            PointsRecord.source == "order",
            PointsRecord.description == description,
        )
    )
    if existing_record is not None:
        return None

    earned_points = calculate_order_points(db, order.payable_amount)
    if earned_points <= 0:
        return order.customer.points

    return update_points(
        db=db,
        customer_id=order.customer_id,
        points_change=earned_points,
        type="earn",
        description=description,
        source="order",
    )
