from alembic import op
import sqlalchemy as sa

revision = "0004_phase3_production_engine"
down_revision = "0003_phase2_purchasing_engine"
branch_labels = None
depends_on = None

def upgrade():
    # 1. Production Work Orders
    op.create_table(
        "production_work_orders",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("work_order_number", sa.String(32), unique=True, nullable=False),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id"), nullable=False),
        sa.Column("bom_id", sa.Integer(), sa.ForeignKey("boms.id"), nullable=False),
        sa.Column("bom_version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("planned_batch_quantity", sa.Numeric(10, 2), server_default="1.00", nullable=False),
        sa.Column("planned_output_quantity", sa.Numeric(14, 2), server_default="200.00", nullable=False),
        sa.Column("planned_production_date", sa.DateTime(), nullable=False),
        sa.Column("actual_production_date", sa.DateTime(), nullable=True),
        sa.Column("supervisor_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("status", sa.String(20), server_default="draft", nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("approved_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("approved_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_production_work_orders_number", "production_work_orders", ["work_order_number"], unique=True)
    op.create_index("ix_production_work_orders_status", "production_work_orders", ["status"])

    # 2. Production Material Issues
    op.create_table(
        "production_material_issues",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("work_order_id", sa.Integer(), sa.ForeignKey("production_work_orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("inventory_item_id", sa.Integer(), sa.ForeignKey("inventory_items.id"), nullable=False),
        sa.Column("planned_quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("actual_issued_quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("unit", sa.String(20), nullable=False),
        sa.Column("issue_date", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("issued_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
    )
    op.create_index("ix_production_material_issues_wo", "production_material_issues", ["work_order_id"])

    # 3. Production Runs
    op.create_table(
        "production_runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("work_order_id", sa.Integer(), sa.ForeignKey("production_work_orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id"), nullable=False),
        sa.Column("start_time", sa.DateTime(), nullable=True),
        sa.Column("end_time", sa.DateTime(), nullable=True),
        sa.Column("supervisor_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("actual_quantity_produced", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("good_quantity", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("rejected_quantity", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("damaged_packaging_quantity", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_production_runs_wo", "production_runs", ["work_order_id"])

    # 4. Production Material Consumptions
    op.create_table(
        "production_material_consumptions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("work_order_id", sa.Integer(), sa.ForeignKey("production_work_orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("production_run_id", sa.Integer(), sa.ForeignKey("production_runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("inventory_item_id", sa.Integer(), sa.ForeignKey("inventory_items.id"), nullable=False),
        sa.Column("planned_quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("actual_quantity_consumed", sa.Numeric(14, 3), nullable=False),
        sa.Column("damaged_quantity", sa.Numeric(14, 3), server_default="0", nullable=False),
        sa.Column("unit", sa.String(20), nullable=False),
        sa.Column("unit_cost", sa.Numeric(14, 4), server_default="0", nullable=False),
        sa.Column("total_cost", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
    )
    op.create_index("ix_production_material_consumptions_wo", "production_material_consumptions", ["work_order_id"])

    # 5. Production Expenses
    op.create_table(
        "production_expenses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("work_order_id", sa.Integer(), sa.ForeignKey("production_work_orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("expense_type", sa.String(40), nullable=False),
        sa.Column("description", sa.String(160), server_default="", nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_production_expenses_wo", "production_expenses", ["work_order_id"])

    # 6. Production Finished Goods Receipts
    op.create_table(
        "production_finished_goods_receipts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("work_order_id", sa.Integer(), sa.ForeignKey("production_work_orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("production_run_id", sa.Integer(), sa.ForeignKey("production_runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id"), nullable=False),
        sa.Column("inventory_item_id", sa.Integer(), sa.ForeignKey("inventory_items.id"), nullable=False),
        sa.Column("receipt_number", sa.String(32), unique=True, nullable=False),
        sa.Column("quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("unit_cost", sa.Numeric(14, 4), nullable=False),
        sa.Column("total_cost", sa.Numeric(14, 2), nullable=False),
        sa.Column("received_date", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("received_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
    )
    op.create_index("ix_production_fg_receipts_number", "production_finished_goods_receipts", ["receipt_number"], unique=True)
    op.create_index("ix_production_fg_receipts_wo", "production_finished_goods_receipts", ["work_order_id"])

    # 7. Production Variances
    op.create_table(
        "production_variances",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("work_order_id", sa.Integer(), sa.ForeignKey("production_work_orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("inventory_item_id", sa.Integer(), sa.ForeignKey("inventory_items.id"), nullable=True),
        sa.Column("variance_type", sa.String(30), nullable=False),
        sa.Column("planned_quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("actual_quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("quantity_variance", sa.Numeric(14, 3), nullable=False),
        sa.Column("percentage_variance", sa.Numeric(8, 2), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
    )
    op.create_index("ix_production_variances_wo", "production_variances", ["work_order_id"])

    # 8. Production Cost Summaries
    op.create_table(
        "production_cost_summaries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("work_order_id", sa.Integer(), sa.ForeignKey("production_work_orders.id", ondelete="CASCADE"), unique=True, nullable=False),
        sa.Column("material_cost", sa.Numeric(14, 2), nullable=False),
        sa.Column("labour_cost", sa.Numeric(14, 2), nullable=False),
        sa.Column("utility_cost", sa.Numeric(14, 2), nullable=False),
        sa.Column("total_production_cost", sa.Numeric(14, 2), nullable=False),
        sa.Column("planned_output", sa.Numeric(14, 2), nullable=False),
        sa.Column("good_output", sa.Numeric(14, 2), nullable=False),
        sa.Column("cost_per_packet", sa.Numeric(14, 4), nullable=False),
        sa.Column("yield_variance_pct", sa.Numeric(8, 2), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_production_cost_summaries_wo", "production_cost_summaries", ["work_order_id"], unique=True)


def downgrade():
    op.drop_table("production_cost_summaries")
    op.drop_table("production_variances")
    op.drop_table("production_finished_goods_receipts")
    op.drop_table("production_expenses")
    op.drop_table("production_material_consumptions")
    op.drop_table("production_runs")
    op.drop_table("production_material_issues")
    op.drop_table("production_work_orders")
