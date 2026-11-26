from alembic import op
import sqlalchemy as sa

revision = "0001_phase1_schema"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("roles",
        sa.Column("id",sa.Integer(),primary_key=True),
        sa.Column("name",sa.String(30),nullable=False,unique=True),
        sa.Column("description",sa.String(200),nullable=False))
    op.create_table("users",
        sa.Column("id",sa.Integer(),primary_key=True),
        sa.Column("full_name",sa.String(120),nullable=False),
        sa.Column("email",sa.String(255),nullable=False,unique=True),
        sa.Column("password_hash",sa.String(255),nullable=False),
        sa.Column("role_id",sa.Integer(),sa.ForeignKey("roles.id"),nullable=False),
        sa.Column("is_active",sa.Boolean(),nullable=False),
        sa.Column("created_at",sa.DateTime(),nullable=False))
    op.create_index("ix_users_email","users",["email"],unique=True)
    op.create_table("customers",
        sa.Column("id",sa.Integer(),primary_key=True),sa.Column("code",sa.String(30),unique=True,nullable=False),
        sa.Column("name",sa.String(160),nullable=False),sa.Column("customer_type",sa.String(20),nullable=False),
        sa.Column("state",sa.String(80),nullable=False),sa.Column("state_code",sa.String(2),nullable=False),
        sa.Column("gstin",sa.String(15)),sa.Column("address",sa.Text(),nullable=False),sa.Column("is_active",sa.Boolean(),nullable=False))
    op.create_table("products",
        sa.Column("id",sa.Integer(),primary_key=True),sa.Column("sku",sa.String(40),unique=True,nullable=False),
        sa.Column("name",sa.String(160),nullable=False),sa.Column("pack_size_g",sa.Integer(),nullable=False),
        sa.Column("selling_price",sa.Numeric(12,2),nullable=False),sa.Column("gst_rate",sa.Numeric(5,2),nullable=False),
        sa.Column("hsn_code",sa.String(20),nullable=False),sa.Column("is_active",sa.Boolean(),nullable=False))
    op.create_table("inventory_items",
        sa.Column("id",sa.Integer(),primary_key=True),sa.Column("code",sa.String(40),unique=True,nullable=False),
        sa.Column("name",sa.String(160),nullable=False),sa.Column("category",sa.String(30),nullable=False),
        sa.Column("base_unit",sa.String(20),nullable=False),sa.Column("reorder_level",sa.Numeric(14,3),nullable=False),
        sa.Column("is_active",sa.Boolean(),nullable=False))
    op.create_table("boms",
        sa.Column("id",sa.Integer(),primary_key=True),sa.Column("product_id",sa.Integer(),sa.ForeignKey("products.id"),nullable=False),
        sa.Column("version",sa.Integer(),nullable=False),sa.Column("batch_yield_packets",sa.Integer(),nullable=False),
        sa.Column("is_active",sa.Boolean(),nullable=False),sa.UniqueConstraint("product_id","version",name="uq_bom_product_version"))
    op.create_table("bom_items",
        sa.Column("id",sa.Integer(),primary_key=True),sa.Column("bom_id",sa.Integer(),sa.ForeignKey("boms.id"),nullable=False),
        sa.Column("inventory_item_id",sa.Integer(),sa.ForeignKey("inventory_items.id"),nullable=False),
        sa.Column("quantity",sa.Numeric(14,4),nullable=False),sa.Column("unit",sa.String(20),nullable=False))
    op.create_table("stock_ledger",
        sa.Column("id",sa.Integer(),primary_key=True),sa.Column("inventory_item_id",sa.Integer(),sa.ForeignKey("inventory_items.id"),nullable=False),
        sa.Column("movement_type",sa.String(30),nullable=False),sa.Column("quantity_delta",sa.Numeric(14,3),nullable=False),
        sa.Column("unit_cost",sa.Numeric(14,4)),sa.Column("source_type",sa.String(30),nullable=False),
        sa.Column("source_id",sa.String(60),nullable=False),sa.Column("notes",sa.String(255),nullable=False),
        sa.Column("created_by",sa.Integer(),sa.ForeignKey("users.id")),sa.Column("created_at",sa.DateTime(),nullable=False))
    op.create_index("ix_stock_ledger_inventory_item_id","stock_ledger",["inventory_item_id"])
    op.create_table("stock_balances",
        sa.Column("id",sa.Integer(),primary_key=True),sa.Column("inventory_item_id",sa.Integer(),sa.ForeignKey("inventory_items.id"),unique=True,nullable=False),
        sa.Column("quantity",sa.Numeric(14,3),nullable=False),sa.Column("updated_at",sa.DateTime(),nullable=False))
    op.create_table("audit_logs",
        sa.Column("id",sa.Integer(),primary_key=True),sa.Column("user_id",sa.Integer(),sa.ForeignKey("users.id")),
        sa.Column("action",sa.String(80),nullable=False),sa.Column("entity_type",sa.String(60),nullable=False),
        sa.Column("entity_id",sa.String(60),nullable=False),sa.Column("details",sa.Text(),nullable=False),
        sa.Column("created_at",sa.DateTime(),nullable=False))

def downgrade():
    op.drop_table("audit_logs"); op.drop_table("stock_balances"); op.drop_index("ix_stock_ledger_inventory_item_id",table_name="stock_ledger")
    op.drop_table("stock_ledger"); op.drop_table("bom_items"); op.drop_table("boms"); op.drop_table("inventory_items")
    op.drop_table("products"); op.drop_table("customers"); op.drop_index("ix_users_email",table_name="users"); op.drop_table("users"); op.drop_table("roles")
