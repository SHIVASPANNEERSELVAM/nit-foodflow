export type UserRole = "owner" | "admin" | "salesman" | "production" | "accountant";

export interface UserProfile {
  id: number;
  full_name: string;
  email: string;
  role: UserRole;
}

export interface ProductItem {
  id: number;
  sku: string;
  name: string;
  pack_size_g: number;
  selling_price: string | number;
  gst_rate: string | number;
  hsn_code: string;
  description: string;
  category: string;
  unit: string;
  is_active: boolean;
  created_at?: string;
}

export interface CustomerItem {
  id: number;
  code: string;
  name: string;
  customer_type: string;
  state: string;
  state_code: string;
  gstin: string | null;
  address: string;
  contact_person: string;
  phone: string;
  email: string;
  billing_address: string;
  shipping_address: string;
  city: string;
  is_active: boolean;
  created_at?: string;
}

export interface InventoryItemType {
  id: number;
  code: string;
  name: string;
  category: "raw_material" | "packaging" | "finished_goods" | string;
  base_unit: string;
  reorder_level: string | number;
  opening_quantity: string | number;
  opening_unit_cost: string | number;
  avg_cost?: string | number;
  is_active: boolean;
  quantity: string | number;
  created_at?: string;
}

export interface BOMComponent {
  id?: number;
  inventory_item_id: number;
  inventory_item_name?: string;
  inventory_item_code?: string;
  quantity: string | number;
  unit: string;
}

export interface BOMItemType {
  id: number;
  product_id: number;
  product_name: string;
  product_sku: string;
  version: number;
  batch_yield_packets: number;
  is_active: boolean;
  items: BOMComponent[];
}

export interface StockLedgerEntry {
  id: number;
  inventory_item_id: number;
  inventory_item_name: string;
  inventory_item_code: string;
  movement_type: "receipt" | "issue" | string;
  quantity_delta: string | number;
  unit_cost: string | number | null;
  source_type: string;
  source_id: string;
  notes: string;
  created_by: number | null;
  created_by_name: string;
  created_at: string;
}

export interface StockBalanceEntry {
  id: number;
  inventory_item_id: number;
  inventory_item_name: string;
  inventory_item_code: string;
  category: string;
  base_unit: string;
  quantity: string | number;
  reorder_level: string | number;
  avg_cost?: string | number;
  total_value?: string | number;
  updated_at: string;
}

export interface AuditLogEntry {
  id: number;
  user_id: number | null;
  user_name: string;
  action: string;
  entity_type: string;
  entity_id: string;
  details: string;
  created_at: string;
}

export interface DashboardSummary {
  total_products: number;
  total_customers: number;
  total_suppliers?: number;
  total_purchases?: number;
  total_inventory_items: number;
  total_boms: number;
  low_stock_items: number;
  total_stock_value: string | number;
  finished_goods_packets: string | number;
  raw_materials_count: number;
  packaging_count: number;
}

// ============================================================
// PHASE 2 INTERFACES
// ============================================================

export interface SupplierItem {
  id: number;
  code: string;
  name: string;
  contact_person: string;
  phone: string;
  email: string;
  address: string;
  city: string;
  state: string;
  gstin: string | null;
  payment_terms: string;
  is_active: boolean;
  created_at?: string;
}

export interface PurchaseLineItem {
  id?: number;
  inventory_item_id: number;
  inventory_item_name?: string;
  inventory_item_code?: string;
  quantity: string | number;
  unit: string;
  unit_rate: string | number;
  tax_pct: string | number;
  line_subtotal?: string | number;
  line_tax?: string | number;
  line_total?: string | number;
}

export interface PurchaseOrder {
  id: number;
  purchase_number: string;
  supplier_id: number;
  supplier_name: string;
  supplier_code: string;
  supplier_invoice_no: string;
  purchase_date: string;
  status: "draft" | "confirmed";
  subtotal: string | number;
  tax_amount: string | number;
  total_amount: string | number;
  notes: string;
  created_by: number | null;
  created_by_name: string;
  confirmed_by: number | null;
  confirmed_by_name: string;
  created_at: string;
  confirmed_at?: string | null;
  items: PurchaseLineItem[];
}

export interface StockAdjustmentPayload {
  inventory_item_id: number;
  adjustment_type: string;
  quantity: string | number;
  unit?: string;
  reason: string;
  notes?: string;
}

export interface InventoryValuationItemType {
  item_id: number;
  code: string;
  name: string;
  category: string;
  base_unit: string;
  quantity: string | number;
  avg_cost: string | number;
  total_value: string | number;
  reorder_level: string | number;
  stock_status: "in_stock" | "low_stock" | "out_of_stock";
}

export interface InventoryValuationSummaryType {
  total_valuation: string | number;
  raw_materials_valuation: string | number;
  packaging_valuation: string | number;
  finished_goods_valuation: string | number;
  total_items_count: number;
  items: InventoryValuationItemType[];
}

export interface LowStockItemType {
  item_id: number;
  code: string;
  name: string;
  category: string;
  base_unit: string;
  quantity: string | number;
  reorder_level: string | number;
  shortage: string | number;
  stock_status: string;
}

// ============================================================
// PHASE 3 INTERFACES: Production Management & Manufacturing
// ============================================================

export interface MaterialAvailabilityItemType {
  inventory_item_id: number;
  inventory_item_code: string;
  inventory_item_name: string;
  category: string;
  unit: string;
  required_quantity: string | number;
  available_quantity: string | number;
  shortage_quantity: string | number;
  is_sufficient: boolean;
  unit_cost: string | number;
  estimated_cost: string | number;
}

export interface WorkOrderAvailabilityType {
  work_order_id: number;
  work_order_number: string;
  product_id: number;
  product_name: string;
  planned_batches: string | number;
  planned_output: string | number;
  all_materials_available: boolean;
  total_estimated_material_cost: string | number;
  items: MaterialAvailabilityItemType[];
}

export interface MaterialIssueLineType {
  inventory_item_id: number;
  actual_issued_quantity: string | number;
  unit: string;
  notes?: string;
}

export interface MaterialIssueResponseType {
  id: number;
  work_order_id: number;
  inventory_item_id: number;
  inventory_item_code: string;
  inventory_item_name: string;
  planned_quantity: string | number;
  actual_issued_quantity: string | number;
  unit: string;
  issue_date: string;
  issued_by_name: string;
  notes: string;
}

export interface ProductionConsumptionLineType {
  inventory_item_id: number;
  actual_quantity_consumed: string | number;
  damaged_quantity?: string | number;
  unit?: string;
  notes?: string;
}

export interface ProductionExpenseLineType {
  expense_type: string;
  description: string;
  amount: string | number;
}

export interface ProductionCompletePayload {
  actual_quantity_produced: string | number;
  good_quantity: string | number;
  rejected_quantity?: string | number;
  damaged_packaging_quantity?: string | number;
  consumption_lines?: ProductionConsumptionLineType[];
  expenses?: ProductionExpenseLineType[];
  notes?: string;
}

export interface ProductionVarianceItemType {
  id: number;
  inventory_item_id: number | null;
  inventory_item_code: string | null;
  inventory_item_name: string | null;
  variance_type: "material_consumption" | "yield";
  planned_quantity: string | number;
  actual_quantity: string | number;
  quantity_variance: string | number;
  percentage_variance: string | number;
  status: "within_plan" | "overconsumption" | "underconsumption" | "not_applicable";
  notes: string;
}

export interface ProductionCostSummaryType {
  material_cost: string | number;
  labour_cost: string | number;
  utility_cost: string | number;
  total_production_cost: string | number;
  planned_output: string | number;
  good_output: string | number;
  cost_per_packet: string | number;
  yield_variance_pct: string | number;
  created_at: string;
}

export interface ProductionFinishedGoodsReceiptType {
  id: number;
  receipt_number: string;
  product_name: string;
  inventory_item_code: string;
  quantity: string | number;
  unit_cost: string | number;
  total_cost: string | number;
  received_date: string;
  received_by_name: string;
}

export interface ProductionWorkOrderType {
  id: number;
  work_order_number: string;
  product_id: number;
  product_name: string;
  product_sku: string;
  bom_id: number;
  bom_version: number;
  planned_batch_quantity: string | number;
  planned_output_quantity: string | number;
  planned_production_date: string;
  actual_production_date: string | null;
  supervisor_id: number | null;
  supervisor_name: string | null;
  status: "draft" | "planned" | "approved" | "in_progress" | "completed" | "cancelled";
  notes: string;
  created_by_name: string | null;
  approved_by_name: string | null;
  approved_at: string | null;
  created_at: string;
  updated_at: string;
  material_issues: MaterialIssueResponseType[];
  variances: ProductionVarianceItemType[];
  cost_summary: ProductionCostSummaryType | null;
  fg_receipts: ProductionFinishedGoodsReceiptType[];
}

export interface ProductionDashboardType {
  total_work_orders: number;
  planned_work_orders: number;
  approved_work_orders: number;
  in_progress_work_orders: number;
  completed_work_orders: number;
  cancelled_work_orders: number;
  total_planned_output: string | number;
  total_actual_output: string | number;
  average_yield_pct: string | number;
  material_shortages_count: number;
  recent_work_orders: ProductionWorkOrderType[];
  recent_receipts: ProductionFinishedGoodsReceiptType[];
  recent_variances: ProductionVarianceItemType[];
  cost_breakdown: { [key: string]: string | number };
}

export interface ProductionReportItemType {
  work_order_id: number;
  work_order_number: string;
  product_name: string;
  planned_output: number;
  actual_good_output: number;
  yield_variance_pct: number;
  material_cost: number;
  labour_cost: number;
  utility_cost: number;
  total_production_cost: number;
  cost_per_packet: number;
  completed_at: string;
}




// ============================================================
// PHASE 4: SALES, GST INVOICING, DISPATCH & RECEIVABLES TYPES
// ============================================================

export interface SalesOrderItemType {
  id: number;
  sales_order_id: number;
  product_id: number;
  product_sku: string;
  product_name: string;
  hsn_code: string;
  ordered_quantity: number | string;
  dispatched_quantity: number | string;
  unit_selling_price: number | string;
  discount_percent: number | string;
  discount_amount: number | string;
  taxable_amount: number | string;
  gst_rate: number | string;
  cgst_rate: number | string;
  cgst_amount: number | string;
  sgst_rate: number | string;
  sgst_amount: number | string;
  igst_rate: number | string;
  igst_amount: number | string;
  total_amount: number | string;
}

export interface SalesOrderApprovalType {
  id: number;
  action: string;
  performed_by_id: number;
  performed_at: string;
  notes?: string | null;
}

export interface SalesOrderType {
  id: number;
  order_number: string;
  customer_id: number;
  customer_name?: string | null;
  salesman_id: number;
  salesman_name?: string | null;
  status: "draft" | "submitted" | "under_review" | "approved" | "partially_dispatched" | "dispatched" | "rejected" | "cancelled";
  order_date: string;
  billing_address: string;
  shipping_address: string;
  place_of_supply: string;
  payment_terms: string;
  subtotal: number | string;
  discount_amount: number | string;
  taxable_amount: number | string;
  cgst_amount: number | string;
  sgst_amount: number | string;
  igst_amount: number | string;
  grand_total: number | string;
  notes?: string | null;
  items: SalesOrderItemType[];
  approvals: SalesOrderApprovalType[];
}

export interface SalesInvoiceItemType {
  id: number;
  invoice_id: number;
  product_id: number;
  product_sku: string;
  product_name: string;
  hsn_code: string;
  quantity: number | string;
  unit_price: number | string;
  taxable_amount: number | string;
  gst_rate: number | string;
  cgst_amount: number | string;
  sgst_amount: number | string;
  igst_amount: number | string;
  total_amount: number | string;
}

export interface SalesInvoiceType {
  id: number;
  invoice_number: string;
  sales_order_id: number;
  order_number?: string | null;
  customer_id: number;
  buyer_name: string;
  buyer_gstin?: string | null;
  buyer_billing_address: string;
  buyer_shipping_address: string;
  place_of_supply: string;
  invoice_date: string;
  status: string;
  seller_name: string;
  seller_gstin: string;
  seller_state: string;
  seller_state_code: string;
  taxable_amount: number | string;
  cgst_amount: number | string;
  sgst_amount: number | string;
  igst_amount: number | string;
  grand_total: number | string;
  amount_in_words: string;
  pdf_path?: string | null;
  items: SalesInvoiceItemType[];
}

export interface DispatchItemType {
  id: number;
  dispatch_id: number;
  product_id: number;
  product_sku?: string | null;
  product_name?: string | null;
  quantity: number | string;
  unit_cost: number | string;
  total_cost: number | string;
}

export interface DispatchType {
  id: number;
  dispatch_number: string;
  sales_order_id: number;
  order_number?: string | null;
  sales_invoice_id?: number | null;
  invoice_number?: string | null;
  customer_id: number;
  customer_name?: string | null;
  dispatch_date: string;
  vehicle_number?: string | null;
  transporter_name?: string | null;
  delivery_reference?: string | null;
  status: string;
  notes?: string | null;
  items: DispatchItemType[];
}

export interface CustomerReceivableType {
  id: number;
  customer_id: number;
  customer_name?: string | null;
  invoice_id: number;
  sales_invoice_id?: number | null;
  invoice_number?: string | null;
  invoice_total: number | string;
  paid_amount: number | string;
  outstanding_amount: number | string;
  payment_status: "unpaid" | "partial" | "partially_paid" | "paid" | "overdue";
  due_date?: string | null;
  created_at: string;
}

export interface SalesDashboardType {
  total_sales_revenue: number;
  month_sales_revenue: number;
  total_receivables_outstanding: number;
  total_receivables_collected: number;
  order_counts: {
    total: number;
    draft: number;
    submitted: number;
    approved: number;
    partially_dispatched: number;
    dispatched: number;
    rejected: number;
  };
  tax_breakdown: {
    intra_state_gst: number;
    inter_state_igst: number;
  };
  top_selling_products: {
    name: string;
    quantity: number;
    revenue: number;
  }[];
}

export interface StockAvailabilityItemType {
  product_id: number;
  sku: string;
  product_name: string;
  ordered_quantity: number;
  dispatched_quantity: number;
  needed_quantity: number;
  available_quantity: number;
  shortage: number;
  status: "in_stock" | "shortage";
}

export interface StockAvailabilityCheckType {
  order_id: number;
  order_number: string;
  has_shortage: boolean;
  items: StockAvailabilityItemType[];
}


// ============================================================
// PHASE 5: PAYMENTS, ALLOCATIONS & RECEIVABLES TYPES
// ============================================================

export interface PaymentAllocationType {
  id: number;
  payment_id: number;
  invoice_id: number;
  invoice_number?: string | null;
  receivable_id?: number | null;
  allocated_amount: number | string;
  allocation_date: string;
  notes?: string;
}

export interface CustomerPaymentType {
  id: number;
  receipt_number: string;
  customer_id: number;
  customer_name?: string | null;
  customer_code?: string | null;
  payment_date: string;
  amount_received: number | string;
  allocated_amount: number | string;
  unallocated_amount: number | string;
  payment_method: "cash" | "upi" | "bank_transfer" | "cheque" | "other" | string;
  transaction_reference: string;
  bank_details: string;
  notes: string;
  status: "posted" | "draft" | "cancelled" | string;
  pdf_path?: string | null;
  created_at: string;
  allocations: PaymentAllocationType[];
}

export interface ReceivablesSummaryType {
  total_invoiced: number;
  total_received: number;
  total_outstanding: number;
  overdue_amount: number;
  unallocated_advances: number;
  partially_paid_invoices: number;
  unpaid_invoices: number;
  paid_invoices: number;
  overdue_invoices_count: number;
  total_receivables_records: number;
}

export interface CustomerAgeingItemType {
  customer_id: number;
  customer_name: string;
  customer_code: string;
  phone: string;
  city: string;
  state: string;
  current: number;
  "1_30_days": number;
  "31_60_days": number;
  "61_90_days": number;
  above_90_days: number;
  total_outstanding: number;
  is_overdue: boolean;
}

export interface InvoiceAgeingItemType {
  receivable_id: number;
  invoice_id: number;
  invoice_number: string;
  invoice_date: string;
  due_date: string;
  days_overdue: number;
  customer_id: number;
  customer_name: string;
  invoice_total: number;
  paid_amount: number;
  outstanding_amount: number;
  payment_status: string;
  bucket: string;
}

export interface ReceivablesAgeingType {
  as_of_date: string;
  overall_summary: {
    current: number;
    "1_30_days": number;
    "31_60_days": number;
    "61_90_days": number;
    above_90_days: number;
    total_outstanding: number;
  };
  customer_ageing: CustomerAgeingItemType[];
  overdue_customers: CustomerAgeingItemType[];
  invoice_ageing: InvoiceAgeingItemType[];
}

export interface CustomerLedgerEntryItemType {
  date: string;
  entry_type: "INVOICE" | "PAYMENT" | "CREDIT_NOTE" | "ADJUSTMENT" | string;
  reference: string;
  description: string;
  debit: number;
  credit: number;
  running_balance: number;
}

export interface CustomerLedgerType {
  customer: {
    id: number;
    name: string;
    code: string;
    gstin?: string | null;
    city?: string;
    state?: string;
    phone?: string;
  };
  summary: {
    total_debit: number;
    total_credit: number;
    closing_balance: number;
    outstanding_invoices_total: number;
    unallocated_advances: number;
    is_reconciled: boolean;
  };
  entries: CustomerLedgerEntryItemType[];
}

export interface PaymentReminderType {
  id: number;
  customer_id: number;
  customer_name?: string | null;
  invoice_id?: number | null;
  invoice_number?: string | null;
  reminder_date: string;
  reminder_channel: "phone" | "email" | "whatsapp" | "in_person" | string;
  contact_person: string;
  contact_phone_or_email: string;
  notes: string;
  response_status: "promised_payment" | "follow_up_needed" | "disputed" | "no_response" | "resolved" | string;
  promised_payment_date?: string | null;
  created_at: string;
}

