"""Phase 5: Payments, Allocations, Customer Ledger and Receivables

Revision ID: 0006_phase5_payments_receivable
Revises: 0005_phase4_sales_and_dispatch
Create Date: 2026-11-23 21:50:00.000000

"""
from alembic import op
import sqlalchemy as sa

revision = "0006_phase5_payments_receivable"
down_revision = "0005_phase4_sales_and_dispatch"
branch_labels = None
depends_on = None


def upgrade():
    # 1. Customer Payments Table
    op.create_table(
        "customer_payments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("receipt_number", sa.String(32), unique=True, nullable=False),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id"), nullable=False),
        sa.Column("payment_date", sa.DateTime(), nullable=False),
        sa.Column("amount_received", sa.Numeric(14, 2), nullable=False),
        sa.Column("allocated_amount", sa.Numeric(14, 2), server_default="0.00", nullable=False),
        sa.Column("unallocated_amount", sa.Numeric(14, 2), server_default="0.00", nullable=False),
        sa.Column("payment_method", sa.String(30), nullable=False),
        sa.Column("transaction_reference", sa.String(80), server_default="", nullable=False),
        sa.Column("bank_details", sa.String(160), server_default="", nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column("status", sa.String(20), server_default="posted", nullable=False),
        sa.Column("pdf_path", sa.String(255), server_default="", nullable=False),
        sa.Column("recorded_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_customer_payments_receipt_number", "customer_payments", ["receipt_number"], unique=True)
    op.create_index("ix_customer_payments_customer_id", "customer_payments", ["customer_id"])
    op.create_index("ix_customer_payments_payment_date", "customer_payments", ["payment_date"])
    op.create_index("ix_customer_payments_status", "customer_payments", ["status"])

    # 2. Payment Allocations Table
    op.create_table(
        "payment_allocations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("payment_id", sa.Integer(), sa.ForeignKey("customer_payments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("invoice_id", sa.Integer(), sa.ForeignKey("sales_invoices.id"), nullable=False),
        sa.Column("receivable_id", sa.Integer(), sa.ForeignKey("customer_receivables.id"), nullable=True),
        sa.Column("allocated_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("allocation_date", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("allocated_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_payment_allocations_payment_id", "payment_allocations", ["payment_id"])
    op.create_index("ix_payment_allocations_invoice_id", "payment_allocations", ["invoice_id"])
    op.create_index("ix_payment_allocations_receivable_id", "payment_allocations", ["receivable_id"])

    # 3. Customer Ledger Entries Table
    op.create_table(
        "customer_ledger_entries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id"), nullable=False),
        sa.Column("entry_date", sa.DateTime(), nullable=False),
        sa.Column("entry_type", sa.String(30), nullable=False),
        sa.Column("reference_type", sa.String(40), nullable=False),
        sa.Column("reference_id", sa.String(64), nullable=False),
        sa.Column("debit_amount", sa.Numeric(14, 2), server_default="0.00", nullable=False),
        sa.Column("credit_amount", sa.Numeric(14, 2), server_default="0.00", nullable=False),
        sa.Column("running_balance", sa.Numeric(14, 2), nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_customer_ledger_customer_id", "customer_ledger_entries", ["customer_id"])
    op.create_index("ix_customer_ledger_entry_date", "customer_ledger_entries", ["entry_date"])
    op.create_index("ix_customer_ledger_reference_id", "customer_ledger_entries", ["reference_id"])

    # 4. Payment Reminders Table
    op.create_table(
        "payment_reminders",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id"), nullable=False),
        sa.Column("invoice_id", sa.Integer(), sa.ForeignKey("sales_invoices.id"), nullable=True),
        sa.Column("reminder_date", sa.DateTime(), nullable=False),
        sa.Column("reminder_channel", sa.String(30), nullable=False),
        sa.Column("contact_person", sa.String(100), server_default="", nullable=False),
        sa.Column("contact_phone_or_email", sa.String(100), server_default="", nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column("response_status", sa.String(40), server_default="follow_up_needed", nullable=False),
        sa.Column("promised_payment_date", sa.DateTime(), nullable=True),
        sa.Column("recorded_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_payment_reminders_customer_id", "payment_reminders", ["customer_id"])
    op.create_index("ix_payment_reminders_invoice_id", "payment_reminders", ["invoice_id"])
    op.create_index("ix_payment_reminders_reminder_date", "payment_reminders", ["reminder_date"])


def downgrade():
    op.drop_table("payment_reminders")
    op.drop_table("customer_ledger_entries")
    op.drop_table("payment_allocations")
    op.drop_table("customer_payments")
