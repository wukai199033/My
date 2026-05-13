"""initial schema

Revision ID: 20260509_0001
Revises:
Create Date: 2026-05-09 04:53:00
"""

from alembic import op

from app.db.base import Base
from app.models import entities  # noqa: F401

revision = "20260509_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())
