"""add coupon template and seckill

Revision ID: 20260509_0002
Revises: 20260509_0001
Create Date: 2026-05-09 09:30:00
"""

from alembic import op

from app.db.base import Base
from app.models import entities  # noqa: F401

revision = "20260509_0002"
down_revision = "20260509_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    bind = op.get_bind()
    entities.Seckill.__table__.drop(bind=bind, checkfirst=True)
    entities.CouponTemplate.__table__.drop(bind=bind, checkfirst=True)

