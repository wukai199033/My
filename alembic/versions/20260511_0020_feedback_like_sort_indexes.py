"""add feedback and review like sort indexes

Revision ID: 20260511_0020
Revises: 20260510_0019
Create Date: 2026-05-11 05:50:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20260511_0020"
down_revision = "20260510_0019"
branch_labels = None
depends_on = None


def _has_index(inspector: sa.Inspector, table_name: str, index_name: str) -> bool:
    return any(index["name"] == index_name for index in inspector.get_indexes(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not _has_index(inspector, "product_reviews", "idx_product_reviews_like_count_created_at"):
        op.create_index(
            "idx_product_reviews_like_count_created_at",
            "product_reviews",
            ["like_count", "created_at"],
        )
    if not _has_index(inspector, "product_review_likes", "idx_product_review_likes_customer_created_at"):
        op.create_index(
            "idx_product_review_likes_customer_created_at",
            "product_review_likes",
            ["customer_id", "created_at"],
        )
    if not _has_index(inspector, "feedback_entries", "idx_feedback_entries_status_created_at"):
        op.create_index(
            "idx_feedback_entries_status_created_at",
            "feedback_entries",
            ["status", "created_at"],
        )
    if not _has_index(inspector, "feedback_entries", "idx_feedback_entries_type_created_at"):
        op.create_index(
            "idx_feedback_entries_type_created_at",
            "feedback_entries",
            ["type", "created_at"],
        )


def downgrade() -> None:
    op.drop_index("idx_feedback_entries_type_created_at", table_name="feedback_entries")
    op.drop_index("idx_feedback_entries_status_created_at", table_name="feedback_entries")
    op.drop_index("idx_product_review_likes_customer_created_at", table_name="product_review_likes")
    op.drop_index("idx_product_reviews_like_count_created_at", table_name="product_reviews")
