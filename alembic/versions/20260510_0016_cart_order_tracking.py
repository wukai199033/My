"""add cart order tracking fields

Revision ID: 20260510_0016
Revises: 20260510_0015
Create Date: 2026-05-10 18:20:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20260510_0016"
down_revision = "20260510_0015"
branch_labels = None
depends_on = None


def _has_column(inspector: sa.Inspector, table_name: str, column_name: str) -> bool:
    return any(column["name"] == column_name for column in inspector.get_columns(table_name))


def _has_index(inspector: sa.Inspector, table_name: str, index_name: str) -> bool:
    return any(index["name"] == index_name for index in inspector.get_indexes(table_name))


def _has_fk(inspector: sa.Inspector, table_name: str, constraint_name: str) -> bool:
    return any(fk["name"] == constraint_name for fk in inspector.get_foreign_keys(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    cart_item_status = sa.Enum("cart", "checked_out", name="cartitemstatus")

    if bind.dialect.name == "postgresql":
        cart_item_status.create(bind, checkfirst=True)

    if not _has_column(inspector, "cart_items", "status"):
        op.add_column(
            "cart_items",
            sa.Column(
                "status",
                cart_item_status,
                nullable=False,
                server_default="cart",
            ),
        )
    if not _has_column(inspector, "cart_items", "checkout_order_id"):
        op.add_column("cart_items", sa.Column("checkout_order_id", sa.Integer(), nullable=True))

    inspector = sa.inspect(bind)
    if not _has_fk(inspector, "cart_items", "fk_cart_items_checkout_order_id_orders"):
        op.create_foreign_key(
            "fk_cart_items_checkout_order_id_orders",
            "cart_items",
            "orders",
            ["checkout_order_id"],
            ["id"],
            ondelete="SET NULL",
        )
    if not _has_index(inspector, "cart_items", "ix_cart_items_status"):
        op.create_index("ix_cart_items_status", "cart_items", ["status"])
    if not _has_index(inspector, "cart_items", "ix_cart_items_checkout_order_id"):
        op.create_index("ix_cart_items_checkout_order_id", "cart_items", ["checkout_order_id"])
    if _has_index(inspector, "cart_items", "idx_cart_items_customer_product_sku"):
        op.drop_index("idx_cart_items_customer_product_sku", table_name="cart_items")
    if not _has_index(inspector, "cart_items", "idx_cart_items_customer_status_updated_at"):
        op.create_index(
            "idx_cart_items_customer_status_updated_at",
            "cart_items",
            ["customer_id", "status", "updated_at"],
        )
    if not _has_index(inspector, "cart_items", "idx_cart_items_customer_product_sku_status"):
        op.create_index(
            "idx_cart_items_customer_product_sku_status",
            "cart_items",
            ["customer_id", "product_id", "sku_id", "status"],
            unique=True,
        )


def downgrade() -> None:
    op.drop_index("idx_cart_items_customer_product_sku_status", table_name="cart_items")
    op.drop_index("idx_cart_items_customer_status_updated_at", table_name="cart_items")
    op.create_index(
        "idx_cart_items_customer_product_sku",
        "cart_items",
        ["customer_id", "product_id", "sku_id"],
        unique=True,
    )
    op.drop_index("ix_cart_items_checkout_order_id", table_name="cart_items")
    op.drop_index("ix_cart_items_status", table_name="cart_items")
    op.drop_constraint("fk_cart_items_checkout_order_id_orders", "cart_items", type_="foreignkey")
    op.drop_column("cart_items", "checkout_order_id")
    op.drop_column("cart_items", "status")
