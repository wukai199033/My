"""add payment provider configs

Revision ID: 20260509_0004
Revises: 20260509_0003
Create Date: 2026-05-09 05:45:00
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20260509_0004"
down_revision = "20260509_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())
    index_names = {index["name"] for index in inspector.get_indexes("payment_provider_configs")} if "payment_provider_configs" in tables else set()

    op.execute(
        sa.text(
            """
            DO $$
            BEGIN
                IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'paymentchannel') THEN
                    CREATE TYPE paymentchannel AS ENUM ('wechat_pay', 'alipay');
                END IF;
            END$$;
            """
        )
    )

    if "payment_provider_configs" not in tables:
        op.create_table(
            "payment_provider_configs",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "channel",
                postgresql.ENUM("wechat_pay", "alipay", name="paymentchannel", create_type=False),
                nullable=False,
            ),
            sa.Column("merchant_name", sa.String(length=255), nullable=False),
            sa.Column("merchant_id", sa.String(length=128), nullable=False),
            sa.Column("app_id", sa.String(length=128), nullable=True),
            sa.Column("api_key", sa.String(length=255), nullable=True),
            sa.Column("private_key", sa.Text(), nullable=True),
            sa.Column("public_key", sa.Text(), nullable=True),
            sa.Column("callback_url", sa.String(length=500), nullable=True),
            sa.Column("is_sandbox", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("extra_config", sa.JSON(), nullable=True),
            sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
        index_names = set()

    if "ix_payment_provider_configs_channel" not in index_names:
        op.create_index("ix_payment_provider_configs_channel", "payment_provider_configs", ["channel"])


def downgrade() -> None:
    op.drop_index("ix_payment_provider_configs_channel", table_name="payment_provider_configs")
    op.drop_table("payment_provider_configs")
