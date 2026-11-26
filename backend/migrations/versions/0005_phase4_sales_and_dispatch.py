from alembic import op
import sqlalchemy as sa

revision = "0005_phase4_sales_and_dispatch"
down_revision = "0004_phase3_production_engine"
branch_labels = None
depends_on = None

def upgrade():
    # 1. Sales Orders Table
    op.create_table(
        "sales_orders",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_number", sa.String(32), unique=True, nullable=False),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id"), nullable=False),
        sa.Column("salesman_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("order_date", sa.DateTime(), nullable=False),
        sa.Column("requested_delivery_date", sa.DateTime(), nullable=True),
        sa.Column("customer_shipping_address", sa.Text(), server_default="", nullable=False),
        sa.Column("customer_billing_address", sa.Text(), server_default="", nullable=False),
        sa.Column("place_of_supply", sa.String(80), nullable=False),
        sa.Column("place_of_supply_state_code", sa.String(2), nullable=False),
        sa.Column("status", sa.String(20), server_default="draft", nullable=False),
        sa.Column("subtotal", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("discount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("taxable_amount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("cgst_amount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("sgst_amount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("igst_amount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("gst_amount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("grand_total", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("approved_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("approved_at", sa.DateTime(), nullable=True),
        sa.Column("rejection_reason", sa.Text(), server_default="", nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_sales_orders_number", "sales_orders", ["order_number"], unique=True)
    op.create_index("ix_sales_orders_status", "sales_orders", ["status"])
    op.create_index("ix_sales_orders_customer", "sales_orders", ["customer_id"])
    op.create_index("ix_sales_orders_salesman", "sales_orders", ["salesman_id"])

    # 2. Sales Order Items Table
    op.create_table(
        "sales_order_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("sales_order_id", sa.Integer(), sa.ForeignKey("sales_orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id"), nullable=False),
        sa.Column("product_sku", sa.String(40), nullable=False),
        sa.Column("product_name", sa.String(160), nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("hsn_code", sa.String(20), server_default="190590", nullable=False),
        sa.Column("ordered_quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("dispatched_quantity", sa.Numeric(14, 3), server_default="0", nullable=False),
        sa.Column("unit", sa.String(20), server_default="Packet", nullable=False),
        sa.Column("unit_selling_price", sa.Numeric(14, 4), nullable=False),
        sa.Column("discount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("gst_rate", sa.Numeric(5, 2), server_default="5.00", nullable=False),
        sa.Column("taxable_amount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("cgst_amount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("sgst_amount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("igst_amount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("tax_amount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("line_total", sa.Numeric(14, 2), server_default="0", nullable=False),
    )
    op.create_index("ix_sales_order_items_so", "sales_order_items", ["sales_order_id"])

    # 3. Sales Order Approvals Table
    op.create_table(
        "sales_order_approvals",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("sales_order_id", sa.Integer(), sa.ForeignKey("sales_orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("approved_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action", sa.String(20), nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_sales_order_approvals_so", "sales_order_approvals", ["sales_order_id"])

    # 4. Sales Invoices Table
    op.create_table(
        "sales_invoices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("invoice_number", sa.String(32), unique=True, nullable=False),
        sa.Column("invoice_date", sa.DateTime(), nullable=False),
        sa.Column("sales_order_id", sa.Integer(), sa.ForeignKey("sales_orders.id"), nullable=False),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id"), nullable=False),
        sa.Column("seller_name", sa.String(160), server_default="FOODFLOW Packaged Foods Pvt Ltd", nullable=False),
        sa.Column("seller_gstin", sa.String(15), server_default="33AAAAF1234F1Z5", nullable=False),
        sa.Column("seller_state", sa.String(80), server_default="Tamil Nadu", nullable=False),
        sa.Column("seller_state_code", sa.String(2), server_default="33", nullable=False),
        sa.Column("seller_address", sa.Text(), server_default="Plot 12, Food Processing SEZ, Tiruchirappalli, Tamil Nadu 620015", nullable=False),
        sa.Column("buyer_name", sa.String(160), nullable=False),
        sa.Column("buyer_gstin", sa.String(15), nullable=True),
        sa.Column("buyer_billing_address", sa.Text(), server_default="", nullable=False),
        sa.Column("buyer_shipping_address", sa.Text(), server_default="", nullable=False),
        sa.Column("place_of_supply", sa.String(80), nullable=False),
        sa.Column("place_of_supply_state_code", sa.String(2), nullable=False),
        sa.Column("is_interstate", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("subtotal", sa.Numeric(14, 2), nullable=False),
        sa.Column("discount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("taxable_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("cgst_amount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("sgst_amount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("igst_amount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("gst_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("total_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("amount_in_words", sa.String(255), server_default="", nullable=False),
        sa.Column("payment_terms", sa.String(60), server_default="Immediate / Net 15", nullable=False),
        sa.Column("status", sa.String(20), server_default="issued", nullable=False),
        sa.Column("pdf_path", sa.String(255), server_default="", nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_sales_invoices_number", "sales_invoices", ["invoice_number"], unique=True)
    op.create_index("ix_sales_invoices_so", "sales_invoices", ["sales_order_id"])
    op.create_index("ix_sales_invoices_customer", "sales_invoices", ["customer_id"])

    # 5. Sales Invoice Items Table
    op.create_table(
        "sales_invoice_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("invoice_id", sa.Integer(), sa.ForeignKey("sales_invoices.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id"), nullable=False),
        sa.Column("product_sku", sa.String(40), nullable=False),
        sa.Column("product_name", sa.String(160), nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("hsn_code", sa.String(20), nullable=False),
        sa.Column("quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("unit", sa.String(20), server_default="Packet", nullable=False),
        sa.Column("unit_price", sa.Numeric(14, 4), nullable=False),
        sa.Column("discount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("taxable_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("gst_rate", sa.Numeric(5, 2), nullable=False),
        sa.Column("cgst_rate", sa.Numeric(5, 2), server_default="0", nullable=False),
        sa.Column("cgst_amount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("sgst_rate", sa.Numeric(5, 2), server_default="0", nullable=False),
        sa.Column("sgst_amount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("igst_rate", sa.Numeric(5, 2), server_default="0", nullable=False),
        sa.Column("igst_amount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("tax_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("line_total", sa.Numeric(14, 2), nullable=False),
    )
    op.create_index("ix_sales_invoice_items_invoice", "sales_invoice_items", ["invoice_id"])

    # 6. Dispatches Table
    op.create_table(
        "dispatches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dispatch_number", sa.String(32), unique=True, nullable=False),
        sa.Column("sales_order_id", sa.Integer(), sa.ForeignKey("sales_orders.id"), nullable=False),
        sa.Column("invoice_id", sa.Integer(), sa.ForeignKey("sales_invoices.id"), nullable=True),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id"), nullable=False),
        sa.Column("dispatch_date", sa.DateTime(), nullable=False),
        sa.Column("vehicle_number", sa.String(30), server_default="", nullable=False),
        sa.Column("transporter", sa.String(100), server_default="", nullable=False),
        sa.Column("delivery_reference", sa.String(60), server_default="", nullable=False),
        sa.Column("dispatched_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("status", sa.String(20), server_default="confirmed", nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_dispatches_number", "dispatches", ["dispatch_number"], unique=True)
    op.create_index("ix_dispatches_so", "dispatches", ["sales_order_id"])
    op.create_index("ix_dispatches_invoice", "dispatches", ["invoice_id"])

    # 7. Dispatch Items Table
    op.create_table(
        "dispatch_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dispatch_id", sa.Integer(), sa.ForeignKey("dispatches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id"), nullable=False),
        sa.Column("inventory_item_id", sa.Integer(), sa.ForeignKey("inventory_items.id"), nullable=False),
        sa.Column("quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("unit", sa.String(20), server_default="Packet", nullable=False),
        sa.Column("unit_cost", sa.Numeric(14, 4), server_default="0", nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
    )
    op.create_index("ix_dispatch_items_dispatch", "dispatch_items", ["dispatch_id"])

    # 8. Customer Receivables Table
    op.create_table(
        "customer_receivables",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id"), nullable=False),
        sa.Column("invoice_id", sa.Integer(), sa.ForeignKey("sales_invoices.id"), unique=True, nullable=False),
        sa.Column("invoice_total", sa.Numeric(14, 2), nullable=False),
        sa.Column("paid_amount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("outstanding_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("payment_status", sa.String(20), server_default="unpaid", nullable=False),
        sa.Column("due_date", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_customer_receivables_customer", "customer_receivables", ["customer_id"])
    op.create_index("ix_customer_receivables_invoice", "customer_receivables", ["invoice_id"], unique=True)


def downgrade():
    op.drop_table("customer_receivables")
    op.drop_table("dispatch_items")
    op.drop_table("dispatches")
    op.drop_table("sales_invoice_items")
    op.drop_table("sales_invoices")
    op.drop_table("sales_order_approvals")
    op.drop_table("sales_order_items")
    op.drop_table("sales_orders")
