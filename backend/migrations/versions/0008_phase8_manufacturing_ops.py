"""Phase 8: Advanced Manufacturing Operations & Automation

Revision ID: 0008_phase8_manufacturing_ops
Revises: 0007_phase7_intelligence
Create Date: 2026-11-25 22:45:00.000000

"""
from alembic import op
import sqlalchemy as sa

revision = "0008_phase8_manufacturing_ops"
down_revision = "0007_phase7_intelligence"
branch_labels = None
depends_on = None


def upgrade():
    # Extend inventory_items with shelf-life config
    op.add_column("inventory_items", sa.Column("shelf_life_duration", sa.Integer(), nullable=True))
    op.add_column("inventory_items", sa.Column("shelf_life_unit", sa.String(10), server_default="days", nullable=False))
    op.add_column("inventory_items", sa.Column("expiry_tracking_enabled", sa.Boolean(), server_default=sa.text("false"), nullable=False))
    op.add_column("inventory_items", sa.Column("default_expiry_warning_days", sa.Integer(), server_default="30", nullable=False))

    op.create_table(
        "inventory_batches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("batch_number", sa.String(60), unique=True, nullable=False),
        sa.Column("inventory_item_id", sa.Integer(), sa.ForeignKey("inventory_items.id"), nullable=False),
        sa.Column("supplier_id", sa.Integer(), sa.ForeignKey("suppliers.id"), nullable=True),
        sa.Column("purchase_id", sa.Integer(), sa.ForeignKey("purchases.id"), nullable=True),
        sa.Column("production_work_order_id", sa.Integer(), sa.ForeignKey("production_work_orders.id"), nullable=True),
        sa.Column("goods_receipt_ref", sa.String(60), server_default="", nullable=False),
        sa.Column("manufacturing_date", sa.DateTime(), nullable=True),
        sa.Column("expiry_date", sa.DateTime(), nullable=True),
        sa.Column("initial_quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("available_quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("reserved_quantity", sa.Numeric(14, 3), server_default="0.000", nullable=False),
        sa.Column("unit", sa.String(20), nullable=False),
        sa.Column("unit_cost", sa.Numeric(14, 4), server_default="0.0000", nullable=False),
        sa.Column("batch_status", sa.String(30), server_default="available", nullable=False),
        sa.Column("quality_status", sa.String(30), server_default="approved", nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_inventory_batches_batch_number", "inventory_batches", ["batch_number"], unique=True)
    op.create_index("ix_inventory_batches_item_id", "inventory_batches", ["inventory_item_id"])
    op.create_index("ix_inventory_batches_expiry", "inventory_batches", ["expiry_date"])
    op.create_index("ix_inventory_batches_status", "inventory_batches", ["batch_status"])

    op.create_table(
        "batch_movements",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("batch_id", sa.Integer(), sa.ForeignKey("inventory_batches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("movement_type", sa.String(30), nullable=False),
        sa.Column("quantity_delta", sa.Numeric(14, 3), nullable=False),
        sa.Column("source_type", sa.String(40), nullable=False),
        sa.Column("source_id", sa.String(64), nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_batch_movements_batch_id", "batch_movements", ["batch_id"])

    op.create_table(
        "production_batch_consumptions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("work_order_id", sa.Integer(), sa.ForeignKey("production_work_orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("raw_batch_id", sa.Integer(), sa.ForeignKey("inventory_batches.id"), nullable=False),
        sa.Column("inventory_item_id", sa.Integer(), sa.ForeignKey("inventory_items.id"), nullable=False),
        sa.Column("quantity_consumed", sa.Numeric(14, 3), nullable=False),
        sa.Column("unit_cost", sa.Numeric(14, 4), server_default="0.0000", nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_prod_batch_cons_wo", "production_batch_consumptions", ["work_order_id"])
    op.create_index("ix_prod_batch_cons_raw", "production_batch_consumptions", ["raw_batch_id"])

    op.create_table(
        "finished_goods_batches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("batch_id", sa.Integer(), sa.ForeignKey("inventory_batches.id", ondelete="CASCADE"), unique=True, nullable=False),
        sa.Column("work_order_id", sa.Integer(), sa.ForeignKey("production_work_orders.id"), nullable=False),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id"), nullable=False),
        sa.Column("bom_id", sa.Integer(), sa.ForeignKey("boms.id"), nullable=False),
        sa.Column("bom_version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("good_quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("rejected_quantity", sa.Numeric(14, 3), server_default="0.000", nullable=False),
        sa.Column("production_date", sa.DateTime(), nullable=False),
        sa.Column("expiry_date", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_fg_batches_wo", "finished_goods_batches", ["work_order_id"])

    op.create_table(
        "batch_allocations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("batch_id", sa.Integer(), sa.ForeignKey("inventory_batches.id"), nullable=False),
        sa.Column("reference_type", sa.String(40), nullable=False),
        sa.Column("reference_id", sa.String(64), nullable=False),
        sa.Column("allocated_quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("is_fefo_override", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("override_reason", sa.Text(), server_default="", nullable=False),
        sa.Column("allocated_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_batch_allocations_batch_id", "batch_allocations", ["batch_id"])

    op.create_table(
        "expiry_actions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("batch_id", sa.Integer(), sa.ForeignKey("inventory_batches.id"), nullable=False),
        sa.Column("action_type", sa.String(20), nullable=False),
        sa.Column("quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("approval_status", sa.String(20), server_default="pending", nullable=False),
        sa.Column("stock_ledger_ref", sa.String(64), server_default="", nullable=False),
        sa.Column("requested_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("approved_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("approved_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_expiry_actions_batch_id", "expiry_actions", ["batch_id"])

    op.create_table(
        "production_plans",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("plan_number", sa.String(32), unique=True, nullable=False),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id"), nullable=False),
        sa.Column("bom_id", sa.Integer(), sa.ForeignKey("boms.id"), nullable=False),
        sa.Column("target_quantity", sa.Numeric(14, 2), nullable=False),
        sa.Column("target_date", sa.DateTime(), nullable=False),
        sa.Column("status", sa.String(30), server_default="draft", nullable=False),
        sa.Column("estimated_material_cost", sa.Numeric(14, 2), server_default="0.00", nullable=False),
        sa.Column("capacity_notes", sa.Text(), server_default="", nullable=False),
        sa.Column("work_order_id", sa.Integer(), sa.ForeignKey("production_work_orders.id"), nullable=True),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("approved_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("approved_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_production_plans_number", "production_plans", ["plan_number"], unique=True)
    op.create_index("ix_production_plans_status", "production_plans", ["status"])

    op.create_table(
        "production_plan_materials",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("plan_id", sa.Integer(), sa.ForeignKey("production_plans.id", ondelete="CASCADE"), nullable=False),
        sa.Column("inventory_item_id", sa.Integer(), sa.ForeignKey("inventory_items.id"), nullable=False),
        sa.Column("required_quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("available_quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("reserved_quantity", sa.Numeric(14, 3), server_default="0.000", nullable=False),
        sa.Column("shortage_quantity", sa.Numeric(14, 3), server_default="0.000", nullable=False),
        sa.Column("unit", sa.String(20), nullable=False),
        sa.Column("estimated_cost", sa.Numeric(14, 2), server_default="0.00", nullable=False),
    )
    op.create_index("ix_prod_plan_materials_plan_id", "production_plan_materials", ["plan_id"])

    op.create_table(
        "production_reservations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("plan_id", sa.Integer(), sa.ForeignKey("production_plans.id", ondelete="CASCADE"), nullable=False),
        sa.Column("inventory_item_id", sa.Integer(), sa.ForeignKey("inventory_items.id"), nullable=False),
        sa.Column("batch_id", sa.Integer(), sa.ForeignKey("inventory_batches.id"), nullable=True),
        sa.Column("reserved_quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("status", sa.String(20), server_default="active", nullable=False),
        sa.Column("reserved_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_prod_reservations_plan_id", "production_reservations", ["plan_id"])

    op.create_table(
        "purchase_suggestions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("suggestion_number", sa.String(32), unique=True, nullable=False),
        sa.Column("inventory_item_id", sa.Integer(), sa.ForeignKey("inventory_items.id"), nullable=False),
        sa.Column("source_type", sa.String(40), nullable=False),
        sa.Column("source_id", sa.String(64), nullable=False),
        sa.Column("required_quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("safety_stock", sa.Numeric(14, 3), server_default="0.000", nullable=False),
        sa.Column("available_eligible_stock", sa.Numeric(14, 3), server_default="0.000", nullable=False),
        sa.Column("incoming_po_quantity", sa.Numeric(14, 3), server_default="0.000", nullable=False),
        sa.Column("recommended_quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("preferred_supplier_id", sa.Integer(), sa.ForeignKey("suppliers.id"), nullable=True),
        sa.Column("last_purchase_price", sa.Numeric(14, 4), server_default="0.0000", nullable=False),
        sa.Column("avg_purchase_price", sa.Numeric(14, 4), server_default="0.0000", nullable=False),
        sa.Column("lead_time_days", sa.Integer(), server_default="5", nullable=False),
        sa.Column("priority", sa.String(20), server_default="medium", nullable=False),
        sa.Column("status", sa.String(20), server_default="pending", nullable=False),
        sa.Column("converted_po_id", sa.Integer(), sa.ForeignKey("purchases.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_purchase_suggestions_number", "purchase_suggestions", ["suggestion_number"], unique=True)
    op.create_index("ix_purchase_suggestions_item_id", "purchase_suggestions", ["inventory_item_id"])
    op.create_index("ix_purchase_suggestions_status", "purchase_suggestions", ["status"])

    op.create_table(
        "operating_expenses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("expense_number", sa.String(32), unique=True, nullable=False),
        sa.Column("expense_date", sa.DateTime(), nullable=False),
        sa.Column("category", sa.String(40), nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("tax_amount", sa.Numeric(14, 2), server_default="0.00", nullable=False),
        sa.Column("total_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("payment_method", sa.String(30), server_default="bank_transfer", nullable=False),
        sa.Column("supplier_id", sa.Integer(), sa.ForeignKey("suppliers.id"), nullable=True),
        sa.Column("payee_name", sa.String(160), server_default="", nullable=False),
        sa.Column("reference_document", sa.String(80), server_default="", nullable=False),
        sa.Column("approval_status", sa.String(20), server_default="draft", nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("approved_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("approved_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_operating_expenses_number", "operating_expenses", ["expense_number"], unique=True)
    op.create_index("ix_operating_expenses_category", "operating_expenses", ["category"])
    op.create_index("ix_operating_expenses_status", "operating_expenses", ["approval_status"])

    op.create_table(
        "supplier_invoices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("invoice_number", sa.String(40), unique=True, nullable=False),
        sa.Column("supplier_id", sa.Integer(), sa.ForeignKey("suppliers.id"), nullable=False),
        sa.Column("purchase_id", sa.Integer(), sa.ForeignKey("purchases.id"), nullable=True),
        sa.Column("invoice_date", sa.DateTime(), nullable=False),
        sa.Column("due_date", sa.DateTime(), nullable=False),
        sa.Column("taxable_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("tax_amount", sa.Numeric(14, 2), server_default="0.00", nullable=False),
        sa.Column("total_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("paid_amount", sa.Numeric(14, 2), server_default="0.00", nullable=False),
        sa.Column("outstanding_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("status", sa.String(20), server_default="unpaid", nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_supplier_invoices_number", "supplier_invoices", ["invoice_number"], unique=True)
    op.create_index("ix_supplier_invoices_supplier", "supplier_invoices", ["supplier_id"])
    op.create_index("ix_supplier_invoices_status", "supplier_invoices", ["status"])

    op.create_table(
        "supplier_payments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("payment_number", sa.String(32), unique=True, nullable=False),
        sa.Column("supplier_id", sa.Integer(), sa.ForeignKey("suppliers.id"), nullable=False),
        sa.Column("payment_date", sa.DateTime(), nullable=False),
        sa.Column("amount_paid", sa.Numeric(14, 2), nullable=False),
        sa.Column("allocated_amount", sa.Numeric(14, 2), server_default="0.00", nullable=False),
        sa.Column("unallocated_amount", sa.Numeric(14, 2), server_default="0.00", nullable=False),
        sa.Column("payment_method", sa.String(30), server_default="bank_transfer", nullable=False),
        sa.Column("transaction_reference", sa.String(80), server_default="", nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column("recorded_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_supplier_payments_number", "supplier_payments", ["payment_number"], unique=True)
    op.create_index("ix_supplier_payments_supplier", "supplier_payments", ["supplier_id"])

    op.create_table(
        "supplier_payment_allocations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("payment_id", sa.Integer(), sa.ForeignKey("supplier_payments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("supplier_invoice_id", sa.Integer(), sa.ForeignKey("supplier_invoices.id"), nullable=False),
        sa.Column("allocated_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_sup_pay_alloc_payment", "supplier_payment_allocations", ["payment_id"])
    op.create_index("ix_sup_pay_alloc_invoice", "supplier_payment_allocations", ["supplier_invoice_id"])

    op.create_table(
        "workflow_rules",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("rule_code", sa.String(50), unique=True, nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("category", sa.String(30), nullable=False),
        sa.Column("trigger_condition", sa.String(80), nullable=False),
        sa.Column("action_type", sa.String(80), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("config_json", sa.Text(), server_default="{}", nullable=False),
        sa.Column("last_run_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_workflow_rules_category", "workflow_rules", ["category"])

    op.create_table(
        "workflow_executions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("rule_id", sa.Integer(), sa.ForeignKey("workflow_rules.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("items_affected", sa.Integer(), server_default="0", nullable=False),
        sa.Column("summary", sa.Text(), server_default="", nullable=False),
        sa.Column("error_message", sa.Text(), server_default="", nullable=False),
        sa.Column("executed_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("executed_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_workflow_executions_rule_id", "workflow_executions", ["rule_id"])


def downgrade():
    op.drop_table("workflow_executions")
    op.drop_table("workflow_rules")
    op.drop_table("supplier_payment_allocations")
    op.drop_table("supplier_payments")
    op.drop_table("supplier_invoices")
    op.drop_table("operating_expenses")
    op.drop_table("purchase_suggestions")
    op.drop_table("production_reservations")
    op.drop_table("production_plan_materials")
    op.drop_table("production_plans")
    op.drop_table("expiry_actions")
    op.drop_table("batch_allocations")
    op.drop_table("finished_goods_batches")
    op.drop_table("production_batch_consumptions")
    op.drop_table("batch_movements")
    op.drop_table("inventory_batches")
    op.drop_column("inventory_items", "default_expiry_warning_days")
    op.drop_column("inventory_items", "expiry_tracking_enabled")
    op.drop_column("inventory_items", "shelf_life_unit")
    op.drop_column("inventory_items", "shelf_life_duration")
