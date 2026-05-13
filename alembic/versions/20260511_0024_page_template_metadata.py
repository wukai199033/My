"""add page template metadata

Revision ID: 20260511_0024
Revises: 20260511_0023
Create Date: 2026-05-11 21:30:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20260511_0024"
down_revision = "20260511_0023"
branch_labels = None
depends_on = None


def _has_column(inspector: sa.Inspector, table_name: str, column_name: str) -> bool:
    return any(column["name"] == column_name for column in inspector.get_columns(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not _has_column(inspector, "page_templates", "category"):
        op.add_column("page_templates", sa.Column("category", sa.String(length=100), nullable=True))
    if not _has_column(inspector, "page_templates", "is_system"):
        op.add_column("page_templates", sa.Column("is_system", sa.Boolean(), nullable=False, server_default="false"))

    op.execute(
        """
        UPDATE page_templates
        SET
            category = COALESCE(category, 'default'),
            is_system = COALESCE(is_system, false)
        """
    )


def downgrade() -> None:
    op.drop_column("page_templates", "is_system")
    op.drop_column("page_templates", "category")
