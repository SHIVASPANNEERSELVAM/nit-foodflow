from alembic import op
import sqlalchemy as sa

revision = "0002_phase1_extended_fields"
down_revision = "0001_phase1_schema"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("customers", sa.Column("contact_person", sa.String(120), server_default="", nullable=False))
    op.add_column("customers", sa.Column("phone", sa.String(30), server_default="", nullable=False))
    op.add_column("customers", sa.Column("email", sa.String(120), server_default="", nullable=False))
    op.add_column("customers", sa.Column("billing_address", sa.Text(), server_default="", nullable=False))
    op.add_column("customers", sa.Column("shipping_address", sa.Text(), server_default="", nullable=False))
    op.add_column("customers", sa.Column("city", sa.String(80), server_default="", nullable=False))
    op.add_column("customers", sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False))

    op.add_column("products", sa.Column("description", sa.Text(), server_default="", nullable=False))
    op.add_column("products", sa.Column("category", sa.String(60), server_default="Packaged Snacks", nullable=False))
    op.add_column("products", sa.Column("unit", sa.String(20), server_default="Packet", nullable=False))
    op.add_column("products", sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False))

    op.add_column("inventory_items", sa.Column("opening_quantity", sa.Numeric(14,3), server_default="0", nullable=False))
    op.add_column("inventory_items", sa.Column("opening_unit_cost", sa.Numeric(14,4), server_default="0", nullable=False))
    op.add_column("inventory_items", sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False))

def downgrade():
    op.drop_column("inventory_items", "created_at")
    op.drop_column("inventory_items", "opening_unit_cost")
    op.drop_column("inventory_items", "opening_quantity")

    op.drop_column("products", "created_at")
    op.drop_column("products", "unit")
    op.drop_column("products", "category")
    op.drop_column("products", "description")

    op.drop_column("customers", "created_at")
    op.drop_column("customers", "city")
    op.drop_column("customers", "shipping_address")
    op.drop_column("customers", "billing_address")
    op.drop_column("customers", "email")
    op.drop_column("customers", "phone")
    op.drop_column("customers", "contact_person")
