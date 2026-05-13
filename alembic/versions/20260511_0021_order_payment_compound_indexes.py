"""add order and payment compound indexes

Revision ID: 20260511_0021
Revises: 20260511_0020
Create Date: 2026-05-11 07:20:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20260511_0021"
down_revision = "20260511_0020"
branch_labels = None
depends_on = None


def _has_index(inspector: sa.Inspector, table_name: str, index_name: str) -> bool:
    return any(index["name"] == index_name for index in inspector.get_indexes(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not _has_index(inspector, "orders", "idx_orders_customer_status_id"):
        op.create_index("idx_orders_customer_status_id", "orders", ["customer_id", "status", "id"])
    if not _has_index(inspector, "orders", "idx_orders_status_payment_status_created_at"):
        op.create_index("idx_orders_status_payment_status_created_at", "orders", ["status", "payment_status", "created_at"])
    if not _has_index(inspector, "payments", "idx_payments_order_status_id"):
        op.create_index("idx_payments_order_status_id", "payments", ["order_id", "status", "id"])
    if not _has_index(inspector, "payments", "idx_payments_status_created_at"):
        op.create_index("idx_payments_status_created_at", "payments", ["status", "created_at"])


def downgrade() -> None:
    op.drop_index("idx_payments_status_created_at", table_name="payments")
    op.drop_index("idx_payments_order_status_id", table_name="payments")
    op.drop_index("idx_orders_status_payment_status_created_at", table_name="orders")
    op.drop_index("idx_orders_customer_status_id", table_name="orders")
