"""add points exchange fields and tables

Revision ID: 20260513_0030
Revises: 20260512_0029
Create Date: 2026-05-13 10:10:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20260513_0030"
down_revision = "20260512_0029"
branch_labels = None
depends_on = None


def _has_column(inspector: sa.Inspector, table_name: str, column_name: str) -> bool:
    return any(column["name"] == column_name for column in inspector.get_columns(table_name))


def _has_index(inspector: sa.Inspector, table_name: str, index_name: str) -> bool:
    return any(index["name"] == index_name for index in inspector.get_indexes(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    product_exchange_price_type = sa.Enum(
        "money",
        "points",
        "money_points",
        name="productexchangepricetype",
    )
    order_business_type = sa.Enum("normal", "points_exchange", name="orderbusinesstype")

    product_columns = {column["name"] for column in inspector.get_columns("products")}
    product_new_columns = [
        ("is_points_exchange_enabled", sa.Column("is_points_exchange_enabled", sa.Boolean(), nullable=False, server_default="false")),
        (
            "points_exchange_price_type",
            sa.Column(
                "points_exchange_price_type",
                product_exchange_price_type,
                nullable=False,
                server_default="money",
            ),
        ),
        ("points_exchange_points", sa.Column("points_exchange_points", sa.Integer(), nullable=False, server_default="0")),
        (
            "points_exchange_cash_amount",
            sa.Column("points_exchange_cash_amount", sa.Numeric(12, 2), nullable=False, server_default="0"),
        ),
        ("points_exchange_stock", sa.Column("points_exchange_stock", sa.Integer(), nullable=False, server_default="0")),
        ("points_exchange_sold_count", sa.Column("points_exchange_sold_count", sa.Integer(), nullable=False, server_default="0")),
        ("points_exchange_user_limit", sa.Column("points_exchange_user_limit", sa.Integer(), nullable=True)),
        ("points_exchange_daily_limit", sa.Column("points_exchange_daily_limit", sa.Integer(), nullable=True)),
        ("points_exchange_weekly_limit", sa.Column("points_exchange_weekly_limit", sa.Integer(), nullable=True)),
        ("points_exchange_sort_order", sa.Column("points_exchange_sort_order", sa.Integer(), nullable=False, server_default="0")),
        ("points_exchange_description", sa.Column("points_exchange_description", sa.Text(), nullable=True)),
        (
            "points_exchange_recommend",
            sa.Column("points_exchange_recommend", sa.Boolean(), nullable=False, server_default="false"),
        ),
        ("points_exchange_start_at", sa.Column("points_exchange_start_at", sa.DateTime(timezone=True), nullable=True)),
        ("points_exchange_end_at", sa.Column("points_exchange_end_at", sa.DateTime(timezone=True), nullable=True)),
    ]
    for column_name, column in product_new_columns:
        if column_name not in product_columns:
            op.add_column("products", column)

    order_columns = {column["name"] for column in inspector.get_columns("orders")}
    order_new_columns = [
        (
            "business_type",
            sa.Column("business_type", order_business_type, nullable=False, server_default="normal"),
        ),
        ("points_amount", sa.Column("points_amount", sa.Integer(), nullable=False, server_default="0")),
        ("cash_amount", sa.Column("cash_amount", sa.Numeric(12, 2), nullable=False, server_default="0")),
    ]
    for column_name, column in order_new_columns:
        if column_name not in order_columns:
            op.add_column("orders", column)

    order_indexes = {index["name"] for index in inspector.get_indexes("orders")}
    if "idx_orders_business_type_created_at" not in order_indexes:
        op.create_index("idx_orders_business_type_created_at", "orders", ["business_type", "created_at"])

    tables = set(inspector.get_table_names())
    if "points_exchange_settings" not in tables:
        op.create_table(
            "points_exchange_settings",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("enabled", sa.Boolean(), nullable=False, server_default="false"),
            sa.Column("rules_text", sa.Text(), nullable=True),
            sa.Column("updated_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
    if "points_exchange_visits" not in tables:
        op.create_table(
            "points_exchange_visits",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
            sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index(
            "idx_points_exchange_visits_product_created_at",
            "points_exchange_visits",
            ["product_id", "created_at"],
        )
        op.create_index(
            "idx_points_exchange_visits_customer_created_at",
            "points_exchange_visits",
            ["customer_id", "created_at"],
        )


def downgrade() -> None:
    op.drop_index("idx_points_exchange_visits_customer_created_at", table_name="points_exchange_visits")
    op.drop_index("idx_points_exchange_visits_product_created_at", table_name="points_exchange_visits")
    op.drop_table("points_exchange_visits")
    op.drop_table("points_exchange_settings")
    op.drop_index("idx_orders_business_type_created_at", table_name="orders")
    op.drop_column("orders", "cash_amount")
    op.drop_column("orders", "points_amount")
    op.drop_column("orders", "business_type")
    op.drop_column("products", "points_exchange_end_at")
    op.drop_column("products", "points_exchange_start_at")
    op.drop_column("products", "points_exchange_recommend")
    op.drop_column("products", "points_exchange_description")
    op.drop_column("products", "points_exchange_sort_order")
    op.drop_column("products", "points_exchange_weekly_limit")
    op.drop_column("products", "points_exchange_daily_limit")
    op.drop_column("products", "points_exchange_user_limit")
    op.drop_column("products", "points_exchange_sold_count")
    op.drop_column("products", "points_exchange_stock")
    op.drop_column("products", "points_exchange_cash_amount")
    op.drop_column("products", "points_exchange_points")
    op.drop_column("products", "points_exchange_price_type")
    op.drop_column("products", "is_points_exchange_enabled")
