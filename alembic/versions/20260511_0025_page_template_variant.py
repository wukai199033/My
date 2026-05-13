"""add page template variant

Revision ID: 20260511_0025
Revises: 20260511_0024
Create Date: 2026-05-11 23:40:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20260511_0025"
down_revision = "20260511_0024"
branch_labels = None
depends_on = None


def _has_column(inspector: sa.Inspector, table_name: str, column_name: str) -> bool:
    return any(column["name"] == column_name for column in inspector.get_columns(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not _has_column(inspector, "page_templates", "variant"):
        op.add_column("page_templates", sa.Column("variant", sa.String(length=100), nullable=True))


def downgrade() -> None:
    op.drop_column("page_templates", "variant")
