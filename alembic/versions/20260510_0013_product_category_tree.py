"""add product category tree support

Revision ID: 20260510_0013
Revises: 20260509_0012
Create Date: 2026-05-10 11:30:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20260510_0013"
down_revision = "20260509_0012"
branch_labels = None
depends_on = None


def _has_column(inspector: sa.Inspector, table_name: str, column_name: str) -> bool:
    return any(column["name"] == column_name for column in inspector.get_columns(table_name))


def _has_index(inspector: sa.Inspector, table_name: str, index_name: str) -> bool:
    return any(index["name"] == index_name for index in inspector.get_indexes(table_name))


def _has_fk(inspector: sa.Inspector, table_name: str, constraint_name: str) -> bool:
    return any(foreign_key["name"] == constraint_name for foreign_key in inspector.get_foreign_keys(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not _has_column(inspector, "product_categories", "parent_id"):
        op.add_column("product_categories", sa.Column("parent_id", sa.Integer(), nullable=True))
    if not _has_column(inspector, "product_categories", "sort_order"):
        op.add_column(
            "product_categories",
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        )

    inspector = sa.inspect(bind)
    if not _has_index(inspector, "product_categories", "ix_product_categories_parent_id"):
        op.create_index("ix_product_categories_parent_id", "product_categories", ["parent_id"])
    if not _has_fk(inspector, "product_categories", "fk_product_categories_parent_id"):
        op.create_foreign_key(
            "fk_product_categories_parent_id",
            "product_categories",
            "product_categories",
            ["parent_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    op.drop_constraint("fk_product_categories_parent_id", "product_categories", type_="foreignkey")
    op.drop_index("ix_product_categories_parent_id", table_name="product_categories")
    op.drop_column("product_categories", "sort_order")
    op.drop_column("product_categories", "parent_id")
