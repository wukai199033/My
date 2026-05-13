"""add seckill sku relation

Revision ID: 20260509_0011
Revises: 20260509_0010
Create Date: 2026-05-09 20:10:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20260509_0011"
down_revision = "20260509_0010"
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

    if not _has_column(inspector, "seckills", "sku_id"):
        op.add_column("seckills", sa.Column("sku_id", sa.Integer(), nullable=True))

    inspector = sa.inspect(bind)
    if not _has_index(inspector, "seckills", "ix_seckills_sku_id"):
        op.create_index("ix_seckills_sku_id", "seckills", ["sku_id"])
    if not _has_fk(inspector, "seckills", "fk_seckills_sku_id_product_skus"):
        op.create_foreign_key(
            "fk_seckills_sku_id_product_skus",
            "seckills",
            "product_skus",
            ["sku_id"],
            ["id"],
            ondelete="CASCADE",
        )

    default_sku_rows = bind.execute(
        sa.text(
            """
            SELECT p.id AS product_id, ps.id AS sku_id
            FROM products p
            JOIN product_skus ps ON ps.product_id = p.id
            WHERE ps.is_default = true
            """
        )
    ).mappings()
    default_sku_by_product = {row["product_id"]: row["sku_id"] for row in default_sku_rows}
    if default_sku_by_product:
        seckill_rows = bind.execute(sa.text("SELECT id, product_id FROM seckills")).mappings()
        for row in seckill_rows:
            sku_id = default_sku_by_product.get(row["product_id"])
            if sku_id is not None:
                bind.execute(
                    sa.text("UPDATE seckills SET sku_id = :sku_id WHERE id = :seckill_id"),
                    {"sku_id": sku_id, "seckill_id": row["id"]},
                )

    op.alter_column("seckills", "sku_id", nullable=False)


def downgrade() -> None:
    op.drop_constraint("fk_seckills_sku_id_product_skus", "seckills", type_="foreignkey")
    op.drop_index("ix_seckills_sku_id", table_name="seckills")
    op.drop_column("seckills", "sku_id")
