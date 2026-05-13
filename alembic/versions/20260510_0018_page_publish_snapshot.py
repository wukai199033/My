"""add page publish snapshots

Revision ID: 20260510_0018
Revises: 20260510_0017
Create Date: 2026-05-10 22:40:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20260510_0018"
down_revision = "20260510_0017"
branch_labels = None
depends_on = None


def _has_column(inspector: sa.Inspector, table_name: str, column_name: str) -> bool:
    return any(column["name"] == column_name for column in inspector.get_columns(table_name))


def _has_index(inspector: sa.Inspector, table_name: str, index_name: str) -> bool:
    return any(index["name"] == index_name for index in inspector.get_indexes(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not _has_column(inspector, "pages", "published_slug"):
        op.add_column("pages", sa.Column("published_slug", sa.String(length=255), nullable=True))
    if not _has_column(inspector, "pages", "published_navigation"):
        op.add_column("pages", sa.Column("published_navigation", sa.JSON(), nullable=True))
    if not _has_column(inspector, "pages", "published_schema"):
        op.add_column("pages", sa.Column("published_schema", sa.JSON(), nullable=True))
    if not _has_column(inspector, "pages", "published_at"):
        op.add_column("pages", sa.Column("published_at", sa.DateTime(timezone=True), nullable=True))
    if not _has_column(inspector, "page_templates", "template_navigation"):
        op.add_column("page_templates", sa.Column("template_navigation", sa.JSON(), nullable=True))

    inspector = sa.inspect(bind)
    if not _has_index(inspector, "pages", "ix_pages_published_slug"):
        op.create_index("ix_pages_published_slug", "pages", ["published_slug"], unique=True)

    op.execute(
        """
        UPDATE pages
        SET
            published_slug = COALESCE(published_slug, slug),
            published_navigation = COALESCE(published_navigation, CAST(navigation AS JSONB)),
            published_schema = COALESCE(published_schema, CAST(page_schema AS JSONB)),
            published_at = COALESCE(published_at, updated_at, created_at, now())
        WHERE status = 'published';
        """
    )
    op.execute(
        """
        UPDATE page_templates
        SET template_navigation = pages.navigation
        FROM pages
        WHERE page_templates.source_page_id = pages.id
          AND page_templates.template_navigation IS NULL;
        """
    )


def downgrade() -> None:
    op.drop_column("page_templates", "template_navigation")
    op.drop_index("ix_pages_published_slug", table_name="pages")
    op.drop_column("pages", "published_at")
    op.drop_column("pages", "published_schema")
    op.drop_column("pages", "published_navigation")
    op.drop_column("pages", "published_slug")
