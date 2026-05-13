"""add form submissions

Revision ID: 20260510_0015
Revises: 20260510_0014
Create Date: 2026-05-10 21:30:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20260510_0015"
down_revision = "20260510_0014"
branch_labels = None
depends_on = None


def _has_table(inspector: sa.Inspector, table_name: str) -> bool:
    return table_name in inspector.get_table_names()


def _has_index(inspector: sa.Inspector, table_name: str, index_name: str) -> bool:
    return any(index["name"] == index_name for index in inspector.get_indexes(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not _has_table(inspector, "form_submissions"):
        op.create_table(
            "form_submissions",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("page_id", sa.Integer(), nullable=True),
            sa.Column("page_slug", sa.String(length=255), nullable=True),
            sa.Column("form_id", sa.String(length=100), nullable=True),
            sa.Column("form_title", sa.String(length=255), nullable=True),
            sa.Column(
                "data",
                sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
                nullable=False,
            ),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["page_id"], ["pages.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )

    inspector = sa.inspect(bind)
    if not _has_index(inspector, "form_submissions", "ix_form_submissions_page_id"):
        op.create_index("ix_form_submissions_page_id", "form_submissions", ["page_id"])
    if not _has_index(inspector, "form_submissions", "ix_form_submissions_page_slug"):
        op.create_index("ix_form_submissions_page_slug", "form_submissions", ["page_slug"])
    if not _has_index(inspector, "form_submissions", "ix_form_submissions_form_id"):
        op.create_index("ix_form_submissions_form_id", "form_submissions", ["form_id"])


def downgrade() -> None:
    op.drop_index("ix_form_submissions_form_id", table_name="form_submissions")
    op.drop_index("ix_form_submissions_page_slug", table_name="form_submissions")
    op.drop_index("ix_form_submissions_page_id", table_name="form_submissions")
    op.drop_table("form_submissions")
