"""after sales realtime integrations

Revision ID: 20260511_0023
Revises: 20260511_0022
Create Date: 2026-05-11 18:45:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "20260511_0023"
down_revision = "20260511_0022"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = inspect(op.get_bind())
    columns = inspector.get_columns("refund_records")
    column_names = [col["name"] for col in columns]
    
    if "retry_count" not in column_names:
        op.add_column("refund_records", sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"))
    if "max_retry_count" not in column_names:
        op.add_column("refund_records", sa.Column("max_retry_count", sa.Integer(), nullable=False, server_default="3"))
    if "next_retry_at" not in column_names:
        op.add_column("refund_records", sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True))
    if "last_error" not in column_names:
        op.add_column("refund_records", sa.Column("last_error", sa.Text(), nullable=True))


def downgrade() -> None:
    inspector = inspect(op.get_bind())
    columns = inspector.get_columns("refund_records")
    column_names = [col["name"] for col in columns]
    
    if "last_error" in column_names:
        op.drop_column("refund_records", "last_error")
    if "next_retry_at" in column_names:
        op.drop_column("refund_records", "next_retry_at")
    if "max_retry_count" in column_names:
        op.drop_column("refund_records", "max_retry_count")
    if "retry_count" in column_names:
        op.drop_column("refund_records", "retry_count")