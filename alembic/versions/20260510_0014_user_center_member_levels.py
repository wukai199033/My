"""add user center member levels and addresses

Revision ID: 20260510_0014
Revises: 20260510_0013
Create Date: 2026-05-10 17:30:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20260510_0014"
down_revision = "20260510_0013"
branch_labels = None
depends_on = None


def _has_table(inspector: sa.Inspector, table_name: str) -> bool:
    return table_name in inspector.get_table_names()


def _has_index(inspector: sa.Inspector, table_name: str, index_name: str) -> bool:
    return any(index["name"] == index_name for index in inspector.get_indexes(table_name))


def _has_column(inspector: sa.Inspector, table_name: str, column_name: str) -> bool:
    return any(column["name"] == column_name for column in inspector.get_columns(table_name))


def _has_fk(inspector: sa.Inspector, table_name: str, constraint_name: str) -> bool:
    return any(foreign_key["name"] == constraint_name for foreign_key in inspector.get_foreign_keys(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not _has_table(inspector, "member_levels"):
        op.create_table(
            "member_levels",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=100), nullable=False),
            sa.Column("code", sa.String(length=50), nullable=False),
            sa.Column("icon", sa.String(length=255), nullable=True),
            sa.Column("min_points", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("code"),
            sa.UniqueConstraint("name"),
        )

    inspector = sa.inspect(bind)
    if not _has_index(inspector, "member_levels", "ix_member_levels_code"):
        op.create_index("ix_member_levels_code", "member_levels", ["code"])

    if not _has_column(inspector, "customers", "avatar_url"):
        op.add_column("customers", sa.Column("avatar_url", sa.String(length=500), nullable=True))
    if not _has_column(inspector, "customers", "member_level_id"):
        op.add_column("customers", sa.Column("member_level_id", sa.Integer(), nullable=True))
    inspector = sa.inspect(bind)
    if not _has_fk(inspector, "customers", "fk_customers_member_level_id"):
        op.create_foreign_key(
            "fk_customers_member_level_id",
            "customers",
            "member_levels",
            ["member_level_id"],
            ["id"],
            ondelete="SET NULL",
        )

    if not _has_table(inspector, "user_addresses"):
        op.create_table(
            "user_addresses",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("customer_id", sa.Integer(), nullable=False),
            sa.Column("contact", sa.String(length=100), nullable=False),
            sa.Column("phone", sa.String(length=30), nullable=False),
            sa.Column("province", sa.String(length=50), nullable=False),
            sa.Column("city", sa.String(length=50), nullable=False),
            sa.Column("district", sa.String(length=50), nullable=False),
            sa.Column("detail", sa.String(length=255), nullable=False),
            sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )

    inspector = sa.inspect(bind)
    if not _has_index(inspector, "user_addresses", "ix_user_addresses_customer_id"):
        op.create_index("ix_user_addresses_customer_id", "user_addresses", ["customer_id"])

    if not _has_column(inspector, "orders", "user_address_id"):
        op.add_column("orders", sa.Column("user_address_id", sa.Integer(), nullable=True))
    if not _has_column(inspector, "orders", "delivery_contact"):
        op.add_column("orders", sa.Column("delivery_contact", sa.String(length=100), nullable=True))
    if not _has_column(inspector, "orders", "delivery_phone"):
        op.add_column("orders", sa.Column("delivery_phone", sa.String(length=30), nullable=True))
    if not _has_column(inspector, "orders", "delivery_province"):
        op.add_column("orders", sa.Column("delivery_province", sa.String(length=50), nullable=True))
    if not _has_column(inspector, "orders", "delivery_city"):
        op.add_column("orders", sa.Column("delivery_city", sa.String(length=50), nullable=True))
    if not _has_column(inspector, "orders", "delivery_district"):
        op.add_column("orders", sa.Column("delivery_district", sa.String(length=50), nullable=True))
    if not _has_column(inspector, "orders", "delivery_detail"):
        op.add_column("orders", sa.Column("delivery_detail", sa.String(length=255), nullable=True))

    inspector = sa.inspect(bind)
    if not _has_fk(inspector, "orders", "fk_orders_user_address_id"):
        op.create_foreign_key(
            "fk_orders_user_address_id",
            "orders",
            "user_addresses",
            ["user_address_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    op.drop_constraint("fk_orders_user_address_id", "orders", type_="foreignkey")
    op.drop_column("orders", "delivery_detail")
    op.drop_column("orders", "delivery_district")
    op.drop_column("orders", "delivery_city")
    op.drop_column("orders", "delivery_province")
    op.drop_column("orders", "delivery_phone")
    op.drop_column("orders", "delivery_contact")
    op.drop_column("orders", "user_address_id")

    op.drop_index("ix_user_addresses_customer_id", table_name="user_addresses")
    op.drop_table("user_addresses")

    op.drop_constraint("fk_customers_member_level_id", "customers", type_="foreignkey")
    op.drop_column("customers", "member_level_id")
    op.drop_column("customers", "avatar_url")

    op.drop_index("ix_member_levels_code", table_name="member_levels")
    op.drop_table("member_levels")
