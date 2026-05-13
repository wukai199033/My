"""add site settings

Revision ID: 20260512_0029
Revises: 20260512_0028
Create Date: 2026-05-12 11:20:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20260512_0029"
down_revision = "20260512_0028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "site_settings" in set(inspector.get_table_names()):
        return

    op.create_table(
        "site_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("theme_config", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("app_shell_config", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("default_navigation", sa.JSON(), nullable=True),
        sa.Column("route_bindings", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("updated_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("site_settings")
