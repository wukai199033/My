"""add storefront freight fields

Revision ID: 20260511_0022
Revises: 20260511_0021
Create Date: 2026-05-11 09:40:00
"""

from alembic import op
import sqlalchemy as sa


revision = "20260511_0022"
down_revision = "20260511_0021"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    product_columns = {column["name"] for column in inspector.get_columns("products")}
    if "freight_template_id" not in product_columns:
        op.add_column("products", sa.Column("freight_template_id", sa.Integer(), nullable=True))
    if "weight" not in product_columns:
        op.add_column("products", sa.Column("weight", sa.Numeric(12, 2), nullable=False, server_default="0"))

    product_indexes = {index["name"] for index in inspector.get_indexes("products")}
    if "ix_products_freight_template_id" not in product_indexes:
        op.create_index("ix_products_freight_template_id", "products", ["freight_template_id"])

    product_fks = {(fk["referred_table"], tuple(fk["constrained_columns"])) for fk in inspector.get_foreign_keys("products")}
    if ("freight_templates", ("freight_template_id",)) not in product_fks:
        op.create_foreign_key(
            "fk_products_freight_template_id",
            "products",
            "freight_templates",
            ["freight_template_id"],
            ["id"],
            ondelete="SET NULL",
        )

    order_columns = {column["name"] for column in inspector.get_columns("orders")}
    if "freight_amount" not in order_columns:
        op.add_column("orders", sa.Column("freight_amount", sa.Numeric(12, 2), nullable=False, server_default="0"))


def downgrade() -> None:
    op.drop_column("orders", "freight_amount")
    op.drop_constraint("fk_products_freight_template_id", "products", type_="foreignkey")
    op.drop_index("ix_products_freight_template_id", table_name="products")
    op.drop_column("products", "weight")
    op.drop_column("products", "freight_template_id")
