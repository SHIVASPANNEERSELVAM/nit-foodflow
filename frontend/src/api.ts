import axios from "axios";
import {
  UserProfile,
  ProductItem,
  CustomerItem,
  InventoryItemType,
  BOMItemType,
  StockLedgerEntry,
  StockBalanceEntry,
  AuditLogEntry,
  DashboardSummary,
  SupplierItem,
  PurchaseOrder,
  StockAdjustmentPayload,
  InventoryValuationSummaryType,
  LowStockItemType,
  SalesOrderType,
  SalesInvoiceType,
  DispatchType,
  CustomerReceivableType,
  SalesDashboardType,
  StockAvailabilityCheckType,
} from "./types";

const API_BASE = "http://127.0.0.1:8000";

const client = axios.create({
  baseURL: API_BASE,
  headers: {
    "Content-Type": "application/json",
  },
});

client.interceptors.request.use((config) => {
  const token = localStorage.getItem("foodflow_jwt");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

client.interceptors.response.use(
  (res) => res,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem("foodflow_jwt");
    }
    return Promise.reject(error);
  }
);

export const api = {
  // Health
  checkHealth: async () => {
    const res = await client.get("/api/health");
    return res.data;
  },

  // Auth
  login: async (email: string, password = "Foodflow@123") => {
    const res = await client.post<{ access_token: string }>("/api/auth/login", {
      email,
      password,
    });
    return res.data;
  },

  getProfile: async () => {
    const res = await client.get<UserProfile>("/api/auth/me");
    return res.data;
  },

  // Dashboard
  getDashboardSummary: async () => {
    const res = await client.get<DashboardSummary>("/api/dashboard/summary");
    return res.data;
  },

  getDashboardActivity: async (limit = 15) => {
    const res = await client.get<AuditLogEntry[]>(`/api/dashboard/activity?limit=${limit}`);
    return res.data;
  },

  // Products
  getProducts: async (search = "", category = "") => {
    let url = "/api/products?";
    if (search) url += `search=${encodeURIComponent(search)}&`;
    if (category) url += `category=${encodeURIComponent(category)}&`;
    const res = await client.get<ProductItem[]>(url);
    return res.data;
  },

  createProduct: async (payload: Partial<ProductItem>) => {
    const res = await client.post<ProductItem>("/api/products", payload);
    return res.data;
  },

  updateProduct: async (id: number, payload: Partial<ProductItem>) => {
    const res = await client.put<ProductItem>(`/api/products/${id}`, payload);
    return res.data;
  },

  toggleProductStatus: async (id: number, is_active: boolean) => {
    const res = await client.patch<ProductItem>(`/api/products/${id}/status?is_active=${is_active}`);
    return res.data;
  },

  // Customers
  getCustomers: async (search = "", customer_type = "") => {
    let url = "/api/customers?";
    if (search) url += `search=${encodeURIComponent(search)}&`;
    if (customer_type) url += `customer_type=${encodeURIComponent(customer_type)}&`;
    const res = await client.get<CustomerItem[]>(url);
    return res.data;
  },

  createCustomer: async (payload: Partial<CustomerItem>) => {
    const res = await client.post<CustomerItem>("/api/customers", payload);
    return res.data;
  },

  updateCustomer: async (id: number, payload: Partial<CustomerItem>) => {
    const res = await client.put<CustomerItem>(`/api/customers/${id}`, payload);
    return res.data;
  },

  toggleCustomerStatus: async (id: number, is_active: boolean) => {
    const res = await client.patch<CustomerItem>(`/api/customers/${id}/status?is_active=${is_active}`);
    return res.data;
  },

  // Suppliers (Phase 2)
  getSuppliers: async (search = "") => {
    let url = "/api/suppliers?";
    if (search) url += `search=${encodeURIComponent(search)}&`;
    const res = await client.get<SupplierItem[]>(url);
    return res.data;
  },

  getSupplier: async (id: number) => {
    const res = await client.get<SupplierItem>(`/api/suppliers/${id}`);
    return res.data;
  },

  createSupplier: async (payload: Partial<SupplierItem>) => {
    const res = await client.post<SupplierItem>("/api/suppliers", payload);
    return res.data;
  },

  updateSupplier: async (id: number, payload: Partial<SupplierItem>) => {
    const res = await client.put<SupplierItem>(`/api/suppliers/${id}`, payload);
    return res.data;
  },

  toggleSupplierStatus: async (id: number, is_active: boolean) => {
    const res = await client.patch<SupplierItem>(`/api/suppliers/${id}/status?is_active=${is_active}`);
    return res.data;
  },

  getSupplierHistory: async (id: number) => {
    const res = await client.get<PurchaseOrder[]>(`/api/suppliers/${id}/history`);
    return res.data;
  },

  // Purchases (Phase 2)
  getPurchases: async (supplier_id?: number, status?: string, search = "") => {
    let url = "/api/purchases?";
    if (supplier_id) url += `supplier_id=${supplier_id}&`;
    if (status) url += `status=${encodeURIComponent(status)}&`;
    if (search) url += `search=${encodeURIComponent(search)}&`;
    const res = await client.get<PurchaseOrder[]>(url);
    return res.data;
  },

  getPurchase: async (id: number) => {
    const res = await client.get<PurchaseOrder>(`/api/purchases/${id}`);
    return res.data;
  },

  createPurchase: async (payload: any) => {
    const res = await client.post<PurchaseOrder>("/api/purchases", payload);
    return res.data;
  },

  updatePurchase: async (id: number, payload: any) => {
    const res = await client.put<PurchaseOrder>(`/api/purchases/${id}`, payload);
    return res.data;
  },

  confirmPurchase: async (id: number) => {
    const res = await client.post<PurchaseOrder>(`/api/purchases/${id}/confirm`);
    return res.data;
  },

  // Inventory
  getInventoryItems: async (search = "", category = "") => {
    let url = "/api/inventory/items?";
    if (search) url += `search=${encodeURIComponent(search)}&`;
    if (category) url += `category=${encodeURIComponent(category)}&`;
    const res = await client.get<InventoryItemType[]>(url);
    return res.data;
  },

  createInventoryItem: async (payload: Partial<InventoryItemType>) => {
    const res = await client.post<InventoryItemType>("/api/inventory/items", payload);
    return res.data;
  },

  updateInventoryItem: async (id: number, payload: Partial<InventoryItemType>) => {
    const res = await client.put<InventoryItemType>(`/api/inventory/items/${id}`, payload);
    return res.data;
  },

  getStockBalances: async (category = "") => {
    let url = "/api/inventory/balances";
    if (category) url += `?category=${encodeURIComponent(category)}`;
    const res = await client.get<StockBalanceEntry[]>(url);
    return res.data;
  },

  getStockLedger: async (inventory_item_id?: number, movement_type?: string, limit = 100) => {
    let url = `/api/inventory/ledger?limit=${limit}&`;
    if (inventory_item_id) url += `inventory_item_id=${inventory_item_id}&`;
    if (movement_type) url += `movement_type=${movement_type}&`;
    const res = await client.get<StockLedgerEntry[]>(url);
    return res.data;
  },

  getInventoryValuation: async () => {
    const res = await client.get<InventoryValuationSummaryType>("/api/inventory/valuation");
    return res.data;
  },

  getLowStockItems: async () => {
    const res = await client.get<LowStockItemType[]>("/api/inventory/low-stock");
    return res.data;
  },

  createStockAdjustment: async (payload: StockAdjustmentPayload) => {
    const res = await client.post("/api/inventory/adjustments", payload);
    return res.data;
  },

  // BOM
  getBOMs: async () => {
    const res = await client.get<BOMItemType[]>("/api/bom");
    return res.data;
  },

  createBOM: async (payload: {
    product_id: number;
    version: number;
    batch_yield_packets: number;
    items: { inventory_item_id: number; quantity: number | string; unit: string }[];
  }) => {
    const res = await client.post<BOMItemType>("/api/bom", payload);
    return res.data;
  },

  // Audit
  getAuditLogs: async (entity_type = "", limit = 100) => {
    let url = `/api/audit-logs?limit=${limit}&`;
    if (entity_type) url += `entity_type=${encodeURIComponent(entity_type)}&`;
    const res = await client.get<AuditLogEntry[]>(url);
    return res.data;
  },

  // ============================================================
  // PHASE 3: Production & Manufacturing APIs
  // ============================================================

  getProductionDashboard: async () => {
    const res = await client.get("/api/production/dashboard");
    return res.data;
  },

  getWorkOrders: async (status = "", search = "") => {
    let url = "/api/production/work-orders?";
    if (status && status !== "all") url += `status=${encodeURIComponent(status)}&`;
    if (search) url += `search=${encodeURIComponent(search)}&`;
    const res = await client.get(url);
    return res.data;
  },

  getWorkOrder: async (id: number) => {
    const res = await client.get(`/api/production/work-orders/${id}`);
    return res.data;
  },

  createWorkOrder: async (payload: {
    product_id: number;
    bom_id?: number;
    planned_batch_quantity: string | number;
    planned_output_quantity: string | number;
    planned_production_date: string;
    supervisor_id?: number;
    notes?: string;
  }) => {
    const res = await client.post("/api/production/work-orders", payload);
    return res.data;
  },

  updateWorkOrder: async (id: number, payload: {
    planned_batch_quantity?: string | number;
    planned_output_quantity?: string | number;
    planned_production_date?: string;
    supervisor_id?: number;
    notes?: string;
  }) => {
    const res = await client.put(`/api/production/work-orders/${id}`, payload);
    return res.data;
  },

  approveWorkOrder: async (id: number) => {
    const res = await client.post(`/api/production/work-orders/${id}/approve`);
    return res.data;
  },

  cancelWorkOrder: async (id: number, reason = "") => {
    const res = await client.post(`/api/production/work-orders/${id}/cancel?reason=${encodeURIComponent(reason)}`);
    return res.data;
  },

  getWorkOrderAvailability: async (id: number) => {
    const res = await client.get(`/api/production/work-orders/${id}/availability`);
    return res.data;
  },

  issueProductionMaterials: async (id: number, payload: { items: { inventory_item_id: number; actual_issued_quantity: string | number; unit: string; notes?: string }[] }) => {
    const res = await client.post(`/api/production/work-orders/${id}/issue`, payload);
    return res.data;
  },

  startProduction: async (id: number, payload: { start_time?: string; supervisor_id?: number; notes?: string }) => {
    const res = await client.post(`/api/production/work-orders/${id}/start`, payload);
    return res.data;
  },

  completeProduction: async (id: number, payload: any) => {
    const res = await client.post(`/api/production/work-orders/${id}/complete`, payload);
    return res.data;
  },

  getProductionVariances: async (work_order_id?: number, variance_type?: string) => {
    let url = "/api/production/variance?";
    if (work_order_id) url += `work_order_id=${work_order_id}&`;
    if (variance_type) url += `variance_type=${encodeURIComponent(variance_type)}&`;
    const res = await client.get(url);
    return res.data;
  },

  getProductionCosts: async (work_order_id?: number) => {
    let url = "/api/production/costs";
    if (work_order_id) url += `?work_order_id=${work_order_id}`;
    const res = await client.get(url);
    return res.data;
  },

  getProductionReports: async () => {
    const res = await client.get("/api/production/reports");
    return res.data;
  },

  // --- Phase 4: Sales Orders, GST Invoicing, Dispatch & Receivables ---
  getSalesDashboard: async (): Promise<SalesDashboardType> => {
    const res = await client.get("/api/sales/dashboard");
    return res.data;
  },

  getSalesOrders: async (status?: string, customerId?: number): Promise<SalesOrderType[]> => {
    let url = "/api/sales/orders?";
    if (status) url += `status=${encodeURIComponent(status)}&`;
    if (customerId) url += `customer_id=${customerId}&`;
    const res = await client.get(url);
    return res.data;
  },

  createSalesOrder: async (payload: any): Promise<SalesOrderType> => {
    const res = await client.post("/api/sales/orders", payload);
    return res.data;
  },

  getSalesOrder: async (orderId: number): Promise<SalesOrderType> => {
    const res = await client.get(`/api/sales/orders/${orderId}`);
    return res.data;
  },

  submitSalesOrder: async (orderId: number): Promise<SalesOrderType> => {
    const res = await client.post(`/api/sales/orders/${orderId}/submit`);
    return res.data;
  },

  approveSalesOrder: async (orderId: number, notes?: string): Promise<SalesOrderType> => {
    const res = await client.post(`/api/sales/orders/${orderId}/approve`, { notes: notes || "Approved" });
    return res.data;
  },

  rejectSalesOrder: async (orderId: number, reason: string): Promise<SalesOrderType> => {
    const res = await client.post(`/api/sales/orders/${orderId}/reject`, { reason });
    return res.data;
  },

  checkSalesOrderStock: async (orderId: number): Promise<StockAvailabilityCheckType> => {
    const res = await client.get(`/api/sales/orders/${orderId}/stock-check`);
    return res.data;
  },

  getSalesInvoices: async (customerId?: number): Promise<SalesInvoiceType[]> => {
    let url = "/api/sales/invoices";
    if (customerId) url += `?customer_id=${customerId}`;
    const res = await client.get(url);
    return res.data;
  },

  createSalesInvoice: async (orderId: number): Promise<SalesInvoiceType> => {
    const res = await client.post(`/api/sales/orders/${orderId}/invoice`);
    return res.data;
  },

  getSalesInvoice: async (invoiceId: number): Promise<SalesInvoiceType> => {
    const res = await client.get(`/api/sales/invoices/${invoiceId}`);
    return res.data;
  },

  getInvoicePdfUrl: (invoiceId: number): string => {
    return `${API_BASE}/api/sales/invoices/${invoiceId}/pdf`;
  },

  getDispatches: async (orderId?: number): Promise<DispatchType[]> => {
    let url = "/api/sales/dispatches";
    if (orderId) url += `?order_id=${orderId}`;
    const res = await client.get(url);
    return res.data;
  },

  executeDispatch: async (orderId: number, payload: any): Promise<DispatchType> => {
    const res = await client.post(`/api/sales/orders/${orderId}/dispatch`, payload);
    return res.data;
  },

  getCustomerReceivables: async (customerId?: number, paymentStatus?: string): Promise<CustomerReceivableType[]> => {
    let url = "/api/sales/receivables?";
    if (customerId) url += `customer_id=${customerId}&`;
    if (paymentStatus) url += `payment_status=${encodeURIComponent(paymentStatus)}&`;
    const res = await client.get(url);
    return res.data;
  },

  recordCustomerPayment: async (
    receivableId: number,
    amount: string | number,
    paymentMode: string = "Bank Transfer",
    referenceNote?: string
  ): Promise<CustomerReceivableType> => {
    const res = await client.post(`/api/sales/receivables/${receivableId}/pay`, {
      amount,
      payment_mode: paymentMode,
      reference_note: referenceNote
    });
    return res.data;
  },

  // ============================================================
  // PHASE 5: PAYMENTS, ALLOCATIONS & RECEIVABLES APIS
  // ============================================================

  getPayments: async (params?: { customer_id?: number; status_filter?: string; payment_method?: string; search?: string }): Promise<any[]> => {
    let url = "/api/payments?";
    if (params?.customer_id) url += `customer_id=${params.customer_id}&`;
    if (params?.status_filter && params.status_filter !== "all") url += `status_filter=${encodeURIComponent(params.status_filter)}&`;
    if (params?.payment_method && params.payment_method !== "all") url += `payment_method=${encodeURIComponent(params.payment_method)}&`;
    if (params?.search) url += `search=${encodeURIComponent(params.search)}&`;
    const res = await client.get(url);
    return res.data;
  },

  recordPayment: async (payload: any): Promise<any> => {
    const res = await client.post("/api/payments", payload);
    return res.data;
  },

  getPaymentDetails: async (id: number): Promise<any> => {
    const res = await client.get(`/api/payments/${id}`);
    return res.data;
  },

  updatePayment: async (id: number, payload: any): Promise<any> => {
    const res = await client.put(`/api/payments/${id}`, payload);
    return res.data;
  },

  getPaymentReceiptPdfUrl: (paymentId: number): string => {
    return `/api/payments/${paymentId}/receipt`;
  },

  allocatePayment: async (paymentId: number, allocations: { invoice_id: number; allocated_amount: number; notes?: string }[]): Promise<any> => {
    const res = await client.post(`/api/payments/${paymentId}/allocations`, { allocations });
    return res.data;
  },

  reversePaymentAllocation: async (paymentId: number, allocationId: number): Promise<any> => {
    const res = await client.delete(`/api/payments/${paymentId}/allocations/${allocationId}`);
    return res.data;
  },

  getReceivablesList: async (params?: { status_filter?: string; customer_id?: number; overdue_only?: boolean }): Promise<any[]> => {
    let url = "/api/receivables?";
    if (params?.customer_id) url += `customer_id=${params.customer_id}&`;
    if (params?.status_filter && params.status_filter !== "all") url += `status_filter=${encodeURIComponent(params.status_filter)}&`;
    if (params?.overdue_only) url += `overdue_only=true&`;
    const res = await client.get(url);
    return res.data;
  },

  getReceivablesSummary: async (customerId?: number): Promise<any> => {
    let url = "/api/receivables/summary";
    if (customerId) url += `?customer_id=${customerId}`;
    const res = await client.get(url);
    return res.data;
  },

  getReceivablesAgeing: async (asOfDate?: string): Promise<any> => {
    let url = "/api/receivables/ageing";
    if (asOfDate) url += `?as_of_date=${encodeURIComponent(asOfDate)}`;
    const res = await client.get(url);
    return res.data;
  },

  getCustomerReceivablesDetails: async (customerId: number): Promise<any> => {
    const res = await client.get(`/api/receivables/customers/${customerId}`);
    return res.data;
  },

  getCustomerLedger: async (customerId: number): Promise<any> => {
    const res = await client.get(`/api/receivables/customers/${customerId}/ledger`);
    return res.data;
  },

  getPaymentReminders: async (params?: { customer_id?: number; invoice_id?: number; status_filter?: string }): Promise<any[]> => {
    let url = "/api/payment-reminders?";
    if (params?.customer_id) url += `customer_id=${params.customer_id}&`;
    if (params?.invoice_id) url += `invoice_id=${params.invoice_id}&`;
    if (params?.status_filter && params.status_filter !== "all") url += `status_filter=${encodeURIComponent(params.status_filter)}&`;
    const res = await client.get(url);
    return res.data;
  },

  recordPaymentReminder: async (payload: any): Promise<any> => {
    const res = await client.post("/api/payment-reminders", payload);
    return res.data;
  },

  // ============================================================
  // PHASE 6: GST, Financial & Business Reporting APIs
  // ============================================================

  getReportsDashboard: async (params?: { date_preset?: string; start_date?: string; end_date?: string }): Promise<any> => {
    const res = await client.get("/api/reports/dashboard", { params });
    return res.data;
  },

  getGstOutwardReport: async (params?: Record<string, any>): Promise<any> => {
    const res = await client.get("/api/reports/gst/outward", { params });
    return res.data;
  },

  getGstInwardReport: async (params?: Record<string, any>): Promise<any> => {
    const res = await client.get("/api/reports/gst/inward", { params });
    return res.data;
  },

  getGstLiabilityReport: async (params?: Record<string, any>): Promise<any> => {
    const res = await client.get("/api/reports/gst/liability", { params });
    return res.data;
  },

  getGstHsnSummary: async (params?: Record<string, any>): Promise<any> => {
    const res = await client.get("/api/reports/gst/hsn-summary", { params });
    return res.data;
  },

  getGstReconciliation: async (params?: Record<string, any>): Promise<any> => {
    const res = await client.get("/api/reports/gst/reconciliation", { params });
    return res.data;
  },

  getSalesRegisterReport: async (params?: Record<string, any>): Promise<any> => {
    const res = await client.get("/api/reports/sales/register", { params });
    return res.data;
  },

  getSalesSummaryReport: async (params?: Record<string, any>): Promise<any> => {
    const res = await client.get("/api/reports/sales/summary", { params });
    return res.data;
  },

  getPurchaseRegisterReport: async (params?: Record<string, any>): Promise<any> => {
    const res = await client.get("/api/reports/purchases/register", { params });
    return res.data;
  },

  getPurchaseSummaryReport: async (params?: Record<string, any>): Promise<any> => {
    const res = await client.get("/api/reports/purchases/summary", { params });
    return res.data;
  },

  getInventorySummaryReport: async (params?: Record<string, any>): Promise<any> => {
    const res = await client.get("/api/reports/inventory/summary", { params });
    return res.data;
  },

  getInventoryLedgerReport: async (params?: Record<string, any>): Promise<any> => {
    const res = await client.get("/api/reports/inventory/ledger", { params });
    return res.data;
  },

  getInventoryValuationReport: async (): Promise<any> => {
    const res = await client.get("/api/reports/inventory/valuation");
    return res.data;
  },

  getInventoryReconciliationReport: async (): Promise<any> => {
    const res = await client.get("/api/reports/inventory/reconciliation");
    return res.data;
  },

  getInventoryMovementReport: async (params?: Record<string, any>): Promise<any> => {
    const res = await client.get("/api/reports/inventory/movement", { params });
    return res.data;
  },

  getProductionSummaryReport: async (params?: Record<string, any>): Promise<any> => {
    const res = await client.get("/api/reports/production/summary", { params });
    return res.data;
  },

  getReceivablesCollectionsReport: async (params?: Record<string, any>): Promise<any> => {
    const res = await client.get("/api/reports/receivables/collections", { params });
    return res.data;
  },

  getFinancialSummaryReport: async (params?: Record<string, any>): Promise<any> => {
    const res = await client.get("/api/reports/financial/summary", { params });
    return res.data;
  },

  getAuditReport: async (params?: Record<string, any>): Promise<any> => {
    const res = await client.get("/api/reports/audit", { params });
    return res.data;
  },

  downloadReportExport: async (
    reportName: string,
    format: "csv" | "xlsx" | "pdf",
    params?: Record<string, any>
  ): Promise<void> => {
    const res = await client.get(`/api/reports/export/${reportName}`, {
      params: { ...params, format },
      responseType: "blob",
    });
    const url = window.URL.createObjectURL(new Blob([res.data]));
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", `foodflow_${reportName}.${format}`);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },

  // ============================================================
  // PHASE 7: Owner Intelligence, Business Insights & Smart Alerts
  // ============================================================

  getIntelligenceDashboard: async (params?: { date_preset?: string; start_date?: string; end_date?: string }): Promise<any> => {
    const res = await client.get("/api/intelligence/dashboard", { params });
    return res.data;
  },

  getSalesIntelligence: async (params?: Record<string, any>): Promise<any> => {
    const res = await client.get("/api/intelligence/sales/overview", { params });
    return res.data;
  },

  getInventoryIntelligence: async (lookback_days = 30): Promise<any> => {
    const res = await client.get("/api/intelligence/inventory/overview", { params: { lookback_days } });
    return res.data;
  },

  getInventoryThresholds: async (): Promise<any[]> => {
    const res = await client.get("/api/intelligence/inventory/thresholds");
    return res.data;
  },

  upsertInventoryThreshold: async (payload: {
    inventory_item_id: number;
    minimum_stock: number;
    reorder_level: number;
    safety_stock: number;
    maximum_stock: number;
    preferred_supplier_id?: number | null;
  }): Promise<any> => {
    const res = await client.post("/api/intelligence/inventory/thresholds", payload);
    return res.data;
  },

  getProductionIntelligence: async (params?: Record<string, any>): Promise<any> => {
    const res = await client.get("/api/intelligence/production/overview", { params });
    return res.data;
  },

  getFinancialHealth: async (params?: Record<string, any>): Promise<any> => {
    const res = await client.get("/api/intelligence/finance/overview", { params });
    return res.data;
  },

  getIntelligenceAlerts: async (params?: Record<string, any>): Promise<any> => {
    const res = await client.get("/api/intelligence/alerts", { params });
    return res.data;
  },

  evaluateIntelligenceAlerts: async (): Promise<any> => {
    const res = await client.post("/api/intelligence/alerts/evaluate");
    return res.data;
  },

  acknowledgeIntelligenceAlert: async (alertId: number, note = ""): Promise<any> => {
    const res = await client.post(`/api/intelligence/alerts/${alertId}/acknowledge`, { note });
    return res.data;
  },

  resolveIntelligenceAlert: async (alertId: number, resolution_note: string): Promise<any> => {
    const res = await client.post(`/api/intelligence/alerts/${alertId}/resolve`, { resolution_note });
    return res.data;
  },

  getIntelligenceRecommendations: async (): Promise<any> => {
    const res = await client.get("/api/intelligence/recommendations");
    return res.data;
  },

  // ============================================================
  // PHASE 8: Advanced Manufacturing Operations & Automation
  // ============================================================

  getBatches: async (params?: Record<string, any>): Promise<any> => {
    const res = await client.get("/api/ops/batches", { params });
    return res.data;
  },
  createBatch: async (payload: any): Promise<any> => {
    const res = await client.post("/api/ops/batches", payload);
    return res.data;
  },
  getBatchGenealogy: async (batchId: number): Promise<any> => {
    const res = await client.get(`/api/ops/batches/${batchId}/genealogy`);
    return res.data;
  },
  allocateFefo: async (payload: any): Promise<any> => {
    const res = await client.post("/api/ops/batches/allocate-fefo", payload);
    return res.data;
  },
  getExpiryActions: async (): Promise<any[]> => {
    const res = await client.get("/api/ops/expiry/actions");
    return res.data;
  },
  requestExpiryAction: async (payload: any): Promise<any> => {
    const res = await client.post("/api/ops/expiry/actions", payload);
    return res.data;
  },
  approveExpiryAction: async (actionId: number, approve = true): Promise<any> => {
    const res = await client.post(`/api/ops/expiry/actions/${actionId}/approve?approve=${approve}`);
    return res.data;
  },

  getProductionPlans: async (): Promise<any[]> => {
    const res = await client.get("/api/ops/production-plans");
    return res.data;
  },
  createProductionPlan: async (payload: any): Promise<any> => {
    const res = await client.post("/api/ops/production-plans", payload);
    return res.data;
  },
  approveProductionPlan: async (planId: number): Promise<any> => {
    const res = await client.post(`/api/ops/production-plans/${planId}/approve`);
    return res.data;
  },
  reservePlanMaterials: async (planId: number): Promise<any> => {
    const res = await client.post(`/api/ops/production-plans/${planId}/reserve`);
    return res.data;
  },
  convertPlanToWorkOrder: async (planId: number): Promise<any> => {
    const res = await client.post(`/api/ops/production-plans/${planId}/convert-to-work-order`);
    return res.data;
  },
  getProductionCalendar: async (): Promise<any> => {
    const res = await client.get("/api/ops/production-calendar");
    return res.data;
  },

  getPurchaseSuggestions: async (status = "all"): Promise<any[]> => {
    const res = await client.get("/api/ops/purchase-suggestions", { params: { status } });
    return res.data;
  },
  generatePurchaseSuggestions: async (): Promise<any> => {
    const res = await client.post("/api/ops/purchase-suggestions/generate");
    return res.data;
  },
  convertSuggestionsToPO: async (suggestion_ids: number[], supplier_id: number): Promise<any> => {
    const res = await client.post("/api/ops/purchase-suggestions/convert-to-po", { suggestion_ids, supplier_id });
    return res.data;
  },
  getSupplierPerformance: async (): Promise<any> => {
    const res = await client.get("/api/ops/suppliers/performance");
    return res.data;
  },

  getOperatingExpenses: async (): Promise<any[]> => {
    const res = await client.get("/api/ops/expenses");
    return res.data;
  },
  createOperatingExpense: async (payload: any): Promise<any> => {
    const res = await client.post("/api/ops/expenses", payload);
    return res.data;
  },
  approveOperatingExpense: async (expenseId: number, approve = true): Promise<any> => {
    const res = await client.post(`/api/ops/expenses/${expenseId}/approve?approve=${approve}`);
    return res.data;
  },
  markExpensePaid: async (expenseId: number): Promise<any> => {
    const res = await client.post(`/api/ops/expenses/${expenseId}/mark-paid`);
    return res.data;
  },

  getSupplierInvoices: async (): Promise<any[]> => {
    const res = await client.get("/api/ops/supplier-invoices");
    return res.data;
  },
  createSupplierInvoice: async (payload: any): Promise<any> => {
    const res = await client.post("/api/ops/supplier-invoices", payload);
    return res.data;
  },
  recordSupplierPayment: async (payload: any): Promise<any> => {
    const res = await client.post("/api/ops/supplier-payments", payload);
    return res.data;
  },
  getSupplierApAgeing: async (): Promise<any> => {
    const res = await client.get("/api/ops/supplier-payables/ageing");
    return res.data;
  },

  getWorkflowRules: async (): Promise<any[]> => {
    const res = await client.get("/api/ops/workflows/rules");
    return res.data;
  },
  evaluateWorkflows: async (): Promise<any> => {
    const res = await client.post("/api/ops/workflows/evaluate");
    return res.data;
  },
  toggleWorkflowRule: async (ruleId: number, isEnabled: boolean): Promise<any> => {
    const res = await client.post(`/api/ops/workflows/rules/${ruleId}/toggle?is_enabled=${isEnabled}`);
    return res.data;
  },
  getWorkflowExecutions: async (): Promise<any[]> => {
    const res = await client.get("/api/ops/workflows/executions");
    return res.data;
  },
  retryWorkflowExecution: async (execId: number): Promise<any> => {
    const res = await client.post(`/api/ops/workflows/executions/${execId}/retry`);
    return res.data;
  },
};
