"""after sales module

Revision ID: 20260511_0004
Revises: 20260509_0001
Create Date: 2026-05-11 10:30:00
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260511_0004"
down_revision = "20260509_0001"
branch_labels = None
depends_on = None


risk_flag_enum = sa.Enum("normal", "whitelist", "suspicious", "blacklist", name="riskflag")
after_sale_type_enum = sa.Enum(
    "refund_only",
    "return_refund",
    "exchange",
    "reship",
    "repair",
    "price_guarantee",
    "compensation",
    name="aftersaletype",
)
after_sale_status_enum = sa.Enum(
    "applied",
    "approved",
    "wait_return",
    "returned",
    "checking",
    "finished",
    "rejected",
    "closed",
    name="aftersalestatus",
)
return_status_enum = sa.Enum("pending", "in_transit", "signed", "exception", name="returnstatus")
after_sale_evidence_type_enum = sa.Enum("image", "video", name="aftersaleevidencetype")
refund_record_status_enum = sa.Enum("pending", "success", "failed", name="refundrecordstatus")
payment_channel_enum = sa.Enum("wechat_pay", "alipay", "bank_card", name="paymentchannel")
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
    risk_flag_enum.create(bind, checkfirst=True)
    after_sale_type_enum.create(bind, checkfirst=True)
    after_sale_status_enum.create(bind, checkfirst=True)
    return_status_enum.create(bind, checkfirst=True)
    after_sale_evidence_type_enum.create(bind, checkfirst=True)
    refund_record_status_enum.create(bind, checkfirst=True)
    payment_channel_enum.create(bind, checkfirst=True)

    if not _has_column(inspector, "users", "risk_flag"):
        op.add_column("users", sa.Column("risk_flag", risk_flag_enum, nullable=False, server_default="normal"))
    if not _has_column(inspector, "customers", "risk_flag"):
        op.add_column("customers", sa.Column("risk_flag", risk_flag_enum, nullable=False, server_default="normal"))

    if _has_table(inspector, "return_warehouses"):
        return


def downgrade() -> None:
    op.drop_index("idx_refund_records_order_id_status", table_name="refund_records")
    op.drop_index("idx_refund_records_after_sale_id_created_at", table_name="refund_records")
    op.drop_index("ix_refund_records_refund_no", table_name="refund_records")
    op.drop_table("refund_records")

    op.drop_index("idx_after_sale_evidences_after_sale_id_created_at", table_name="after_sale_evidences")
    op.drop_table("after_sale_evidences")

    op.drop_index("idx_after_sale_logs_after_sale_id_created_at", table_name="after_sale_logs")
    op.drop_table("after_sale_logs")

    op.drop_index("idx_after_sales_highlight_status", table_name="after_sales")
    op.drop_index("idx_after_sales_customer_created_at", table_name="after_sales")
    op.drop_index("idx_after_sales_type_status_created_at", table_name="after_sales")
    op.drop_index("idx_after_sales_order_item_status", table_name="after_sales")
    op.drop_index("idx_after_sales_user_status_created_at", table_name="after_sales")
    op.drop_index("ix_after_sales_after_sale_no", table_name="after_sales")
    op.drop_table("after_sales")
    op.drop_table("return_warehouses")

    op.drop_column("customers", "risk_flag")
    op.drop_column("users", "risk_flag")

    bind = op.get_bind()
    payment_channel_enum.drop(bind, checkfirst=True)
    refund_record_status_enum.drop(bind, checkfirst=True)
    after_sale_evidence_type_enum.drop(bind, checkfirst=True)
    return_status_enum.drop(bind, checkfirst=True)
    after_sale_status_enum.drop(bind, checkfirst=True)
    after_sale_type_enum.drop(bind, checkfirst=True)
    risk_flag_enum.drop(bind, checkfirst=True)
