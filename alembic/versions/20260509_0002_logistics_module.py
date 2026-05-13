"""add logistics module

Revision ID: 20260509_0006
Revises: 20260509_0005
Create Date: 2026-05-09 12:40:00
"""

from alembic import op
import sqlalchemy as sa


revision = "20260509_0006"
down_revision = "20260509_0005"
branch_labels = None
depends_on = None


freight_billing_type = sa.Enum("by_piece", "by_weight", name="freightbillingtype")


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "logistics_companies" not in tables:
        op.create_table(
            "logistics_companies",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("name", sa.String(length=100), nullable=False),
            sa.Column("code", sa.String(length=50), nullable=False),
            sa.Column("phone", sa.String(length=30), nullable=True),
            sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )

    logistics_indexes = {index["name"] for index in sa.inspect(bind).get_indexes("logistics_companies")}
    if "ix_logistics_companies_name" not in logistics_indexes:
        op.create_index("ix_logistics_companies_name", "logistics_companies", ["name"])
    if "ix_logistics_companies_code" not in logistics_indexes:
        op.create_index("ix_logistics_companies_code", "logistics_companies", ["code"], unique=True)

    if "ship_addresses" not in tables:
        op.create_table(
            "ship_addresses",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("contact", sa.String(length=100), nullable=False),
            sa.Column("phone", sa.String(length=30), nullable=False),
            sa.Column("province", sa.String(length=50), nullable=False),
            sa.Column("city", sa.String(length=50), nullable=False),
            sa.Column("district", sa.String(length=50), nullable=False),
            sa.Column("detail", sa.String(length=255), nullable=False),
            sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )

    ship_indexes = {index["name"] for index in sa.inspect(bind).get_indexes("ship_addresses")}
    if "ix_ship_addresses_province" not in ship_indexes:
        op.create_index("ix_ship_addresses_province", "ship_addresses", ["province"])

    freight_billing_type.create(bind, checkfirst=True)
    if "freight_templates" not in tables:
        op.create_table(
            "freight_templates",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("name", sa.String(length=100), nullable=False),
            sa.Column("billing_type", freight_billing_type, nullable=False),
            sa.Column("rules", sa.JSON(), nullable=False),
            sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.UniqueConstraint("name", name="uq_freight_templates_name"),
        )

    order_columns = {column["name"] for column in sa.inspect(bind).get_columns("orders")}
    if "logistics_company_id" not in order_columns:
        op.add_column("orders", sa.Column("logistics_company_id", sa.Integer(), nullable=True))
    if "ship_address_id" not in order_columns:
        op.add_column("orders", sa.Column("ship_address_id", sa.Integer(), nullable=True))
    if "tracking_number" not in order_columns:
        op.add_column("orders", sa.Column("tracking_number", sa.String(length=128), nullable=True))

    foreign_keys = sa.inspect(bind).get_foreign_keys("orders")
    fk_specs = {(fk["referred_table"], tuple(fk["constrained_columns"])) for fk in foreign_keys}
    if ("logistics_companies", ("logistics_company_id",)) not in fk_specs:
        op.create_foreign_key(
            "fk_orders_logistics_company_id",
            "orders",
            "logistics_companies",
            ["logistics_company_id"],
            ["id"],
            ondelete="RESTRICT",
        )
    if ("ship_addresses", ("ship_address_id",)) not in fk_specs:
        op.create_foreign_key(
            "fk_orders_ship_address_id",
            "orders",
            "ship_addresses",
            ["ship_address_id"],
            ["id"],
            ondelete="RESTRICT",
        )


def downgrade() -> None:
    op.drop_constraint("fk_orders_ship_address_id", "orders", type_="foreignkey")
    op.drop_constraint("fk_orders_logistics_company_id", "orders", type_="foreignkey")
    op.drop_column("orders", "tracking_number")
    op.drop_column("orders", "ship_address_id")
    op.drop_column("orders", "logistics_company_id")

    op.drop_table("freight_templates")
    freight_billing_type.drop(op.get_bind(), checkfirst=True)

    op.drop_index("ix_ship_addresses_province", table_name="ship_addresses")
    op.drop_table("ship_addresses")

    op.drop_index("ix_logistics_companies_code", table_name="logistics_companies")
    op.drop_index("ix_logistics_companies_name", table_name="logistics_companies")
    op.drop_table("logistics_companies")
