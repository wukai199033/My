"""add favorite items table

Revision ID: 20260510_0019
Revises: 20260510_0018
Create Date: 2026-05-10 23:10:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20260510_0019"
down_revision = "20260510_0018"
branch_labels = None
depends_on = None


def _has_table(inspector: sa.Inspector, table_name: str) -> bool:
    return table_name in inspector.get_table_names()


def _has_index(inspector: sa.Inspector, table_name: str, index_name: str) -> bool:
    return any(index["name"] == index_name for index in inspector.get_indexes(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not _has_table(inspector, "favorite_items"):
        op.create_table(
            "favorite_items",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="CASCADE"), nullable=False),
            sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
            sa.Column("sku_id", sa.Integer(), sa.ForeignKey("product_skus.id", ondelete="CASCADE"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )

    inspector = sa.inspect(bind)
    if not _has_index(inspector, "favorite_items", "ix_favorite_items_customer_id"):
        op.create_index("ix_favorite_items_customer_id", "favorite_items", ["customer_id"])
    if not _has_index(inspector, "favorite_items", "ix_favorite_items_product_id"):
        op.create_index("ix_favorite_items_product_id", "favorite_items", ["product_id"])
    if not _has_index(inspector, "favorite_items", "ix_favorite_items_sku_id"):
        op.create_index("ix_favorite_items_sku_id", "favorite_items", ["sku_id"])
    if not _has_index(inspector, "favorite_items", "idx_favorite_items_customer_updated_at"):
        op.create_index(
            "idx_favorite_items_customer_updated_at",
            "favorite_items",
            ["customer_id", "updated_at"],
        )
    if not _has_index(inspector, "favorite_items", "idx_favorite_items_customer_product_sku"):
        op.create_index(
            "idx_favorite_items_customer_product_sku",
            "favorite_items",
            ["customer_id", "product_id", "sku_id"],
            unique=True,
        )


def downgrade() -> None:
    op.drop_index("idx_favorite_items_customer_product_sku", table_name="favorite_items")
    op.drop_index("idx_favorite_items_customer_updated_at", table_name="favorite_items")
    op.drop_index("ix_favorite_items_sku_id", table_name="favorite_items")
    op.drop_index("ix_favorite_items_product_id", table_name="favorite_items")
    op.drop_index("ix_favorite_items_customer_id", table_name="favorite_items")
    op.drop_table("favorite_items")
