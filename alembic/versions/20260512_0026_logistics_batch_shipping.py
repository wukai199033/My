"""logistics batch shipping and waybill printing

Revision ID: 20260512_0026
Revises: 20260511_0025
Create Date: 2026-05-12 10:00:00.000000
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260512_0026"
down_revision = "20260511_0025"
branch_labels = None
depends_on = None


def _has_table(inspector: sa.Inspector, table_name: str) -> bool:
    return table_name in inspector.get_table_names()


def _has_column(inspector: sa.Inspector, table_name: str, column_name: str) -> bool:
    return any(column["name"] == column_name for column in inspector.get_columns(table_name))


def _has_index(inspector: sa.Inspector, table_name: str, index_name: str) -> bool:
    return any(index["name"] == index_name for index in inspector.get_indexes(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not _has_table(inspector, "logistics_api_configs"):
        op.create_table(
            "logistics_api_configs",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("provider", sa.String(length=50), nullable=False),
            sa.Column("merchant_id", sa.String(length=128), nullable=True),
            sa.Column("api_key", sa.String(length=255), nullable=True),
            sa.Column("api_secret", sa.Text(), nullable=True),
            sa.Column("callback_url", sa.String(length=500), nullable=True),
            sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("extra_config", sa.JSON(), nullable=True),
            sa.Column("updated_by", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        inspector = sa.inspect(bind)

    if not _has_index(inspector, "logistics_api_configs", "ix_logistics_api_configs_provider"):
        op.create_index("ix_logistics_api_configs_provider", "logistics_api_configs", ["provider"], unique=True)

    if not _has_column(inspector, "orders", "is_waybill_printed"):
        op.add_column(
            "orders",
            sa.Column("is_waybill_printed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        )
    if not _has_column(inspector, "orders", "waybill_printed_at"):
        op.add_column("orders", sa.Column("waybill_printed_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("orders", "waybill_printed_at")
    op.drop_column("orders", "is_waybill_printed")
    op.drop_index("ix_logistics_api_configs_provider", table_name="logistics_api_configs")
    op.drop_table("logistics_api_configs")
