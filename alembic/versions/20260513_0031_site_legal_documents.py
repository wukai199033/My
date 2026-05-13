"""add site legal documents

Revision ID: 20260513_0031
Revises: 20260513_0030
Create Date: 2026-05-13 11:10:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20260513_0031"
down_revision = "20260513_0030"
branch_labels = None
depends_on = None


def _has_column(inspector: sa.Inspector, table_name: str, column_name: str) -> bool:
    return any(column["name"] == column_name for column in inspector.get_columns(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not _has_column(inspector, "site_settings", "legal_documents"):
        op.add_column(
            "site_settings",
            sa.Column("legal_documents", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if _has_column(inspector, "site_settings", "legal_documents"):
        op.drop_column("site_settings", "legal_documents")
