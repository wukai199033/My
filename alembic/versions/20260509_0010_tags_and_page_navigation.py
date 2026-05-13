"""add tag library and page navigation

Revision ID: 20260509_0010
Revises: 20260509_0009
Create Date: 2026-05-09 19:15:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20260509_0010"
down_revision = "20260509_0009"
branch_labels = None
depends_on = None


def _has_table(inspector: sa.Inspector, table_name: str) -> bool:
    return table_name in inspector.get_table_names()


def _has_index(inspector: sa.Inspector, table_name: str, index_name: str) -> bool:
    return any(index["name"] == index_name for index in inspector.get_indexes(table_name))


def _has_column(inspector: sa.Inspector, table_name: str, column_name: str) -> bool:
    return any(column["name"] == column_name for column in inspector.get_columns(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not _has_table(inspector, "tag_libraries"):
        op.create_table(
            "tag_libraries",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("name", sa.String(length=100), nullable=False),
            sa.Column("color", sa.String(length=20), nullable=False),
            sa.Column("description", sa.String(length=255), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )

    inspector = sa.inspect(bind)
    if not _has_index(inspector, "tag_libraries", "ix_tag_libraries_name"):
        op.create_index("ix_tag_libraries_name", "tag_libraries", ["name"], unique=True)

    if not _has_column(inspector, "pages", "navigation"):
        op.add_column("pages", sa.Column("navigation", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("pages", "navigation")
    op.drop_index("ix_tag_libraries_name", table_name="tag_libraries")
    op.drop_table("tag_libraries")
