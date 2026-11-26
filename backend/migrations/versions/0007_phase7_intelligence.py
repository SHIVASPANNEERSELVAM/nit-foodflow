"""Phase 7: Owner Intelligence, Inventory Thresholds & Smart Alert Engine

Revision ID: 0007_phase7_intelligence
Revises: 0006_phase5_payments_receivable
Create Date: 2026-11-25 22:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

revision = "0007_phase7_intelligence"
down_revision = "0006_phase5_payments_receivable"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "inventory_thresholds",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("inventory_item_id", sa.Integer(), sa.ForeignKey("inventory_items.id", ondelete="CASCADE"), unique=True, nullable=False),
        sa.Column("minimum_stock", sa.Numeric(14, 3), server_default="0.000", nullable=False),
        sa.Column("reorder_level", sa.Numeric(14, 3), server_default="0.000", nullable=False),
        sa.Column("safety_stock", sa.Numeric(14, 3), server_default="0.000", nullable=False),
        sa.Column("maximum_stock", sa.Numeric(14, 3), server_default="0.000", nullable=False),
        sa.Column("preferred_supplier_id", sa.Integer(), sa.ForeignKey("suppliers.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_inventory_thresholds_inventory_item_id", "inventory_thresholds", ["inventory_item_id"], unique=True)

    op.create_table(
        "business_alerts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("alert_type", sa.String(50), nullable=False),
        sa.Column("category", sa.String(30), nullable=False),
        sa.Column("priority", sa.String(20), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("suggested_action", sa.Text(), server_default="", nullable=False),
        sa.Column("source_type", sa.String(40), nullable=False),
        sa.Column("source_id", sa.String(64), nullable=False),
        sa.Column("assigned_role", sa.String(30), nullable=True),
        sa.Column("assigned_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("is_read", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("status", sa.String(20), server_default="active", nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("resolved_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_business_alerts_alert_type", "business_alerts", ["alert_type"])
    op.create_index("ix_business_alerts_category", "business_alerts", ["category"])
    op.create_index("ix_business_alerts_priority", "business_alerts", ["priority"])
    op.create_index("ix_business_alerts_status", "business_alerts", ["status"])
    op.create_index("ix_business_alerts_source", "business_alerts", ["alert_type", "source_type", "source_id", "status"])

    op.create_table(
        "alert_acknowledgements",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("alert_id", sa.Integer(), sa.ForeignKey("business_alerts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action", sa.String(20), server_default="acknowledged", nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("resolution_note", sa.Text(), server_default="", nullable=False),
    )
    op.create_index("ix_alert_acknowledgements_alert_id", "alert_acknowledgements", ["alert_id"])


def downgrade():
    op.drop_table("alert_acknowledgements")
    op.drop_table("business_alerts")
    op.drop_table("inventory_thresholds")
