"""add customer points module

Revision ID: 20260509_0003
Revises: 20260509_0002
Create Date: 2026-05-09 09:00:00
"""

from alembic import op
import sqlalchemy as sa

revision = "20260509_0003"
down_revision = "20260509_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    customer_columns = {column["name"] for column in inspector.get_columns("customers")}
    if "points" not in customer_columns:
        op.add_column(
            "customers",
            sa.Column("points", sa.Integer(), nullable=False, server_default="0", comment="可用积分余额"),
        )

    if "points_records" not in tables:
        op.create_table(
            "points_records",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="CASCADE"), nullable=False),
            sa.Column("type", sa.String(length=20), nullable=False),
            sa.Column("points_change", sa.Integer(), nullable=False),
            sa.Column("balance_after", sa.Integer(), nullable=False),
            sa.Column("description", sa.String(length=255), nullable=True),
            sa.Column("source", sa.String(length=50), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )

    points_record_indexes = {index["name"] for index in sa.inspect(bind).get_indexes("points_records")}
    if "idx_customer_id_created_at" not in points_record_indexes:
        op.create_index("idx_customer_id_created_at", "points_records", ["customer_id", "created_at"])

    if "points_rules" not in tables:
        op.create_table(
            "points_rules",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("rule_key", sa.String(length=100), nullable=False, unique=True),
            sa.Column("rule_value", sa.String(length=255), nullable=False),
            sa.Column("description", sa.String(length=255), nullable=True),
            sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )

    op.execute(
        sa.text(
            """
            INSERT INTO points_rules (rule_key, rule_value, description, enabled)
            VALUES
                ('order_per_yuan', '1', '消费1元积1分', true),
                ('sign_in_points', '5', '签到积分数', true)
            ON CONFLICT (rule_key) DO NOTHING
            """
        )
    )


def downgrade() -> None:
    op.drop_table("points_rules")
    op.drop_index("idx_customer_id_created_at", table_name="points_records")
    op.drop_table("points_records")
    op.drop_column("customers", "points")
