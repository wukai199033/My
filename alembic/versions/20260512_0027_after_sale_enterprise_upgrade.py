"""after sale enterprise upgrade

Revision ID: 20260512_0027
Revises: 20260512_0026
Create Date: 2026-05-12 10:30:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260512_0027"
down_revision = "20260512_0026"
branch_labels = None
depends_on = None

json_type = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def _has_table(inspector: sa.Inspector, table_name: str) -> bool:
    return table_name in inspector.get_table_names()


def _has_column(inspector: sa.Inspector, table_name: str, column_name: str) -> bool:
    return any(column["name"] == column_name for column in inspector.get_columns(table_name))


def _has_index(inspector: sa.Inspector, table_name: str, index_name: str) -> bool:
    return any(index["name"] == index_name for index in inspector.get_indexes(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    for column_name, column in [
        ("province_code", sa.Column("province_code", sa.String(length=20), nullable=True)),
        ("city_code", sa.Column("city_code", sa.String(length=20), nullable=True)),
        ("district_code", sa.Column("district_code", sa.String(length=20), nullable=True)),
        ("province", sa.Column("province", sa.String(length=50), nullable=True)),
        ("city", sa.Column("city", sa.String(length=50), nullable=True)),
        ("district", sa.Column("district", sa.String(length=50), nullable=True)),
        ("detail_address", sa.Column("detail_address", sa.String(length=255), nullable=True)),
    ]:
        if not _has_column(inspector, "return_warehouses", column_name):
            op.add_column("return_warehouses", column)

    if not _has_table(inspector, "after_sale_type_configs"):
        op.create_table(
            "after_sale_type_configs",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("code", sa.String(length=64), nullable=False),
            sa.Column("name", sa.String(length=100), nullable=False),
            sa.Column("applicable_categories", json_type, nullable=True),
            sa.Column("validity_days", sa.Integer(), nullable=False, server_default="15"),
            sa.Column("evidence_template", json_type, nullable=True),
            sa.Column("status", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.UniqueConstraint("code"),
        )
        inspector = sa.inspect(bind)
    if not _has_index(inspector, "after_sale_type_configs", "ix_after_sale_type_configs_code"):
        op.create_index("ix_after_sale_type_configs_code", "after_sale_type_configs", ["code"])
    if not _has_index(inspector, "after_sale_type_configs", "idx_after_sale_type_configs_status"):
        op.create_index("idx_after_sale_type_configs_status", "after_sale_type_configs", ["status"])
    if not _has_index(inspector, "after_sale_type_configs", "idx_after_sale_type_configs_code_status"):
        op.create_index("idx_after_sale_type_configs_code_status", "after_sale_type_configs", ["code", "status"])

    for column_name, column in [
        ("service_type_code", sa.Column("service_type_code", sa.String(length=64), nullable=True)),
        ("flow_status", sa.Column("flow_status", sa.Integer(), nullable=False, server_default="0")),
        ("status_version", sa.Column("status_version", sa.Integer(), nullable=False, server_default="0")),
        ("trace_id", sa.Column("trace_id", sa.String(length=64), nullable=True)),
        ("return_address_token", sa.Column("return_address_token", sa.Text(), nullable=True)),
        ("inspection_status", sa.Column("inspection_status", sa.String(length=32), nullable=True)),
        ("inspection_tracking_no", sa.Column("inspection_tracking_no", sa.String(length=128), nullable=True)),
        ("inspection_photos", sa.Column("inspection_photos", json_type, nullable=True)),
        ("inspection_note", sa.Column("inspection_note", sa.Text(), nullable=True)),
        ("inspection_reject_reason", sa.Column("inspection_reject_reason", sa.Text(), nullable=True)),
        ("inspection_sensitive_hit", sa.Column("inspection_sensitive_hit", sa.Boolean(), nullable=False, server_default=sa.text("false"))),
        ("inspection_operator", sa.Column("inspection_operator", sa.String(length=100), nullable=True)),
        ("inspection_completed_at", sa.Column("inspection_completed_at", sa.DateTime(timezone=True), nullable=True)),
    ]:
        if not _has_column(inspector, "after_sales", column_name):
            op.add_column("after_sales", column)
    if not _has_index(inspector, "after_sales", "idx_after_sales_flow_status_created_at"):
        op.create_index("idx_after_sales_flow_status_created_at", "after_sales", ["flow_status", "created_at"])
    if not _has_index(inspector, "after_sales", "idx_after_sales_trace_id"):
        op.create_index("idx_after_sales_trace_id", "after_sales", ["trace_id"])

    for column_name, column in [
        ("from_flow_status", sa.Column("from_flow_status", sa.Integer(), nullable=True)),
        ("to_flow_status", sa.Column("to_flow_status", sa.Integer(), nullable=True)),
        ("duration_ms", sa.Column("duration_ms", sa.Numeric(12, 2), nullable=True)),
        ("trace_id", sa.Column("trace_id", sa.String(length=64), nullable=True)),
        ("detail", sa.Column("detail", json_type, nullable=True)),
    ]:
        if not _has_column(inspector, "after_sale_logs", column_name):
            op.add_column("after_sale_logs", column)

    if not _has_table(inspector, "after_sale_transaction_traces"):
        op.create_table(
            "after_sale_transaction_traces",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("trace_id", sa.String(length=64), nullable=False),
            sa.Column("after_sale_id", sa.Integer(), sa.ForeignKey("after_sales.id", ondelete="CASCADE"), nullable=False),
            sa.Column("branch_name", sa.String(length=64), nullable=False),
            sa.Column("branch_status", sa.String(length=32), nullable=False),
            sa.Column("payload", json_type, nullable=True),
            sa.Column("rollback_log", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
        inspector = sa.inspect(bind)
    if not _has_index(inspector, "after_sale_transaction_traces", "ix_after_sale_transaction_traces_trace_id"):
        op.create_index("ix_after_sale_transaction_traces_trace_id", "after_sale_transaction_traces", ["trace_id"])
    if not _has_index(inspector, "after_sale_transaction_traces", "idx_after_sale_transaction_traces_after_sale_branch"):
        op.create_index("idx_after_sale_transaction_traces_after_sale_branch", "after_sale_transaction_traces", ["after_sale_id", "branch_name"])
    if not _has_index(inspector, "after_sale_transaction_traces", "idx_after_sale_transaction_traces_trace_branch"):
        op.create_index("idx_after_sale_transaction_traces_trace_branch", "after_sale_transaction_traces", ["trace_id", "branch_name"])


def downgrade() -> None:
    op.drop_index("idx_after_sale_transaction_traces_trace_branch", table_name="after_sale_transaction_traces")
    op.drop_index("idx_after_sale_transaction_traces_after_sale_branch", table_name="after_sale_transaction_traces")
    op.drop_index("ix_after_sale_transaction_traces_trace_id", table_name="after_sale_transaction_traces")
    op.drop_table("after_sale_transaction_traces")

    op.drop_column("after_sale_logs", "detail")
    op.drop_column("after_sale_logs", "trace_id")
    op.drop_column("after_sale_logs", "duration_ms")
    op.drop_column("after_sale_logs", "to_flow_status")
    op.drop_column("after_sale_logs", "from_flow_status")

    op.drop_index("idx_after_sales_trace_id", table_name="after_sales")
    op.drop_index("idx_after_sales_flow_status_created_at", table_name="after_sales")
    op.drop_column("after_sales", "inspection_completed_at")
    op.drop_column("after_sales", "inspection_operator")
    op.drop_column("after_sales", "inspection_sensitive_hit")
    op.drop_column("after_sales", "inspection_reject_reason")
    op.drop_column("after_sales", "inspection_note")
    op.drop_column("after_sales", "inspection_photos")
    op.drop_column("after_sales", "inspection_tracking_no")
    op.drop_column("after_sales", "inspection_status")
    op.drop_column("after_sales", "return_address_token")
    op.drop_column("after_sales", "trace_id")
    op.drop_column("after_sales", "status_version")
    op.drop_column("after_sales", "flow_status")
    op.drop_column("after_sales", "service_type_code")

    op.drop_index("idx_after_sale_type_configs_code_status", table_name="after_sale_type_configs")
    op.drop_index("idx_after_sale_type_configs_status", table_name="after_sale_type_configs")
    op.drop_index("ix_after_sale_type_configs_code", table_name="after_sale_type_configs")
    op.drop_table("after_sale_type_configs")

    op.drop_column("return_warehouses", "detail_address")
    op.drop_column("return_warehouses", "district")
    op.drop_column("return_warehouses", "city")
    op.drop_column("return_warehouses", "province")
    op.drop_column("return_warehouses", "district_code")
    op.drop_column("return_warehouses", "city_code")
    op.drop_column("return_warehouses", "province_code")
