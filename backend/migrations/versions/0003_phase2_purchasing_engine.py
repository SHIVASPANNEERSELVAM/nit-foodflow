from alembic import op
import sqlalchemy as sa

revision = "0003_phase2_purchasing_engine"
down_revision = "0002_phase1_extended_fields"
branch_labels = None
depends_on = None

def upgrade():
    # 1. Suppliers Table
    op.create_table(
        "suppliers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(30), unique=True, nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("contact_person", sa.String(120), server_default="", nullable=False),
        sa.Column("phone", sa.String(30), server_default="", nullable=False),
        sa.Column("email", sa.String(120), server_default="", nullable=False),
        sa.Column("address", sa.Text(), server_default="", nullable=False),
        sa.Column("city", sa.String(80), server_default="", nullable=False),
        sa.Column("state", sa.String(80), server_default="", nullable=False),
        sa.Column("gstin", sa.String(15), nullable=True),
        sa.Column("payment_terms", sa.String(60), server_default="Net 30", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_suppliers_code", "suppliers", ["code"], unique=True)

    # 2. Purchases Table
    op.create_table(
        "purchases",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("purchase_number", sa.String(30), unique=True, nullable=False),
        sa.Column("supplier_id", sa.Integer(), sa.ForeignKey("suppliers.id"), nullable=False),
        sa.Column("supplier_invoice_no", sa.String(60), server_default="", nullable=False),
        sa.Column("purchase_date", sa.DateTime(), nullable=False),
        sa.Column("status", sa.String(20), server_default="draft", nullable=False),
        sa.Column("subtotal", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("tax_amount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("total_amount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("confirmed_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_purchases_number", "purchases", ["purchase_number"], unique=True)

    # 3. Purchase Items Table
    op.create_table(
        "purchase_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("purchase_id", sa.Integer(), sa.ForeignKey("purchases.id", ondelete="CASCADE"), nullable=False),
        sa.Column("inventory_item_id", sa.Integer(), sa.ForeignKey("inventory_items.id"), nullable=False),
        sa.Column("quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("unit", sa.String(20), nullable=False),
        sa.Column("unit_rate", sa.Numeric(14, 4), nullable=False),
        sa.Column("tax_pct", sa.Numeric(5, 2), server_default="0", nullable=False),
        sa.Column("line_subtotal", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("line_tax", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("line_total", sa.Numeric(14, 2), server_default="0", nullable=False),
    )
    op.create_index("ix_purchase_items_purchase_id", "purchase_items", ["purchase_id"])

    # 4. Valuation column in Stock Balances
    op.add_column("stock_balances", sa.Column("avg_cost", sa.Numeric(14, 4), server_default="0", nullable=False))

def downgrade():
    op.drop_column("stock_balances", "avg_cost")
    op.drop_table("purchase_items")
    op.drop_table("purchases")
    op.drop_table("suppliers")
