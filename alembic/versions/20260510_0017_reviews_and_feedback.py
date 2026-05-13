"""add storefront reviews and feedback

Revision ID: 20260510_0017
Revises: 20260510_0016
Create Date: 2026-05-10 20:10:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20260510_0017"
down_revision = "20260510_0016"
branch_labels = None
depends_on = None


def _has_table(inspector: sa.Inspector, table_name: str) -> bool:
    return table_name in inspector.get_table_names()


def _has_index(inspector: sa.Inspector, table_name: str, index_name: str) -> bool:
    return any(index["name"] == index_name for index in inspector.get_indexes(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    json_type = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")
    review_status_enum = sa.Enum("published", "hidden", name="reviewstatus")
    feedback_type_enum = sa.Enum("suggestion", "bug", "other", name="feedbacktype")
    feedback_status_enum = sa.Enum("submitted", "processing", "resolved", name="feedbackstatus")

    if bind.dialect.name == "postgresql":
        review_status_enum.create(bind, checkfirst=True)
        feedback_type_enum.create(bind, checkfirst=True)
        feedback_status_enum.create(bind, checkfirst=True)

    if not _has_table(inspector, "product_reviews"):
        op.create_table(
            "product_reviews",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("product_id", sa.Integer(), nullable=False),
            sa.Column("order_id", sa.Integer(), nullable=False),
            sa.Column("order_item_id", sa.Integer(), nullable=False),
            sa.Column("customer_id", sa.Integer(), nullable=False),
            sa.Column("rating", sa.Integer(), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("images", json_type, nullable=True),
            sa.Column("is_anonymous", sa.Boolean(), nullable=False, server_default="false"),
            sa.Column("status", review_status_enum, nullable=False, server_default="published"),
            sa.Column("like_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["order_item_id"], ["order_items.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("order_item_id", name="uq_product_reviews_order_item_id"),
        )

    inspector = sa.inspect(bind)
    if not _has_index(inspector, "product_reviews", "ix_product_reviews_product_id"):
        op.create_index("ix_product_reviews_product_id", "product_reviews", ["product_id"])
    if not _has_index(inspector, "product_reviews", "ix_product_reviews_order_id"):
        op.create_index("ix_product_reviews_order_id", "product_reviews", ["order_id"])
    if not _has_index(inspector, "product_reviews", "ix_product_reviews_order_item_id"):
        op.create_index("ix_product_reviews_order_item_id", "product_reviews", ["order_item_id"])
    if not _has_index(inspector, "product_reviews", "ix_product_reviews_customer_id"):
        op.create_index("ix_product_reviews_customer_id", "product_reviews", ["customer_id"])
    if not _has_index(inspector, "product_reviews", "idx_product_reviews_product_status_created_at"):
        op.create_index(
            "idx_product_reviews_product_status_created_at",
            "product_reviews",
            ["product_id", "status", "created_at"],
        )
    if not _has_index(inspector, "product_reviews", "idx_product_reviews_customer_created_at"):
        op.create_index(
            "idx_product_reviews_customer_created_at",
            "product_reviews",
            ["customer_id", "created_at"],
        )

    if not _has_table(inspector, "product_review_likes"):
        op.create_table(
            "product_review_likes",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("review_id", sa.Integer(), nullable=False),
            sa.Column("customer_id", sa.Integer(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["review_id"], ["product_reviews.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )

    inspector = sa.inspect(bind)
    if not _has_index(inspector, "product_review_likes", "ix_product_review_likes_review_id"):
        op.create_index("ix_product_review_likes_review_id", "product_review_likes", ["review_id"])
    if not _has_index(inspector, "product_review_likes", "ix_product_review_likes_customer_id"):
        op.create_index("ix_product_review_likes_customer_id", "product_review_likes", ["customer_id"])
    if not _has_index(inspector, "product_review_likes", "idx_product_review_likes_review_created_at"):
        op.create_index(
            "idx_product_review_likes_review_created_at",
            "product_review_likes",
            ["review_id", "created_at"],
        )
    if not _has_index(inspector, "product_review_likes", "idx_product_review_likes_customer_review"):
        op.create_index(
            "idx_product_review_likes_customer_review",
            "product_review_likes",
            ["customer_id", "review_id"],
            unique=True,
        )

    if not _has_table(inspector, "feedback_entries"):
        op.create_table(
            "feedback_entries",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("customer_id", sa.Integer(), nullable=False),
            sa.Column("type", feedback_type_enum, nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("images", json_type, nullable=True),
            sa.Column("contact", sa.String(length=255), nullable=True),
            sa.Column("status", feedback_status_enum, nullable=False, server_default="submitted"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )

    inspector = sa.inspect(bind)
    if not _has_index(inspector, "feedback_entries", "ix_feedback_entries_customer_id"):
        op.create_index("ix_feedback_entries_customer_id", "feedback_entries", ["customer_id"])
    if not _has_index(inspector, "feedback_entries", "idx_feedback_entries_customer_created_at"):
        op.create_index(
            "idx_feedback_entries_customer_created_at",
            "feedback_entries",
            ["customer_id", "created_at"],
        )


def downgrade() -> None:
    op.drop_index("idx_feedback_entries_customer_created_at", table_name="feedback_entries")
    op.drop_index("ix_feedback_entries_customer_id", table_name="feedback_entries")
    op.drop_table("feedback_entries")

    op.drop_index("idx_product_review_likes_customer_review", table_name="product_review_likes")
    op.drop_index("idx_product_review_likes_review_created_at", table_name="product_review_likes")
    op.drop_index("ix_product_review_likes_customer_id", table_name="product_review_likes")
    op.drop_index("ix_product_review_likes_review_id", table_name="product_review_likes")
    op.drop_table("product_review_likes")

    op.drop_index("idx_product_reviews_customer_created_at", table_name="product_reviews")
    op.drop_index("idx_product_reviews_product_status_created_at", table_name="product_reviews")
    op.drop_index("ix_product_reviews_customer_id", table_name="product_reviews")
    op.drop_index("ix_product_reviews_order_item_id", table_name="product_reviews")
    op.drop_index("ix_product_reviews_order_id", table_name="product_reviews")
    op.drop_index("ix_product_reviews_product_id", table_name="product_reviews")
    op.drop_table("product_reviews")
