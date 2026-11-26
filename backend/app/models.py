from datetime import datetime
from decimal import Decimal
from sqlalchemy import String, Boolean, DateTime, ForeignKey, Numeric, Integer, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base

class Role(Base):
    __tablename__ = "roles"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(String(200), default="")

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    role: Mapped[Role] = relationship()

class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    customer_type: Mapped[str] = mapped_column(String(20), default="retailer")
    state: Mapped[str] = mapped_column(String(80), nullable=False)
    state_code: Mapped[str] = mapped_column(String(2), nullable=False)
    gstin: Mapped[str | None] = mapped_column(String(15))
    address: Mapped[str] = mapped_column(Text, default="")
    contact_person: Mapped[str] = mapped_column(String(120), default="")
    phone: Mapped[str] = mapped_column(String(30), default="")
    email: Mapped[str] = mapped_column(String(120), default="")
    billing_address: Mapped[str] = mapped_column(Text, default="")
    shipping_address: Mapped[str] = mapped_column(Text, default="")
    city: Mapped[str] = mapped_column(String(80), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    sku: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    pack_size_g: Mapped[int] = mapped_column(Integer, nullable=False)
    selling_price: Mapped[Decimal] = mapped_column(Numeric(12,2), nullable=False)
    gst_rate: Mapped[Decimal] = mapped_column(Numeric(5,2), default=Decimal("5.00"))
    hsn_code: Mapped[str] = mapped_column(String(20), default="21069099")
    description: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(60), default="Packaged Snacks")
    unit: Mapped[str] = mapped_column(String(20), default="Packet")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class InventoryItem(Base):
    __tablename__ = "inventory_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(30), nullable=False)  # raw_material, packaging, finished_goods
    base_unit: Mapped[str] = mapped_column(String(20), nullable=False)  # kg, litre, piece, packet
    reorder_level: Mapped[Decimal] = mapped_column(Numeric(14,3), default=Decimal("0"))
    opening_quantity: Mapped[Decimal] = mapped_column(Numeric(14,3), default=Decimal("0"))
    opening_unit_cost: Mapped[Decimal] = mapped_column(Numeric(14,4), default=Decimal("0"))
    shelf_life_duration: Mapped[int | None] = mapped_column(Integer, nullable=True)
    shelf_life_unit: Mapped[str] = mapped_column(String(10), default="days", nullable=False)
    expiry_tracking_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    default_expiry_warning_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class BOM(Base):
    __tablename__ = "boms"
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)
    batch_yield_packets: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    product: Mapped[Product] = relationship()
    items: Mapped[list["BOMItem"]] = relationship(back_populates="bom", cascade="all, delete-orphan")
    __table_args__ = (UniqueConstraint("product_id", "version", name="uq_bom_product_version"),)

class BOMItem(Base):
    __tablename__ = "bom_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    bom_id: Mapped[int] = mapped_column(ForeignKey("boms.id"), nullable=False)
    inventory_item_id: Mapped[int] = mapped_column(ForeignKey("inventory_items.id"), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(14,4), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    bom: Mapped[BOM] = relationship(back_populates="items")
    inventory_item: Mapped[InventoryItem] = relationship()

class StockLedger(Base):
    __tablename__ = "stock_ledger"
    id: Mapped[int] = mapped_column(primary_key=True)
    inventory_item_id: Mapped[int] = mapped_column(ForeignKey("inventory_items.id"), nullable=False, index=True)
    movement_type: Mapped[str] = mapped_column(String(30), nullable=False)
    quantity_delta: Mapped[Decimal] = mapped_column(Numeric(14,3), nullable=False)
    unit_cost: Mapped[Decimal | None] = mapped_column(Numeric(14,4))
    source_type: Mapped[str] = mapped_column(String(30), nullable=False)
    source_id: Mapped[str] = mapped_column(String(60), nullable=False)
    notes: Mapped[str] = mapped_column(String(255), default="")
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    inventory_item: Mapped[InventoryItem] = relationship()

class StockBalance(Base):
    __tablename__ = "stock_balances"
    id: Mapped[int] = mapped_column(primary_key=True)
    inventory_item_id: Mapped[int] = mapped_column(ForeignKey("inventory_items.id"), unique=True, nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(14,3), default=Decimal("0"), nullable=False)
    avg_cost: Mapped[Decimal] = mapped_column(Numeric(14,4), default=Decimal("0"), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    inventory_item: Mapped[InventoryItem] = relationship()

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(60), nullable=False)
    details: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    user: Mapped[User | None] = relationship()

# ============================================================
# PHASE 2: Supplier, Purchase, PurchaseItem
# ============================================================

class Supplier(Base):
    __tablename__ = "suppliers"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    contact_person: Mapped[str] = mapped_column(String(120), default="")
    phone: Mapped[str] = mapped_column(String(30), default="")
    email: Mapped[str] = mapped_column(String(120), default="")
    address: Mapped[str] = mapped_column(Text, default="")
    city: Mapped[str] = mapped_column(String(80), default="")
    state: Mapped[str] = mapped_column(String(80), default="")
    gstin: Mapped[str | None] = mapped_column(String(15))
    payment_terms: Mapped[str] = mapped_column(String(60), default="Net 30")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Purchase(Base):
    __tablename__ = "purchases"
    id: Mapped[int] = mapped_column(primary_key=True)
    purchase_number: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"), nullable=False)
    supplier_invoice_no: Mapped[str] = mapped_column(String(60), default="")
    purchase_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft, confirmed
    subtotal: Mapped[Decimal] = mapped_column(Numeric(14,2), default=Decimal("0"))
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(14,2), default=Decimal("0"))
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14,2), default=Decimal("0"))
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    confirmed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime)
    supplier: Mapped[Supplier] = relationship()
    items: Mapped[list["PurchaseItem"]] = relationship(back_populates="purchase", cascade="all, delete-orphan")
    creator: Mapped[User | None] = relationship(foreign_keys=[created_by])
    confirmer: Mapped[User | None] = relationship(foreign_keys=[confirmed_by])

class PurchaseItem(Base):
    __tablename__ = "purchase_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    purchase_id: Mapped[int] = mapped_column(ForeignKey("purchases.id"), nullable=False)
    inventory_item_id: Mapped[int] = mapped_column(ForeignKey("inventory_items.id"), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(14,3), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    unit_rate: Mapped[Decimal] = mapped_column(Numeric(14,4), nullable=False)
    tax_pct: Mapped[Decimal] = mapped_column(Numeric(5,2), default=Decimal("0"))
    line_subtotal: Mapped[Decimal] = mapped_column(Numeric(14,2), default=Decimal("0"))
    line_tax: Mapped[Decimal] = mapped_column(Numeric(14,2), default=Decimal("0"))
    line_total: Mapped[Decimal] = mapped_column(Numeric(14,2), default=Decimal("0"))
    purchase: Mapped[Purchase] = relationship(back_populates="items")
    inventory_item: Mapped[InventoryItem] = relationship()


# ============================================================
# PHASE 3: Production Management & Manufacturing Engine
# ============================================================

class ProductionWorkOrder(Base):
    __tablename__ = "production_work_orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    work_order_number: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    bom_id: Mapped[int] = mapped_column(ForeignKey("boms.id"), nullable=False)
    bom_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    planned_batch_quantity: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("1.00"), nullable=False)
    planned_output_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("200.00"), nullable=False)
    planned_production_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    actual_production_date: Mapped[datetime | None] = mapped_column(DateTime)
    supervisor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(20), default="draft", nullable=False)  # draft, planned, approved, in_progress, completed, cancelled
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    product: Mapped[Product] = relationship()
    bom: Mapped[BOM] = relationship()
    supervisor: Mapped[User | None] = relationship(foreign_keys=[supervisor_id])
    creator: Mapped[User | None] = relationship(foreign_keys=[created_by])
    approver: Mapped[User | None] = relationship(foreign_keys=[approved_by])
    material_issues: Mapped[list["ProductionMaterialIssue"]] = relationship(back_populates="work_order", cascade="all, delete-orphan")
    runs: Mapped[list["ProductionRun"]] = relationship(back_populates="work_order", cascade="all, delete-orphan")
    consumptions: Mapped[list["ProductionMaterialConsumption"]] = relationship(back_populates="work_order", cascade="all, delete-orphan")
    expenses: Mapped[list["ProductionExpense"]] = relationship(back_populates="work_order", cascade="all, delete-orphan")
    fg_receipts: Mapped[list["ProductionFinishedGoodsReceipt"]] = relationship(back_populates="work_order", cascade="all, delete-orphan")
    variances: Mapped[list["ProductionVariance"]] = relationship(back_populates="work_order", cascade="all, delete-orphan")
    cost_summary: Mapped["ProductionCostSummary | None"] = relationship(back_populates="work_order", uselist=False, cascade="all, delete-orphan")


class ProductionMaterialIssue(Base):
    __tablename__ = "production_material_issues"
    id: Mapped[int] = mapped_column(primary_key=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("production_work_orders.id", ondelete="CASCADE"), nullable=False, index=True)
    inventory_item_id: Mapped[int] = mapped_column(ForeignKey("inventory_items.id"), nullable=False)
    planned_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    actual_issued_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    issue_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    issued_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    notes: Mapped[str] = mapped_column(Text, default="")

    work_order: Mapped[ProductionWorkOrder] = relationship(back_populates="material_issues")
    inventory_item: Mapped[InventoryItem] = relationship()
    issuer: Mapped[User | None] = relationship()


class ProductionRun(Base):
    __tablename__ = "production_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("production_work_orders.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    start_time: Mapped[datetime | None] = mapped_column(DateTime)
    end_time: Mapped[datetime | None] = mapped_column(DateTime)
    supervisor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    actual_quantity_produced: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    good_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    rejected_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    damaged_packaging_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    work_order: Mapped[ProductionWorkOrder] = relationship(back_populates="runs")
    product: Mapped[Product] = relationship()
    supervisor: Mapped[User | None] = relationship()


class ProductionMaterialConsumption(Base):
    __tablename__ = "production_material_consumptions"
    id: Mapped[int] = mapped_column(primary_key=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("production_work_orders.id", ondelete="CASCADE"), nullable=False, index=True)
    production_run_id: Mapped[int | None] = mapped_column(ForeignKey("production_runs.id", ondelete="SET NULL"))
    inventory_item_id: Mapped[int] = mapped_column(ForeignKey("inventory_items.id"), nullable=False)
    planned_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    actual_quantity_consumed: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    damaged_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=Decimal("0"), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), default=Decimal("0"), nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="")

    work_order: Mapped[ProductionWorkOrder] = relationship(back_populates="consumptions")
    inventory_item: Mapped[InventoryItem] = relationship()


class ProductionExpense(Base):
    __tablename__ = "production_expenses"
    id: Mapped[int] = mapped_column(primary_key=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("production_work_orders.id", ondelete="CASCADE"), nullable=False, index=True)
    expense_type: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    work_order: Mapped[ProductionWorkOrder] = relationship(back_populates="expenses")


class ProductionFinishedGoodsReceipt(Base):
    __tablename__ = "production_finished_goods_receipts"
    id: Mapped[int] = mapped_column(primary_key=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("production_work_orders.id", ondelete="CASCADE"), nullable=False, index=True)
    production_run_id: Mapped[int | None] = mapped_column(ForeignKey("production_runs.id", ondelete="SET NULL"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    inventory_item_id: Mapped[int] = mapped_column(ForeignKey("inventory_items.id"), nullable=False)
    receipt_number: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    received_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    received_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))

    work_order: Mapped[ProductionWorkOrder] = relationship(back_populates="fg_receipts")
    product: Mapped[Product] = relationship()
    inventory_item: Mapped[InventoryItem] = relationship()
    receiver: Mapped[User | None] = relationship()


class ProductionVariance(Base):
    __tablename__ = "production_variances"
    id: Mapped[int] = mapped_column(primary_key=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("production_work_orders.id", ondelete="CASCADE"), nullable=False, index=True)
    inventory_item_id: Mapped[int | None] = mapped_column(ForeignKey("inventory_items.id"))
    variance_type: Mapped[str] = mapped_column(String(30), nullable=False)  # "material_consumption", "yield"
    planned_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    actual_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    quantity_variance: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    percentage_variance: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)  # "within_plan", "overconsumption", "underconsumption", "not_applicable"
    notes: Mapped[str] = mapped_column(Text, default="")

    work_order: Mapped[ProductionWorkOrder] = relationship(back_populates="variances")
    inventory_item: Mapped[InventoryItem | None] = relationship()


class ProductionCostSummary(Base):
    __tablename__ = "production_cost_summaries"
    id: Mapped[int] = mapped_column(primary_key=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("production_work_orders.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    material_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    labour_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    utility_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_production_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    planned_output: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    good_output: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    cost_per_packet: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    yield_variance_pct: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    work_order: Mapped[ProductionWorkOrder] = relationship(back_populates="cost_summary")


# ============================================================
# PHASE 4: Sales Orders, GST Invoicing & Dispatch Engine
# ============================================================

class SalesOrder(Base):
    __tablename__ = "sales_orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_number: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    salesman_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    order_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    requested_delivery_date: Mapped[datetime | None] = mapped_column(DateTime)
    customer_shipping_address: Mapped[str] = mapped_column(Text, default="", nullable=False)
    customer_billing_address: Mapped[str] = mapped_column(Text, default="", nullable=False)
    place_of_supply: Mapped[str] = mapped_column(String(80), nullable=False)
    place_of_supply_state_code: Mapped[str] = mapped_column(String(2), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="draft", nullable=False)  # draft, submitted, under_review, approved, partially_dispatched, dispatched, rejected, cancelled
    subtotal: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    discount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    taxable_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    cgst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    sgst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    igst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    gst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    grand_total: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime)
    rejection_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    customer: Mapped[Customer] = relationship()
    salesman: Mapped[User] = relationship(foreign_keys=[salesman_id])
    approver: Mapped[User | None] = relationship(foreign_keys=[approved_by])
    items: Mapped[list["SalesOrderItem"]] = relationship(back_populates="order", cascade="all, delete-orphan")
    approvals: Mapped[list["SalesOrderApproval"]] = relationship(back_populates="order", cascade="all, delete-orphan")
    invoices: Mapped[list["SalesInvoice"]] = relationship(back_populates="order")
    dispatches: Mapped[list["Dispatch"]] = relationship(back_populates="order")


class SalesOrderItem(Base):
    __tablename__ = "sales_order_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    sales_order_id: Mapped[int] = mapped_column(ForeignKey("sales_orders.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    product_sku: Mapped[str] = mapped_column(String(40), nullable=False)
    product_name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    hsn_code: Mapped[str] = mapped_column(String(20), default="190590", nullable=False)
    ordered_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    dispatched_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=Decimal("0"), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), default="Packet", nullable=False)
    unit_selling_price: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    discount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    gst_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("5.00"), nullable=False)
    taxable_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    cgst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    sgst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    igst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)

    order: Mapped[SalesOrder] = relationship(back_populates="items")
    product: Mapped[Product] = relationship()


class SalesOrderApproval(Base):
    __tablename__ = "sales_order_approvals"
    id: Mapped[int] = mapped_column(primary_key=True)
    sales_order_id: Mapped[int] = mapped_column(ForeignKey("sales_orders.id", ondelete="CASCADE"), nullable=False, index=True)
    approved_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    action: Mapped[str] = mapped_column(String(20), nullable=False)  # approved, rejected, correction_requested
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    order: Mapped[SalesOrder] = relationship(back_populates="approvals")
    approver: Mapped[User] = relationship()


class SalesInvoice(Base):
    __tablename__ = "sales_invoices"
    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_number: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    invoice_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    sales_order_id: Mapped[int] = mapped_column(ForeignKey("sales_orders.id"), nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    seller_name: Mapped[str] = mapped_column(String(160), default="FOODFLOW Packaged Foods Pvt Ltd", nullable=False)
    seller_gstin: Mapped[str] = mapped_column(String(15), default="33AAAAF1234F1Z5", nullable=False)
    seller_state: Mapped[str] = mapped_column(String(80), default="Tamil Nadu", nullable=False)
    seller_state_code: Mapped[str] = mapped_column(String(2), default="33", nullable=False)
    seller_address: Mapped[str] = mapped_column(Text, default="Plot 12, Food Processing SEZ, Tiruchirappalli, Tamil Nadu 620015", nullable=False)
    buyer_name: Mapped[str] = mapped_column(String(160), nullable=False)
    buyer_gstin: Mapped[str | None] = mapped_column(String(15))
    buyer_billing_address: Mapped[str] = mapped_column(Text, default="", nullable=False)
    buyer_shipping_address: Mapped[str] = mapped_column(Text, default="", nullable=False)
    place_of_supply: Mapped[str] = mapped_column(String(80), nullable=False)
    place_of_supply_state_code: Mapped[str] = mapped_column(String(2), nullable=False)
    is_interstate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    discount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    taxable_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    cgst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    sgst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    igst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    gst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    amount_in_words: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    payment_terms: Mapped[str] = mapped_column(String(60), default="Immediate / Net 15", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="issued", nullable=False)  # issued, cancelled, paid
    pdf_path: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    order: Mapped[SalesOrder] = relationship(back_populates="invoices")
    customer: Mapped[Customer] = relationship()
    creator: Mapped[User | None] = relationship()
    items: Mapped[list["SalesInvoiceItem"]] = relationship(back_populates="invoice", cascade="all, delete-orphan")
    receivable: Mapped["CustomerReceivable | None"] = relationship(back_populates="invoice", uselist=False, cascade="all, delete-orphan")


class SalesInvoiceItem(Base):
    __tablename__ = "sales_invoice_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("sales_invoices.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    product_sku: Mapped[str] = mapped_column(String(40), nullable=False)
    product_name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    hsn_code: Mapped[str] = mapped_column(String(20), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), default="Packet", nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    discount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    taxable_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    gst_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    cgst_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0"), nullable=False)
    cgst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    sgst_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0"), nullable=False)
    sgst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    igst_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0"), nullable=False)
    igst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    invoice: Mapped[SalesInvoice] = relationship(back_populates="items")
    product: Mapped[Product] = relationship()


class Dispatch(Base):
    __tablename__ = "dispatches"
    id: Mapped[int] = mapped_column(primary_key=True)
    dispatch_number: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    sales_order_id: Mapped[int] = mapped_column(ForeignKey("sales_orders.id"), nullable=False, index=True)
    invoice_id: Mapped[int | None] = mapped_column(ForeignKey("sales_invoices.id"), index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    dispatch_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    vehicle_number: Mapped[str] = mapped_column(String(30), default="", nullable=False)
    transporter: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    delivery_reference: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    dispatched_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(20), default="confirmed", nullable=False)  # draft, confirmed, cancelled
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    order: Mapped[SalesOrder] = relationship(back_populates="dispatches")
    invoice: Mapped[SalesInvoice | None] = relationship()
    customer: Mapped[Customer] = relationship()
    dispatcher: Mapped[User | None] = relationship()
    items: Mapped[list["DispatchItem"]] = relationship(back_populates="dispatch", cascade="all, delete-orphan")


class DispatchItem(Base):
    __tablename__ = "dispatch_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    dispatch_id: Mapped[int] = mapped_column(ForeignKey("dispatches.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    inventory_item_id: Mapped[int] = mapped_column(ForeignKey("inventory_items.id"), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), default="Packet", nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), default=Decimal("0"), nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)

    dispatch: Mapped[Dispatch] = relationship(back_populates="items")
    product: Mapped[Product] = relationship()
    inventory_item: Mapped[InventoryItem] = relationship()


class CustomerReceivable(Base):
    __tablename__ = "customer_receivables"
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False, index=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("sales_invoices.id"), unique=True, nullable=False, index=True)
    invoice_total: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)
    outstanding_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    payment_status: Mapped[str] = mapped_column(String(20), default="unpaid", nullable=False)  # unpaid, partially_paid, paid, overdue
    due_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    customer: Mapped[Customer] = relationship()
    invoice: Mapped[SalesInvoice] = relationship(back_populates="receivable")


# ============================================================
# PHASE 5: Payments, Allocations, Customer Ledger & Receivables
# ============================================================

class CustomerPayment(Base):
    __tablename__ = "customer_payments"
    id: Mapped[int] = mapped_column(primary_key=True)
    receipt_number: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False, index=True)
    payment_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    amount_received: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    allocated_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    unallocated_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    payment_method: Mapped[str] = mapped_column(String(30), nullable=False)  # cash, upi, bank_transfer, cheque, other
    transaction_reference: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    bank_details: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="posted", nullable=False)  # posted, draft, cancelled
    pdf_path: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    recorded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    customer: Mapped[Customer] = relationship()
    recorder: Mapped[User | None] = relationship()
    allocations: Mapped[list["PaymentAllocation"]] = relationship(back_populates="payment", cascade="all, delete-orphan")


class PaymentAllocation(Base):
    __tablename__ = "payment_allocations"
    id: Mapped[int] = mapped_column(primary_key=True)
    payment_id: Mapped[int] = mapped_column(ForeignKey("customer_payments.id", ondelete="CASCADE"), nullable=False, index=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("sales_invoices.id"), nullable=False, index=True)
    receivable_id: Mapped[int | None] = mapped_column(ForeignKey("customer_receivables.id"), index=True)
    allocated_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    allocation_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    allocated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    payment: Mapped[CustomerPayment] = relationship(back_populates="allocations")
    invoice: Mapped[SalesInvoice] = relationship()
    receivable: Mapped[CustomerReceivable | None] = relationship()
    user: Mapped[User | None] = relationship()


class CustomerLedgerEntry(Base):
    __tablename__ = "customer_ledger_entries"
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False, index=True)
    entry_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    entry_type: Mapped[str] = mapped_column(String(30), nullable=False)  # INVOICE, PAYMENT, CREDIT_NOTE, ADJUSTMENT
    reference_type: Mapped[str] = mapped_column(String(40), nullable=False)  # sales_invoice, customer_payment, credit_note
    reference_id: Mapped[str] = mapped_column(String(64), nullable=False)
    debit_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    credit_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    running_balance: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    customer: Mapped[Customer] = relationship()
    user: Mapped[User | None] = relationship()


class PaymentReminder(Base):
    __tablename__ = "payment_reminders"
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False, index=True)
    invoice_id: Mapped[int | None] = mapped_column(ForeignKey("sales_invoices.id"), index=True)
    reminder_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    reminder_channel: Mapped[str] = mapped_column(String(30), nullable=False)  # phone, email, whatsapp, in_person
    contact_person: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    contact_phone_or_email: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    response_status: Mapped[str] = mapped_column(String(40), default="follow_up_needed", nullable=False)  # promised_payment, follow_up_needed, disputed, no_response, resolved
    promised_payment_date: Mapped[datetime | None] = mapped_column(DateTime)
    recorded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    customer: Mapped[Customer] = relationship()
    invoice: Mapped[SalesInvoice | None] = relationship()
    recorder: Mapped[User | None] = relationship()


# ============================================================
# PHASE 7: Owner Intelligence, Thresholds & Smart Alert Engine
# ============================================================

class InventoryThreshold(Base):
    __tablename__ = "inventory_thresholds"
    id: Mapped[int] = mapped_column(primary_key=True)
    inventory_item_id: Mapped[int] = mapped_column(ForeignKey("inventory_items.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    minimum_stock: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=Decimal("0.000"), nullable=False)
    reorder_level: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=Decimal("0.000"), nullable=False)
    safety_stock: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=Decimal("0.000"), nullable=False)
    maximum_stock: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=Decimal("0.000"), nullable=False)
    preferred_supplier_id: Mapped[int | None] = mapped_column(ForeignKey("suppliers.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    inventory_item: Mapped[InventoryItem] = relationship()
    preferred_supplier: Mapped[Supplier | None] = relationship()


class BusinessAlert(Base):
    __tablename__ = "business_alerts"
    id: Mapped[int] = mapped_column(primary_key=True)
    alert_type: Mapped[str] = mapped_column(String(50), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(30), index=True, nullable=False)  # inventory, production, sales, finance
    priority: Mapped[str] = mapped_column(String(20), index=True, nullable=False)  # critical, high, medium, low
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    suggested_action: Mapped[str] = mapped_column(Text, default="", nullable=False)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)
    source_id: Mapped[str] = mapped_column(String(64), nullable=False)
    assigned_role: Mapped[str | None] = mapped_column(String(30), nullable=True)
    assigned_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(20), index=True, default="active", nullable=False)  # active, acknowledged, resolved
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    assigned_user: Mapped[User | None] = relationship()
    acknowledgements: Mapped[list["AlertAcknowledgement"]] = relationship(back_populates="alert", cascade="all, delete-orphan")


class AlertAcknowledgement(Base):
    __tablename__ = "alert_acknowledgements"
    id: Mapped[int] = mapped_column(primary_key=True)
    alert_id: Mapped[int] = mapped_column(ForeignKey("business_alerts.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    action: Mapped[str] = mapped_column(String(20), default="acknowledged", nullable=False)  # acknowledged, resolved
    acknowledged_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    resolution_note: Mapped[str] = mapped_column(Text, default="", nullable=False)

    alert: Mapped[BusinessAlert] = relationship(back_populates="acknowledgements")
    user: Mapped[User] = relationship()


# ============================================================
# PHASE 8: Advanced Manufacturing Operations & Automation
# ============================================================

class InventoryBatch(Base):
    __tablename__ = "inventory_batches"
    id: Mapped[int] = mapped_column(primary_key=True)
    batch_number: Mapped[str] = mapped_column(String(60), unique=True, index=True, nullable=False)
    inventory_item_id: Mapped[int] = mapped_column(ForeignKey("inventory_items.id"), nullable=False, index=True)
    supplier_id: Mapped[int | None] = mapped_column(ForeignKey("suppliers.id"), nullable=True)
    purchase_id: Mapped[int | None] = mapped_column(ForeignKey("purchases.id"), nullable=True)
    production_work_order_id: Mapped[int | None] = mapped_column(ForeignKey("production_work_orders.id"), nullable=True)
    goods_receipt_ref: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    manufacturing_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    expiry_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    initial_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    available_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    reserved_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=Decimal("0.000"), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), default=Decimal("0.0000"), nullable=False)
    batch_status: Mapped[str] = mapped_column(String(30), default="available", nullable=False, index=True)
    quality_status: Mapped[str] = mapped_column(String(30), default="approved", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    inventory_item: Mapped[InventoryItem] = relationship()
    supplier: Mapped[Supplier | None] = relationship()
    movements: Mapped[list["BatchMovement"]] = relationship(back_populates="batch", cascade="all, delete-orphan")


class BatchMovement(Base):
    __tablename__ = "batch_movements"
    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("inventory_batches.id", ondelete="CASCADE"), nullable=False, index=True)
    movement_type: Mapped[str] = mapped_column(String(30), nullable=False)
    quantity_delta: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)
    source_id: Mapped[str] = mapped_column(String(64), nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    batch: Mapped[InventoryBatch] = relationship(back_populates="movements")


class ProductionBatchConsumption(Base):
    __tablename__ = "production_batch_consumptions"
    id: Mapped[int] = mapped_column(primary_key=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("production_work_orders.id", ondelete="CASCADE"), nullable=False, index=True)
    raw_batch_id: Mapped[int] = mapped_column(ForeignKey("inventory_batches.id"), nullable=False, index=True)
    inventory_item_id: Mapped[int] = mapped_column(ForeignKey("inventory_items.id"), nullable=False)
    quantity_consumed: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), default=Decimal("0.0000"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    work_order: Mapped[ProductionWorkOrder] = relationship()
    raw_batch: Mapped[InventoryBatch] = relationship()
    inventory_item: Mapped[InventoryItem] = relationship()


class FinishedGoodsBatch(Base):
    __tablename__ = "finished_goods_batches"
    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("inventory_batches.id", ondelete="CASCADE"), unique=True, nullable=False)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("production_work_orders.id"), nullable=False, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    bom_id: Mapped[int] = mapped_column(ForeignKey("boms.id"), nullable=False)
    bom_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    good_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    rejected_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=Decimal("0.000"), nullable=False)
    production_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    expiry_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    batch: Mapped[InventoryBatch] = relationship()
    work_order: Mapped[ProductionWorkOrder] = relationship()
    product: Mapped[Product] = relationship()


class BatchAllocation(Base):
    __tablename__ = "batch_allocations"
    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("inventory_batches.id"), nullable=False, index=True)
    reference_type: Mapped[str] = mapped_column(String(40), nullable=False)
    reference_id: Mapped[str] = mapped_column(String(64), nullable=False)
    allocated_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    is_fefo_override: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    override_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    allocated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    batch: Mapped[InventoryBatch] = relationship()


class ExpiryAction(Base):
    __tablename__ = "expiry_actions"
    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("inventory_batches.id"), nullable=False, index=True)
    action_type: Mapped[str] = mapped_column(String(20), nullable=False)  # quarantine, write_off
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    approval_status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    stock_ledger_ref: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    requested_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    batch: Mapped[InventoryBatch] = relationship()


class ProductionPlan(Base):
    __tablename__ = "production_plans"
    id: Mapped[int] = mapped_column(primary_key=True)
    plan_number: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    bom_id: Mapped[int] = mapped_column(ForeignKey("boms.id"), nullable=False)
    target_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    target_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="draft", nullable=False, index=True)
    estimated_material_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    capacity_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    work_order_id: Mapped[int | None] = mapped_column(ForeignKey("production_work_orders.id"), nullable=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    product: Mapped[Product] = relationship()
    bom: Mapped[BOM] = relationship()
    materials: Mapped[list["ProductionPlanMaterial"]] = relationship(back_populates="plan", cascade="all, delete-orphan")


class ProductionPlanMaterial(Base):
    __tablename__ = "production_plan_materials"
    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("production_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    inventory_item_id: Mapped[int] = mapped_column(ForeignKey("inventory_items.id"), nullable=False)
    required_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    available_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    reserved_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=Decimal("0.000"), nullable=False)
    shortage_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=Decimal("0.000"), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    estimated_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)

    plan: Mapped[ProductionPlan] = relationship(back_populates="materials")
    inventory_item: Mapped[InventoryItem] = relationship()


class ProductionReservation(Base):
    __tablename__ = "production_reservations"
    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("production_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    inventory_item_id: Mapped[int] = mapped_column(ForeignKey("inventory_items.id"), nullable=False)
    batch_id: Mapped[int | None] = mapped_column(ForeignKey("inventory_batches.id"), nullable=True)
    reserved_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    reserved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class PurchaseSuggestion(Base):
    __tablename__ = "purchase_suggestions"
    id: Mapped[int] = mapped_column(primary_key=True)
    suggestion_number: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    inventory_item_id: Mapped[int] = mapped_column(ForeignKey("inventory_items.id"), nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)
    source_id: Mapped[str] = mapped_column(String(64), nullable=False)
    required_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    safety_stock: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=Decimal("0.000"), nullable=False)
    available_eligible_stock: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=Decimal("0.000"), nullable=False)
    incoming_po_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=Decimal("0.000"), nullable=False)
    recommended_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    preferred_supplier_id: Mapped[int | None] = mapped_column(ForeignKey("suppliers.id"), nullable=True)
    last_purchase_price: Mapped[Decimal] = mapped_column(Numeric(14, 4), default=Decimal("0.0000"), nullable=False)
    avg_purchase_price: Mapped[Decimal] = mapped_column(Numeric(14, 4), default=Decimal("0.0000"), nullable=False)
    lead_time_days: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    priority: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False, index=True)
    converted_po_id: Mapped[int | None] = mapped_column(ForeignKey("purchases.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    inventory_item: Mapped[InventoryItem] = relationship()
    preferred_supplier: Mapped[Supplier | None] = relationship()


class OperatingExpense(Base):
    __tablename__ = "operating_expenses"
    id: Mapped[int] = mapped_column(primary_key=True)
    expense_number: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    expense_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    payment_method: Mapped[str] = mapped_column(String(30), default="bank_transfer", nullable=False)
    supplier_id: Mapped[int | None] = mapped_column(ForeignKey("suppliers.id"), nullable=True)
    payee_name: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    reference_document: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    approval_status: Mapped[str] = mapped_column(String(20), default="draft", nullable=False, index=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    supplier: Mapped[Supplier | None] = relationship()


class SupplierInvoice(Base):
    __tablename__ = "supplier_invoices"
    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_number: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"), nullable=False, index=True)
    purchase_id: Mapped[int | None] = mapped_column(ForeignKey("purchases.id"), nullable=True)
    invoice_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    due_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    taxable_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    outstanding_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="unpaid", nullable=False, index=True)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    supplier: Mapped[Supplier] = relationship()


class SupplierPayment(Base):
    __tablename__ = "supplier_payments"
    id: Mapped[int] = mapped_column(primary_key=True)
    payment_number: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"), nullable=False, index=True)
    payment_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    amount_paid: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    allocated_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    unallocated_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    payment_method: Mapped[str] = mapped_column(String(30), default="bank_transfer", nullable=False)
    transaction_reference: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    recorded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    supplier: Mapped[Supplier] = relationship()
    allocations: Mapped[list["SupplierPaymentAllocation"]] = relationship(back_populates="payment", cascade="all, delete-orphan")


class SupplierPaymentAllocation(Base):
    __tablename__ = "supplier_payment_allocations"
    id: Mapped[int] = mapped_column(primary_key=True)
    payment_id: Mapped[int] = mapped_column(ForeignKey("supplier_payments.id", ondelete="CASCADE"), nullable=False, index=True)
    supplier_invoice_id: Mapped[int] = mapped_column(ForeignKey("supplier_invoices.id"), nullable=False, index=True)
    allocated_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    payment: Mapped[SupplierPayment] = relationship(back_populates="allocations")
    invoice: Mapped[SupplierInvoice] = relationship()


class WorkflowRule(Base):
    __tablename__ = "workflow_rules"
    id: Mapped[int] = mapped_column(primary_key=True)
    rule_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    trigger_condition: Mapped[str] = mapped_column(String(80), nullable=False)
    action_type: Mapped[str] = mapped_column(String(80), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    config_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    executions: Mapped[list["WorkflowExecution"]] = relationship(back_populates="rule", cascade="all, delete-orphan")


class WorkflowExecution(Base):
    __tablename__ = "workflow_executions"
    id: Mapped[int] = mapped_column(primary_key=True)
    rule_id: Mapped[int] = mapped_column(ForeignKey("workflow_rules.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)  # success, failed, skipped
    items_affected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    error_message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    executed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    executed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    rule: Mapped[WorkflowRule] = relationship(back_populates="executions")


