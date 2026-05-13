"""add region codes for addresses

Revision ID: 20260512_0028
Revises: 20260512_0027
Create Date: 2026-05-12 15:20:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "20260512_0028"
down_revision = "20260512_0027"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = inspect(op.get_bind())
    
    ship_columns = inspector.get_columns("ship_addresses")
    ship_column_names = [col["name"] for col in ship_columns]
    if "province_code" not in ship_column_names:
        op.add_column("ship_addresses", sa.Column("province_code", sa.String(length=20), nullable=True))
    if "city_code" not in ship_column_names:
        op.add_column("ship_addresses", sa.Column("city_code", sa.String(length=20), nullable=True))
    if "district_code" not in ship_column_names:
        op.add_column("ship_addresses", sa.Column("district_code", sa.String(length=20), nullable=True))
    if "idx_ship_addresses_province_code" not in [idx["name"] for idx in inspector.get_indexes("ship_addresses")]:
        op.create_index("idx_ship_addresses_province_code", "ship_addresses", ["province_code"])
    if "idx_ship_addresses_district_code" not in [idx["name"] for idx in inspector.get_indexes("ship_addresses")]:
        op.create_index("idx_ship_addresses_district_code", "ship_addresses", ["district_code"])

    user_columns = inspector.get_columns("user_addresses")
    user_column_names = [col["name"] for col in user_columns]
    if "province_code" not in user_column_names:
        op.add_column("user_addresses", sa.Column("province_code", sa.String(length=20), nullable=True))
    if "city_code" not in user_column_names:
        op.add_column("user_addresses", sa.Column("city_code", sa.String(length=20), nullable=True))
    if "district_code" not in user_column_names:
        op.add_column("user_addresses", sa.Column("district_code", sa.String(length=20), nullable=True))
    if "idx_user_addresses_province_code" not in [idx["name"] for idx in inspector.get_indexes("user_addresses")]:
        op.create_index("idx_user_addresses_province_code", "user_addresses", ["province_code"])
    if "idx_user_addresses_district_code" not in [idx["name"] for idx in inspector.get_indexes("user_addresses")]:
        op.create_index("idx_user_addresses_district_code", "user_addresses", ["district_code"])


def downgrade() -> None:
    op.drop_index("idx_user_addresses_district_code", table_name="user_addresses")
    op.drop_index("idx_user_addresses_province_code", table_name="user_addresses")
    op.drop_column("user_addresses", "district_code")
    op.drop_column("user_addresses", "city_code")
    op.drop_column("user_addresses", "province_code")

    op.drop_index("idx_ship_addresses_district_code", table_name="ship_addresses")
    op.drop_index("idx_ship_addresses_province_code", table_name="ship_addresses")
    op.drop_column("ship_addresses", "district_code")
    op.drop_column("ship_addresses", "city_code")
    op.drop_column("ship_addresses", "province_code")
