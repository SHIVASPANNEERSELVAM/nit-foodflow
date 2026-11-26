from datetime import datetime
from decimal import Decimal
from typing import Any
from pydantic import BaseModel, ConfigDict, Field

# --- Auth ---
class LoginRequest(BaseModel):
    email: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

class UserResponse(BaseModel):
    id: int
    full_name: str
    email: str
    role: str
    model_config = ConfigDict(from_attributes=True)

# --- Products ---
class ProductCreate(BaseModel):
    sku: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=160)
    pack_size_g: int = Field(..., gt=0)
    selling_price: Decimal = Field(..., ge=0)
    gst_rate: Decimal = Field(default=Decimal("5.00"), ge=0)
    hsn_code: str = Field(default="190590", max_length=20)
    description: str = Field(default="")
    category: str = Field(default="Traditional Snacks", max_length=60)
    unit: str = Field(default="Packet", max_length=20)
    is_active: bool = True

class ProductUpdate(BaseModel):
    name: str | None = None
    pack_size_g: int | None = None
    selling_price: Decimal | None = None
    gst_rate: Decimal | None = None
    hsn_code: str | None = None
    description: str | None = None
    category: str | None = None
    unit: str | None = None
    is_active: bool | None = None

class ProductResponse(BaseModel):
    id: int
    sku: str
    name: str
    pack_size_g: int
    selling_price: Decimal
    gst_rate: Decimal
    hsn_code: str
    description: str
    category: str
    unit: str
    is_active: bool
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

# --- Customers ---
class CustomerCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=30)
    name: str = Field(..., min_length=2, max_length=160)
    customer_type: str = Field(default="retailer") # retailer, distributor, wholesaler
    state: str = Field(..., min_length=2, max_length=80)
    state_code: str = Field(..., min_length=2, max_length=2)
    gstin: str | None = Field(default=None, max_length=15)
    address: str = Field(default="")
    contact_person: str = Field(default="", max_length=120)
    phone: str = Field(default="", max_length=30)
    email: str = Field(default="", max_length=120)
    billing_address: str = Field(default="")
    shipping_address: str = Field(default="")
    city: str = Field(default="", max_length=80)
    is_active: bool = True

class CustomerUpdate(BaseModel):
    name: str | None = None
    customer_type: str | None = None
    state: str | None = None
    state_code: str | None = None
    gstin: str | None = None
    address: str | None = None
    contact_person: str | None = None
    phone: str | None = None
    email: str | None = None
    billing_address: str | None = None
    shipping_address: str | None = None
    city: str | None = None
    is_active: bool | None = None

class CustomerResponse(BaseModel):
    id: int
    code: str
    name: str
    customer_type: str
    state: str
    state_code: str
    gstin: str | None
    address: str
    contact_person: str
    phone: str
    email: str
    billing_address: str
    shipping_address: str
    city: str
    is_active: bool
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

# --- Inventory Items ---
class InventoryItemCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=160)
    category: str = Field(..., max_length=30) # raw_material, packaging, finished_goods
    base_unit: str = Field(..., max_length=20) # kg, litre, piece, packet
    reorder_level: Decimal = Field(default=Decimal("0"), ge=0)
    opening_quantity: Decimal = Field(default=Decimal("0"), ge=0)
    opening_unit_cost: Decimal = Field(default=Decimal("0"), ge=0)
    is_active: bool = True

class InventoryItemUpdate(BaseModel):
    name: str | None = None
    category: str | None = None
    base_unit: str | None = None
    reorder_level: Decimal | None = None
    is_active: bool | None = None

class InventoryItemResponse(BaseModel):
    id: int
    code: str
    name: str
    category: str
    base_unit: str
    reorder_level: Decimal
    opening_quantity: Decimal
    opening_unit_cost: Decimal
    is_active: bool
    quantity: Decimal = Decimal("0")
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

# --- BOM & BOM Items ---
class BOMItemCreate(BaseModel):
    inventory_item_id: int
    quantity: Decimal = Field(..., gt=0)
    unit: str = Field(..., max_length=20)

class BOMItemResponse(BaseModel):
    id: int
    inventory_item_id: int
    inventory_item_name: str = ""
    inventory_item_code: str = ""
    quantity: Decimal
    unit: str
    model_config = ConfigDict(from_attributes=True)

class BOMCreate(BaseModel):
    product_id: int
    version: int = Field(default=1, ge=1)
    batch_yield_packets: int = Field(..., gt=0)
    is_active: bool = True
    items: list[BOMItemCreate]

class BOMUpdate(BaseModel):
    version: int | None = None
    batch_yield_packets: int | None = None
    is_active: bool | None = None
    items: list[BOMItemCreate] | None = None

class BOMResponse(BaseModel):
    id: int
    product_id: int
    product_name: str = ""
    product_sku: str = ""
    version: int
    batch_yield_packets: int
    is_active: bool
    items: list[BOMItemResponse] = []
    model_config = ConfigDict(from_attributes=True)

# --- Stock Ledger & Balances ---
class StockLedgerResponse(BaseModel):
    id: int
    inventory_item_id: int
    inventory_item_name: str = ""
    inventory_item_code: str = ""
    movement_type: str
    quantity_delta: Decimal
    unit_cost: Decimal | None
    source_type: str
    source_id: str
    notes: str
    created_by: int | None
    created_by_name: str = ""
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class StockBalanceResponse(BaseModel):
    id: int
    inventory_item_id: int
    inventory_item_name: str = ""
    inventory_item_code: str = ""
    category: str = ""
    base_unit: str = ""
    quantity: Decimal
    reorder_level: Decimal = Decimal("0")
    avg_cost: Decimal = Decimal("0")
    total_value: Decimal = Decimal("0")
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)

# --- Audit Logs ---
class AuditLogResponse(BaseModel):
    id: int
    user_id: int | None
    user_name: str = "System"
    action: str
    entity_type: str
    entity_id: str
    details: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

# --- Dashboard ---
class DashboardSummaryResponse(BaseModel):
    total_products: int
    total_customers: int
    total_suppliers: int = 0
    total_purchases: int = 0
    total_inventory_items: int
    total_boms: int
    low_stock_items: int
    total_stock_value: Decimal
    finished_goods_packets: Decimal
    raw_materials_count: int
    packaging_count: int

# ============================================================
# PHASE 2: SUPPLIERS, PURCHASES, ADJUSTMENTS, VALUATION
# ============================================================

# --- Suppliers ---
class SupplierCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=30)
    name: str = Field(..., min_length=2, max_length=160)
    contact_person: str = Field(default="", max_length=120)
    phone: str = Field(default="", max_length=30)
    email: str = Field(default="", max_length=120)
    address: str = Field(default="")
    city: str = Field(default="", max_length=80)
    state: str = Field(default="", max_length=80)
    gstin: str | None = Field(default=None, max_length=15)
    payment_terms: str = Field(default="Net 30", max_length=60)
    is_active: bool = True

class SupplierUpdate(BaseModel):
    name: str | None = None
    contact_person: str | None = None
    phone: str | None = None
    email: str | None = None
    address: str | None = None
    city: str | None = None
    state: str | None = None
    gstin: str | None = None
    payment_terms: str | None = None
    is_active: bool | None = None

class SupplierResponse(BaseModel):
    id: int
    code: str
    name: str
    contact_person: str
    phone: str
    email: str
    address: str
    city: str
    state: str
    gstin: str | None
    payment_terms: str
    is_active: bool
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

# --- Purchase Items ---
class PurchaseItemCreate(BaseModel):
    inventory_item_id: int
    quantity: Decimal = Field(..., gt=0)
    unit: str = Field(..., min_length=1, max_length=20)
    unit_rate: Decimal = Field(..., ge=0)
    tax_pct: Decimal = Field(default=Decimal("0"), ge=0)

class PurchaseItemResponse(BaseModel):
    id: int
    inventory_item_id: int
    inventory_item_name: str = ""
    inventory_item_code: str = ""
    quantity: Decimal
    unit: str
    unit_rate: Decimal
    tax_pct: Decimal
    line_subtotal: Decimal
    line_tax: Decimal
    line_total: Decimal
    model_config = ConfigDict(from_attributes=True)

# --- Purchases ---
class PurchaseCreate(BaseModel):
    purchase_number: str = Field(..., min_length=2, max_length=30)
    supplier_id: int
    supplier_invoice_no: str = Field(default="", max_length=60)
    purchase_date: datetime
    notes: str = Field(default="")
    items: list[PurchaseItemCreate] = Field(..., min_length=1)

class PurchaseUpdate(BaseModel):
    supplier_id: int | None = None
    supplier_invoice_no: str | None = None
    purchase_date: datetime | None = None
    notes: str | None = None
    items: list[PurchaseItemCreate] | None = None

class PurchaseResponse(BaseModel):
    id: int
    purchase_number: str
    supplier_id: int
    supplier_name: str = ""
    supplier_code: str = ""
    supplier_invoice_no: str
    purchase_date: datetime
    status: str
    subtotal: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    notes: str
    created_by: int | None
    created_by_name: str = ""
    confirmed_by: int | None
    confirmed_by_name: str = ""
    created_at: datetime
    confirmed_at: datetime | None
    items: list[PurchaseItemResponse] = []
    model_config = ConfigDict(from_attributes=True)

# --- Stock Adjustments ---
class StockAdjustmentCreate(BaseModel):
    inventory_item_id: int
    adjustment_type: str = Field(..., description="positive, negative, damage, wastage, opening_correction")
    quantity: Decimal = Field(..., gt=0)
    unit: str = Field(default="", max_length=20)
    reason: str = Field(..., min_length=3, max_length=120)
    notes: str = Field(default="")

class StockAdjustmentResponse(BaseModel):
    ledger_entry_id: int
    inventory_item_id: int
    inventory_item_name: str
    inventory_item_code: str
    adjustment_type: str
    quantity_delta: Decimal
    new_balance: Decimal
    reason: str
    created_by_name: str
    created_at: datetime

# --- Inventory Valuation ---
class InventoryValuationItem(BaseModel):
    item_id: int
    code: str
    name: str
    category: str
    base_unit: str
    quantity: Decimal
    avg_cost: Decimal
    total_value: Decimal
    reorder_level: Decimal
    stock_status: str  # in_stock, low_stock, out_of_stock

class InventoryValuationSummaryResponse(BaseModel):
    total_valuation: Decimal
    raw_materials_valuation: Decimal
    packaging_valuation: Decimal
    finished_goods_valuation: Decimal
    total_items_count: int
    items: list[InventoryValuationItem]

# --- Low Stock Alert ---
class LowStockAlertResponse(BaseModel):
    item_id: int
    code: str
    name: str
    category: str
    base_unit: str
    quantity: Decimal
    reorder_level: Decimal
    shortage: Decimal
    stock_status: str


# ============================================================
# PHASE 3: Production Schemas
# ============================================================

class WorkOrderCreate(BaseModel):
    product_id: int
    bom_id: int | None = None
    planned_batch_quantity: Decimal = Field(default=Decimal("1.00"), gt=0)
    planned_output_quantity: Decimal = Field(default=Decimal("200.00"), gt=0)
    planned_production_date: datetime
    supervisor_id: int | None = None
    notes: str = ""

class WorkOrderUpdate(BaseModel):
    planned_batch_quantity: Decimal | None = None
    planned_output_quantity: Decimal | None = None
    planned_production_date: datetime | None = None
    supervisor_id: int | None = None
    notes: str | None = None

class MaterialAvailabilityItem(BaseModel):
    inventory_item_id: int
    inventory_item_code: str
    inventory_item_name: str
    category: str
    unit: str
    required_quantity: Decimal
    available_quantity: Decimal
    shortage_quantity: Decimal
    is_sufficient: bool
    unit_cost: Decimal
    estimated_cost: Decimal

class WorkOrderAvailabilityResponse(BaseModel):
    work_order_id: int
    work_order_number: str
    product_id: int
    product_name: str
    planned_batches: Decimal
    planned_output: Decimal
    all_materials_available: bool
    total_estimated_material_cost: Decimal
    items: list[MaterialAvailabilityItem]

class MaterialIssueLine(BaseModel):
    inventory_item_id: int
    actual_issued_quantity: Decimal = Field(..., gt=0)
    unit: str = Field(..., max_length=20)
    notes: str = ""

class MaterialIssueRequest(BaseModel):
    items: list[MaterialIssueLine]

class MaterialIssueResponse(BaseModel):
    id: int
    work_order_id: int
    inventory_item_id: int
    inventory_item_code: str
    inventory_item_name: str
    planned_quantity: Decimal
    actual_issued_quantity: Decimal
    unit: str
    issue_date: datetime
    issued_by_name: str
    notes: str

class ProductionStartRequest(BaseModel):
    start_time: datetime | None = None
    supervisor_id: int | None = None
    notes: str = ""

class ProductionConsumptionLine(BaseModel):
    inventory_item_id: int
    actual_quantity_consumed: Decimal = Field(..., ge=0)
    damaged_quantity: Decimal = Field(default=Decimal("0"), ge=0)
    unit: str = Field(default="", max_length=20)
    notes: str = ""

class ProductionExpenseLine(BaseModel):
    expense_type: str = Field(..., max_length=40)
    description: str = Field(default="", max_length=160)
    amount: Decimal = Field(..., ge=0)

class ProductionCompleteRequest(BaseModel):
    actual_quantity_produced: Decimal = Field(..., ge=0)
    good_quantity: Decimal = Field(..., ge=0)
    rejected_quantity: Decimal = Field(default=Decimal("0"), ge=0)
    damaged_packaging_quantity: Decimal = Field(default=Decimal("0"), ge=0)
    consumption_lines: list[ProductionConsumptionLine] = []
    expenses: list[ProductionExpenseLine] = []
    notes: str = ""

class ProductionVarianceItemResponse(BaseModel):
    id: int
    inventory_item_id: int | None = None
    inventory_item_code: str | None = None
    inventory_item_name: str | None = None
    variance_type: str
    planned_quantity: Decimal
    actual_quantity: Decimal
    quantity_variance: Decimal
    percentage_variance: Decimal
    status: str
    notes: str

class ProductionCostSummaryResponse(BaseModel):
    material_cost: Decimal
    labour_cost: Decimal
    utility_cost: Decimal
    total_production_cost: Decimal
    planned_output: Decimal
    good_output: Decimal
    cost_per_packet: Decimal
    yield_variance_pct: Decimal
    created_at: datetime

class ProductionFinishedGoodsReceiptResponse(BaseModel):
    id: int
    receipt_number: str
    product_name: str
    inventory_item_code: str
    quantity: Decimal
    unit_cost: Decimal
    total_cost: Decimal
    received_date: datetime
    received_by_name: str

class WorkOrderResponse(BaseModel):
    id: int
    work_order_number: str
    product_id: int
    product_name: str
    product_sku: str
    bom_id: int
    bom_version: int
    planned_batch_quantity: Decimal
    planned_output_quantity: Decimal
    planned_production_date: datetime
    actual_production_date: datetime | None = None
    supervisor_id: int | None = None
    supervisor_name: str | None = None
    status: str
    notes: str
    created_by_name: str | None = None
    approved_by_name: str | None = None
    approved_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    material_issues: list[MaterialIssueResponse] = []
    variances: list[ProductionVarianceItemResponse] = []
    cost_summary: ProductionCostSummaryResponse | None = None
    fg_receipts: list[ProductionFinishedGoodsReceiptResponse] = []

class ProductionDashboardResponse(BaseModel):
    total_work_orders: int
    planned_work_orders: int
    approved_work_orders: int
    in_progress_work_orders: int
    completed_work_orders: int
    cancelled_work_orders: int
    total_planned_output: Decimal
    total_actual_output: Decimal
    average_yield_pct: Decimal
    material_shortages_count: int
    recent_work_orders: list[WorkOrderResponse] = []
    recent_receipts: list[ProductionFinishedGoodsReceiptResponse] = []
    recent_variances: list[ProductionVarianceItemResponse] = []
    cost_breakdown: dict[str, Decimal] = {}




# ============================================================
# PHASE 4: SALES, GST INVOICING, DISPATCH & RECEIVABLES SCHEMAS
# ============================================================

class SalesOrderItemCreate(BaseModel):
    product_id: int
    ordered_quantity: Decimal = Field(..., gt=0)
    unit_selling_price: Decimal | None = None
    discount_percent: Decimal = Field(default=Decimal("0.00"), ge=0, le=100)
    gst_rate: Decimal | None = None

class SalesOrderItemResponse(BaseModel):
    id: int
    sales_order_id: int
    product_id: int
    product_sku: str
    product_name: str
    hsn_code: str
    ordered_quantity: Decimal
    dispatched_quantity: Decimal
    unit_selling_price: Decimal
    discount_percent: Decimal
    discount_amount: Decimal
    taxable_amount: Decimal
    gst_rate: Decimal
    cgst_rate: Decimal
    cgst_amount: Decimal
    sgst_rate: Decimal
    sgst_amount: Decimal
    igst_rate: Decimal
    igst_amount: Decimal
    total_amount: Decimal
    model_config = ConfigDict(from_attributes=True)

class SalesOrderApprovalResponse(BaseModel):
    id: int
    action: str
    performed_by_id: int
    performed_at: datetime
    notes: str | None = None
    model_config = ConfigDict(from_attributes=True)

class SalesOrderCreate(BaseModel):
    customer_id: int
    billing_address: str | None = None
    shipping_address: str | None = None
    place_of_supply: str | None = None
    payment_terms: str = "Net 30"
    notes: str | None = None
    items: list[SalesOrderItemCreate]

class SalesOrderUpdate(BaseModel):
    billing_address: str | None = None
    shipping_address: str | None = None
    place_of_supply: str | None = None
    payment_terms: str | None = None
    notes: str | None = None

class SalesOrderApprovalRequest(BaseModel):
    notes: str | None = "Approved by management"

class SalesOrderRejectRequest(BaseModel):
    reason: str = Field(..., min_length=2)

class SalesOrderResponse(BaseModel):
    id: int
    order_number: str
    customer_id: int
    customer_name: str | None = None
    salesman_id: int
    salesman_name: str | None = None
    status: str
    order_date: datetime
    billing_address: str
    shipping_address: str
    place_of_supply: str
    payment_terms: str
    subtotal: Decimal
    discount_amount: Decimal
    taxable_amount: Decimal
    cgst_amount: Decimal
    sgst_amount: Decimal
    igst_amount: Decimal
    grand_total: Decimal
    notes: str | None = None
    items: list[SalesOrderItemResponse] = []
    approvals: list[SalesOrderApprovalResponse] = []
    model_config = ConfigDict(from_attributes=True)

class SalesInvoiceItemResponse(BaseModel):
    id: int
    invoice_id: int
    product_id: int
    product_sku: str
    product_name: str
    hsn_code: str
    quantity: Decimal
    unit_price: Decimal
    taxable_amount: Decimal
    gst_rate: Decimal
    cgst_amount: Decimal
    sgst_amount: Decimal
    igst_amount: Decimal
    total_amount: Decimal
    model_config = ConfigDict(from_attributes=True)

class SalesInvoiceResponse(BaseModel):
    id: int
    invoice_number: str
    sales_order_id: int
    order_number: str | None = None
    customer_id: int
    buyer_name: str
    buyer_gstin: str | None = None
    buyer_billing_address: str
    buyer_shipping_address: str
    place_of_supply: str
    invoice_date: datetime
    status: str
    seller_name: str
    seller_gstin: str
    seller_state: str
    seller_state_code: str
    taxable_amount: Decimal
    cgst_amount: Decimal
    sgst_amount: Decimal
    igst_amount: Decimal
    grand_total: Decimal
    amount_in_words: str
    pdf_path: str | None = None
    items: list[SalesInvoiceItemResponse] = []
    model_config = ConfigDict(from_attributes=True)

class DispatchItemCreate(BaseModel):
    product_id: int
    quantity: Decimal = Field(..., gt=0)

class DispatchCreate(BaseModel):
    vehicle_number: str | None = None
    transporter_name: str | None = None
    delivery_reference: str | None = None
    notes: str | None = None
    items: list[DispatchItemCreate] = []

class DispatchItemResponse(BaseModel):
    id: int
    dispatch_id: int
    product_id: int
    product_sku: str | None = None
    product_name: str | None = None
    quantity: Decimal
    unit_cost: Decimal
    total_cost: Decimal
    model_config = ConfigDict(from_attributes=True)

class DispatchResponse(BaseModel):
    id: int
    dispatch_number: str
    sales_order_id: int
    order_number: str | None = None
    sales_invoice_id: int | None = None
    invoice_number: str | None = None
    customer_id: int
    customer_name: str | None = None
    dispatch_date: datetime
    vehicle_number: str | None = None
    transporter_name: str | None = None
    delivery_reference: str | None = None
    status: str
    notes: str | None = None
    items: list[DispatchItemResponse] = []
    model_config = ConfigDict(from_attributes=True)

class CustomerReceivableResponse(BaseModel):
    id: int
    customer_id: int
    customer_name: str | None = None
    invoice_id: int
    sales_invoice_id: int | None = None
    invoice_number: str | None = None
    invoice_total: Decimal
    paid_amount: Decimal
    outstanding_amount: Decimal
    payment_status: str
    due_date: datetime | None = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class PaymentRecordRequest(BaseModel):
    amount: Decimal = Field(..., gt=0)
    payment_mode: str = "Bank Transfer"
    reference_note: str | None = None

class SalesDashboardResponse(BaseModel):
    total_sales_revenue: float
    month_sales_revenue: float
    total_receivables_outstanding: float
    total_receivables_collected: float
    order_counts: dict[str, int]
    tax_breakdown: dict[str, float]
    top_selling_products: list[dict[str, Any]]


# ============================================================
# PHASE 5: Payments, Allocations & Receivables Schemas
# ============================================================

class PaymentAllocationItemCreate(BaseModel):
    invoice_id: int
    allocated_amount: Decimal = Field(..., gt=0)
    notes: str = ""

class PaymentCreate(BaseModel):
    customer_id: int
    amount_received: Decimal = Field(..., gt=0)
    payment_method: str = "bank_transfer"
    transaction_reference: str = ""
    bank_details: str = ""
    notes: str = ""
    payment_date: datetime | None = None
    allocations: list[PaymentAllocationItemCreate] = []

class PaymentUpdate(BaseModel):
    transaction_reference: str | None = None
    bank_details: str | None = None
    notes: str | None = None

class PaymentAllocationCreate(BaseModel):
    allocations: list[PaymentAllocationItemCreate]

class PaymentAllocationResponse(BaseModel):
    id: int
    payment_id: int
    invoice_id: int
    invoice_number: str | None = None
    receivable_id: int | None = None
    allocated_amount: Decimal
    allocation_date: datetime
    notes: str = ""
    model_config = ConfigDict(from_attributes=True)

class CustomerPaymentResponse(BaseModel):
    id: int
    receipt_number: str
    customer_id: int
    customer_name: str | None = None
    customer_code: str | None = None
    payment_date: datetime
    amount_received: Decimal
    allocated_amount: Decimal
    unallocated_amount: Decimal
    payment_method: str
    transaction_reference: str
    bank_details: str
    notes: str
    status: str
    pdf_path: str | None = None
    created_at: datetime
    allocations: list[PaymentAllocationResponse] = []
    model_config = ConfigDict(from_attributes=True)

class PaymentReminderCreate(BaseModel):
    customer_id: int
    invoice_id: int | None = None
    reminder_channel: str = "phone"
    contact_person: str = ""
    contact_phone_or_email: str = ""
    notes: str = ""
    response_status: str = "follow_up_needed"
    promised_payment_date: datetime | None = None

class PaymentReminderResponse(BaseModel):
    id: int
    customer_id: int
    customer_name: str | None = None
    invoice_id: int | None = None
    invoice_number: str | None = None
    reminder_date: datetime
    reminder_channel: str
    contact_person: str
    contact_phone_or_email: str
    notes: str
    response_status: str
    promised_payment_date: datetime | None = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class ReceivablesSummaryResponse(BaseModel):
    total_invoiced: float
    total_received: float
    total_outstanding: float
    overdue_amount: float
    unallocated_advances: float
    partially_paid_invoices: int
    unpaid_invoices: int
    paid_invoices: int
    overdue_invoices_count: int
    total_receivables_records: int

class ReceivablesAgeingResponse(BaseModel):
    as_of_date: str
    overall_summary: dict[str, float]
    customer_ageing: list[dict[str, Any]]
    overdue_customers: list[dict[str, Any]]
    invoice_ageing: list[dict[str, Any]]

class CustomerLedgerEntryItem(BaseModel):
    date: str
    entry_type: str
    reference: str
    description: str
    debit: float
    credit: float
    running_balance: float

class CustomerLedgerResponse(BaseModel):
    customer: dict[str, Any]
    summary: dict[str, Any]
    entries: list[CustomerLedgerEntryItem]

