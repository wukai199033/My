"""add user coupon instances

Revision ID: 20260509_0005
Revises: 20260509_0004
Create Date: 2026-05-09 11:20:00
"""

from alembic import op

from app.db.base import Base
from app.models import entities  # noqa: F401

revision = "20260509_0005"
down_revision = "20260509_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    bind = op.get_bind()
    entities.UserCoupon.__table__.drop(bind=bind, checkfirst=True)
