"""repair historical stamped schema gaps

Revision ID: 20260509_0007
Revises: 20260509_0006
Create Date: 2026-05-09 13:20:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

from app.db.base import Base
from app.models import entities  # noqa: F401

revision = "20260509_0007"
down_revision = "20260509_0006"
branch_labels = None
depends_on = None


def _column_names(inspector: sa.Inspector, table_name: str) -> set[str]:
    return {column["name"] for column in inspector.get_columns(table_name)}


def _index_names(inspector: sa.Inspector, table_name: str) -> set[str]:
    return {index["name"] for index in inspector.get_indexes(table_name)}


def _fk_specs(inspector: sa.Inspector, table_name: str) -> set[tuple[str | None, tuple[str, ...]]]:
    return {
        (fk.get("referred_table"), tuple(fk.get("constrained_columns") or []))
        for fk in inspector.get_foreign_keys(table_name)
    }


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)

    inspector = sa.inspect(bind)

    customer_columns = _column_names(inspector, "customers")
    if "points" not in customer_columns:
        op.add_column(
            "customers",
            sa.Column("points", sa.Integer(), nullable=False, server_default=sa.text("0"), comment="可用积分余额"),
        )

    inspector = sa.inspect(bind)
    order_columns = _column_names(inspector, "orders")
    if "user_coupon_id" not in order_columns:
        op.add_column("orders", sa.Column("user_coupon_id", sa.Integer(), nullable=True))
    if "seckill_id" not in order_columns:
        op.add_column("orders", sa.Column("seckill_id", sa.Integer(), nullable=True))
    if "logistics_company_id" not in order_columns:
        op.add_column("orders", sa.Column("logistics_company_id", sa.Integer(), nullable=True))
    if "ship_address_id" not in order_columns:
        op.add_column("orders", sa.Column("ship_address_id", sa.Integer(), nullable=True))
    if "tracking_number" not in order_columns:
        op.add_column("orders", sa.Column("tracking_number", sa.String(length=128), nullable=True))

    inspector = sa.inspect(bind)
    order_fks = _fk_specs(inspector, "orders")
    if ("user_coupons", ("user_coupon_id",)) not in order_fks:
        op.create_foreign_key(
            "fk_orders_user_coupon_id",
            "orders",
            "user_coupons",
            ["user_coupon_id"],
            ["id"],
            ondelete="SET NULL",
        )
    if ("seckills", ("seckill_id",)) not in order_fks:
        op.create_foreign_key(
            "fk_orders_seckill_id",
            "orders",
            "seckills",
            ["seckill_id"],
            ["id"],
            ondelete="SET NULL",
        )
    if ("logistics_companies", ("logistics_company_id",)) not in order_fks:
        op.create_foreign_key(
            "fk_orders_logistics_company_id",
            "orders",
            "logistics_companies",
            ["logistics_company_id"],
            ["id"],
            ondelete="RESTRICT",
        )
    if ("ship_addresses", ("ship_address_id",)) not in order_fks:
        op.create_foreign_key(
            "fk_orders_ship_address_id",
            "orders",
            "ship_addresses",
            ["ship_address_id"],
            ["id"],
            ondelete="RESTRICT",
        )

    inspector = sa.inspect(bind)
    if "idx_customer_id_created_at" not in _index_names(inspector, "points_records"):
        op.create_index("idx_customer_id_created_at", "points_records", ["customer_id", "created_at"])

    op.execute(
        sa.text(
            """
            INSERT INTO points_rules (rule_key, rule_value, description, enabled)
            VALUES
                ('order_per_yuan', '1', '消费1元积1分', true),
                ('sign_in_points', '5', '签到积分数', true)
            ON CONFLICT (rule_key) DO NOTHING
            """
        )
    )


def downgrade() -> None:
    # Historical repair migration is intentionally irreversible.
    pass
