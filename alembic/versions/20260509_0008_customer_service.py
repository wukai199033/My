"""add customer service tables

Revision ID: 20260509_0008
Revises: 20260509_0007
Create Date: 2026-05-09 15:20:00
"""

from __future__ import annotations

from alembic import op

from app.models import entities  # noqa: F401

revision = "20260509_0008"
down_revision = "20260509_0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    entities.CustomerServiceSetting.__table__.create(bind=bind, checkfirst=True)
    entities.CustomerServiceConversation.__table__.create(bind=bind, checkfirst=True)
    entities.CustomerServiceMessage.__table__.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    op.drop_table("cs_messages")
    op.drop_table("cs_conversations")
    op.drop_table("cs_settings")
