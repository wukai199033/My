"""add product sku and cart tables

Revision ID: 20260509_0009
Revises: 20260509_0008
Create Date: 2026-05-09 18:10:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20260509_0009"
down_revision = "20260509_0008"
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

    if not _has_table(inspector, "product_specs"):
        op.create_table(
            "product_specs",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
            sa.Column("name", sa.String(length=100), nullable=False),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
    inspector = sa.inspect(bind)
    if not _has_index(inspector, "product_specs", "ix_product_specs_product_id"):
        op.create_index("ix_product_specs_product_id", "product_specs", ["product_id"])

    if not _has_table(inspector, "product_spec_values"):
        op.create_table(
            "product_spec_values",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("spec_id", sa.Integer(), sa.ForeignKey("product_specs.id", ondelete="CASCADE"), nullable=False),
            sa.Column("value", sa.String(length=100), nullable=False),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
    inspector = sa.inspect(bind)
    if not _has_index(inspector, "product_spec_values", "ix_product_spec_values_spec_id"):
        op.create_index("ix_product_spec_values_spec_id", "product_spec_values", ["spec_id"])

    if not _has_table(inspector, "product_skus"):
        op.create_table(
            "product_skus",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
            sa.Column("sku_code", sa.String(length=100), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=True),
            sa.Column("price", sa.Numeric(12, 2), nullable=False),
            sa.Column("market_price", sa.Numeric(12, 2), nullable=True),
            sa.Column("stock", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("image", sa.String(length=500), nullable=True),
            sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
    inspector = sa.inspect(bind)
    if not _has_index(inspector, "product_skus", "ix_product_skus_product_id"):
        op.create_index("ix_product_skus_product_id", "product_skus", ["product_id"])
    if not _has_index(inspector, "product_skus", "ix_product_skus_sku_code"):
        op.create_index("ix_product_skus_sku_code", "product_skus", ["sku_code"], unique=True)

    if not _has_table(inspector, "product_sku_values"):
        op.create_table(
            "product_sku_values",
            sa.Column("sku_id", sa.Integer(), sa.ForeignKey("product_skus.id", ondelete="CASCADE"), primary_key=True),
            sa.Column("spec_value_id", sa.Integer(), sa.ForeignKey("product_spec_values.id", ondelete="CASCADE"), primary_key=True),
        )

    if not _has_table(inspector, "cart_items"):
        op.create_table(
            "cart_items",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="CASCADE"), nullable=False),
            sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
            sa.Column("sku_id", sa.Integer(), sa.ForeignKey("product_skus.id", ondelete="CASCADE"), nullable=False),
            sa.Column("quantity", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
    inspector = sa.inspect(bind)
    if not _has_index(inspector, "cart_items", "ix_cart_items_customer_id"):
        op.create_index("ix_cart_items_customer_id", "cart_items", ["customer_id"])
    if not _has_index(inspector, "cart_items", "ix_cart_items_product_id"):
        op.create_index("ix_cart_items_product_id", "cart_items", ["product_id"])
    if not _has_index(inspector, "cart_items", "ix_cart_items_sku_id"):
        op.create_index("ix_cart_items_sku_id", "cart_items", ["sku_id"])
    if not _has_index(inspector, "cart_items", "idx_cart_items_customer_product_sku"):
        op.create_index(
            "idx_cart_items_customer_product_sku",
            "cart_items",
            ["customer_id", "product_id", "sku_id"],
            unique=True,
        )

    if not _has_column(inspector, "order_items", "sku_id"):
        op.add_column("order_items", sa.Column("sku_id", sa.Integer(), nullable=True))
    if not _has_column(inspector, "order_items", "sku_code"):
        op.add_column("order_items", sa.Column("sku_code", sa.String(length=100), nullable=True))
    if not _has_column(inspector, "order_items", "sku_image"):
        op.add_column("order_items", sa.Column("sku_image", sa.String(length=500), nullable=True))
    if not _has_column(inspector, "order_items", "sku_specs"):
        op.add_column("order_items", sa.Column("sku_specs", sa.JSON(), nullable=True))
    inspector = sa.inspect(bind)
    if not _has_fk(inspector, "order_items", "fk_order_items_sku_id_product_skus"):
        op.create_foreign_key(
            "fk_order_items_sku_id_product_skus",
            "order_items",
            "product_skus",
            ["sku_id"],
            ["id"],
            ondelete="SET NULL",
        )

    product_rows = bind.execute(
        sa.text(
            """
            SELECT id, slug, price, market_price, stock, cover_image
            FROM products
            ORDER BY id
            """
        )
    ).mappings()
    existing_default_product_ids = set(
        bind.execute(
            sa.text(
                """
                SELECT product_id
                FROM product_skus
                WHERE is_default = true
                """
            )
        ).scalars()
    )
    sku_table = sa.table(
        "product_skus",
        sa.column("product_id", sa.Integer()),
        sa.column("sku_code", sa.String()),
        sa.column("title", sa.String()),
        sa.column("price", sa.Numeric(12, 2)),
        sa.column("market_price", sa.Numeric(12, 2)),
        sa.column("stock", sa.Integer()),
        sa.column("image", sa.String()),
        sa.column("is_default", sa.Boolean()),
    )
    sku_rows = [
        {
            "product_id": row["id"],
            "sku_code": f"{str(row['slug']).upper().replace('-', '_')}-DEFAULT-{row['id']}",
            "title": "默认规格",
            "price": row["price"],
            "market_price": row["market_price"],
            "stock": row["stock"] or 0,
            "image": row["cover_image"],
            "is_default": True,
        }
        for row in product_rows
        if row["id"] not in existing_default_product_ids
    ]
    if sku_rows:
        op.bulk_insert(sku_table, sku_rows)


def downgrade() -> None:
    op.drop_constraint("fk_order_items_sku_id_product_skus", "order_items", type_="foreignkey")
    op.drop_column("order_items", "sku_specs")
    op.drop_column("order_items", "sku_image")
    op.drop_column("order_items", "sku_code")
    op.drop_column("order_items", "sku_id")

    op.drop_index("idx_cart_items_customer_product_sku", table_name="cart_items")
    op.drop_index("ix_cart_items_sku_id", table_name="cart_items")
    op.drop_index("ix_cart_items_product_id", table_name="cart_items")
    op.drop_index("ix_cart_items_customer_id", table_name="cart_items")
    op.drop_table("cart_items")

    op.drop_table("product_sku_values")
    op.drop_index("ix_product_skus_sku_code", table_name="product_skus")
    op.drop_index("ix_product_skus_product_id", table_name="product_skus")
    op.drop_table("product_skus")
    op.drop_index("ix_product_spec_values_spec_id", table_name="product_spec_values")
    op.drop_table("product_spec_values")
    op.drop_index("ix_product_specs_product_id", table_name="product_specs")
    op.drop_table("product_specs")
