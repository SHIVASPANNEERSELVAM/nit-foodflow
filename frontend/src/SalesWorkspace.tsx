import React, { useState, useEffect, useCallback, useMemo } from "react";
import {
  ShoppingCart,
  Search,
  Plus,
  Truck,
  CheckCircle2,
  AlertTriangle,
  Eye,
  Check,
  X,
  RefreshCw,
  DollarSign,
  FileText,
  Clock,
  Download,
  CreditCard,
  Building2,
  MapPin,
  TrendingUp,
  PackageCheck,
  ArrowRight
} from "lucide-react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell
} from "recharts";
import { api } from "./api";
import {
  UserProfile,
  CustomerItem,
  ProductItem,
  SalesOrderType,
  SalesInvoiceType,
  DispatchType,
  CustomerReceivableType,
  SalesDashboardType,
  StockAvailabilityCheckType
} from "./types";

interface SalesWorkspaceProps {
  currentUser: UserProfile | null;
  customers: CustomerItem[];
  products: ProductItem[];
  showToast: (msg: string, type?: "success" | "error") => void;
  setConfirmDialog: (dialog: any) => void;
  onStockUpdated?: () => void;
}

export const SalesWorkspace: React.FC<SalesWorkspaceProps> = ({
  currentUser,
  customers,
  products,
  showToast,
  setConfirmDialog,
  onStockUpdated,
}) => {
  const [activeTab, setActiveTab] = useState<"overview" | "orders" | "invoices" | "dispatches" | "receivables">("overview");
  const [loading, setLoading] = useState<boolean>(false);

  // Data states
  const [dashboard, setDashboard] = useState<SalesDashboardType | null>(null);
  const [orders, setOrders] = useState<SalesOrderType[]>([]);
  const [invoices, setInvoices] = useState<SalesInvoiceType[]>([]);
  const [dispatches, setDispatches] = useState<DispatchType[]>([]);
  const [receivables, setReceivables] = useState<CustomerReceivableType[]>([]);

  // Filters & Search
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");

  // Modals & Drawers
  const [showNewOrderModal, setShowNewOrderModal] = useState(false);
  const [selectedOrder, setSelectedOrder] = useState<SalesOrderType | null>(null);
  const [stockCheckResult, setStockCheckResult] = useState<StockAvailabilityCheckType | null>(null);
  const [showStockCheckModal, setShowStockCheckModal] = useState(false);
  const [showDispatchModal, setShowDispatchModal] = useState(false);
  const [dispatchOrderTarget, setDispatchOrderTarget] = useState<SalesOrderType | null>(null);
  const [showPaymentModal, setShowPaymentModal] = useState(false);
  const [targetReceivable, setTargetReceivable] = useState<CustomerReceivableType | null>(null);

  // New Order Form state
  const [newOrderCustomerId, setNewOrderCustomerId] = useState<number | "">("");
  const [newOrderBillingAddr, setNewOrderBillingAddr] = useState("");
  const [newOrderShippingAddr, setNewOrderShippingAddr] = useState("");
  const [newOrderPlaceOfSupply, setNewOrderPlaceOfSupply] = useState("");
  const [newOrderPaymentTerms, setNewOrderPaymentTerms] = useState("Net 30");
  const [newOrderNotes, setNewOrderNotes] = useState("");
  const [newOrderLines, setNewOrderLines] = useState<
    { product_id: number; quantity: number; unit_price: string; discount_percent: string }[]
  >([]);

  // Dispatch Form state
  const [dispatchVehicle, setDispatchVehicle] = useState("");
  const [dispatchTransporter, setDispatchTransporter] = useState("");
  const [dispatchRef, setDispatchRef] = useState("");
  const [dispatchNotes, setDispatchNotes] = useState("");
  const [dispatchLineQtys, setDispatchLineQtys] = useState<{ [productId: number]: number }>({});

  // Payment Form state
  const [paymentAmount, setPaymentAmount] = useState("");
  const [paymentMode, setPaymentMode] = useState("Bank Transfer");
  const [paymentNote, setPaymentNote] = useState("");

  // Role permissions
  const role = currentUser?.role || "salesman";
  const canApprove = role === "owner" || role === "admin";
  const canInvoice = role === "owner" || role === "admin";
  const canDispatch = role === "owner" || role === "admin" || role === "production";
  const canRecordPayment = role === "owner" || role === "admin" || role === "accountant";

  // Load data
  const loadAllData = useCallback(async () => {
    setLoading(true);
    try {
      const [dashData, ordersData, invData, dspData, recData] = await Promise.all([
        api.getSalesDashboard().catch(() => null),
        api.getSalesOrders().catch(() => []),
        api.getSalesInvoices().catch(() => []),
        api.getDispatches().catch(() => []),
        api.getCustomerReceivables().catch(() => []),
      ]);

      if (dashData) setDashboard(dashData);
      setOrders(ordersData);
      setInvoices(invData);
      setDispatches(dspData);
      setReceivables(recData);
    } catch (err: any) {
      showToast(err.message || "Failed to load sales data", "error");
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    loadAllData();
  }, [loadAllData]);

  // Handle Customer Selection in New Order
  const handleCustomerChange = (custId: number) => {
    setNewOrderCustomerId(custId);
    const cust = customers.find((c) => c.id === custId);
    if (cust) {
      setNewOrderBillingAddr(cust.billing_address || cust.address || "");
      setNewOrderShippingAddr(cust.shipping_address || cust.address || "");
      setNewOrderPlaceOfSupply(`${cust.state} (${cust.state_code})`);
    }
  };

  // Add line to new order
  const addOrderLine = () => {
    const defaultProd = products[0];
    if (!defaultProd) return;
    setNewOrderLines((prev) => [
      ...prev,
      {
        product_id: defaultProd.id,
        quantity: 10,
        unit_price: String(defaultProd.selling_price || 50),
        discount_percent: "0",
      },
    ]);
  };

  const removeOrderLine = (index: number) => {
    setNewOrderLines((prev) => prev.filter((_, i) => i !== index));
  };

  const updateOrderLine = (index: number, field: string, value: any) => {
    setNewOrderLines((prev) => {
      const updated = [...prev];
      updated[index] = { ...updated[index], [field]: value };
      if (field === "product_id") {
        const prod = products.find((p) => p.id === Number(value));
        if (prod) {
          updated[index].unit_price = String(prod.selling_price || 50);
        }
      }
      return updated;
    });
  };

  // Real-time tax preview for New Order
  const orderPreviewCalculations = useMemo(() => {
    const cust = customers.find((c) => c.id === Number(newOrderCustomerId));
    const isInterstate = cust ? String(cust.state_code).trim() !== "33" : false;

    let subtotal = 0;
    let totalDiscount = 0;
    let taxable = 0;
    let cgst = 0;
    let sgst = 0;
    let igst = 0;

    newOrderLines.forEach((line) => {
      const qty = Number(line.quantity) || 0;
      const rate = Number(line.unit_price) || 0;
      const discPct = Number(line.discount_percent) || 0;
      const gross = qty * rate;
      const disc = (gross * discPct) / 100;
      const lineTaxable = gross - disc;

      subtotal += gross;
      totalDiscount += disc;
      taxable += lineTaxable;

      if (isInterstate) {
        igst += lineTaxable * 0.05;
      } else {
        cgst += lineTaxable * 0.025;
        sgst += lineTaxable * 0.025;
      }
    });

    const grandTotal = taxable + cgst + sgst + igst;
    return {
      subtotal,
      totalDiscount,
      taxable,
      isInterstate,
      cgst,
      sgst,
      igst,
      grandTotal,
    };
  }, [newOrderCustomerId, newOrderLines, customers]);

  // Submit New Order
  const handleCreateOrder = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newOrderCustomerId) {
      showToast("Please select a customer", "error");
      return;
    }
    if (newOrderLines.length === 0) {
      showToast("Please add at least one line item", "error");
      return;
    }

    try {
      setLoading(true);
      const payload = {
        customer_id: Number(newOrderCustomerId),
        billing_address: newOrderBillingAddr,
        shipping_address: newOrderShippingAddr,
        place_of_supply: newOrderPlaceOfSupply,
        payment_terms: newOrderPaymentTerms,
        notes: newOrderNotes,
        items: newOrderLines.map((l) => ({
          product_id: l.product_id,
          ordered_quantity: Number(l.quantity),
          unit_selling_price: l.unit_price,
          discount_percent: l.discount_percent,
        })),
      };

      const created = await api.createSalesOrder(payload);
      showToast(`Sales Order ${created.order_number} created in draft`, "success");
      setShowNewOrderModal(false);
      setNewOrderLines([]);
      setNewOrderNotes("");
      loadAllData();
    } catch (err: any) {
      showToast(err.response?.data?.detail || err.message || "Failed to create order", "error");
    } finally {
      setLoading(false);
    }
  };

  // Submit Order for Review
  const handleSubmitOrder = async (orderId: number) => {
    try {
      await api.submitSalesOrder(orderId);
      showToast("Order submitted for management review", "success");
      loadAllData();
      if (selectedOrder?.id === orderId) {
        const refreshed = await api.getSalesOrder(orderId);
        setSelectedOrder(refreshed);
      }
    } catch (err: any) {
      showToast(err.response?.data?.detail || err.message, "error");
    }
  };

  // Approve Order
  const handleApproveOrder = (order: SalesOrderType) => {
    setConfirmDialog({
      title: "Approve Sales Order",
      message: `Are you sure you want to approve Order ${order.order_number} for ₹${Number(order.grand_total).toLocaleString("en-IN")}? This will allow GST invoicing and warehouse dispatch.`,
      confirmLabel: "Approve Order",
      confirmVariant: "primary",
      onConfirm: async () => {
        try {
          await api.approveSalesOrder(order.id, "Approved by manager");
          showToast(`Order ${order.order_number} approved successfully`, "success");
          loadAllData();
          if (selectedOrder?.id === order.id) {
            const refreshed = await api.getSalesOrder(order.id);
            setSelectedOrder(refreshed);
          }
        } catch (err: any) {
          showToast(err.response?.data?.detail || err.message, "error");
        }
      },
    });
  };

  // Reject Order
  const handleRejectOrder = (order: SalesOrderType) => {
    const reason = prompt("Please enter the reason for rejecting this order:");
    if (!reason) return;

    setConfirmDialog({
      title: "Reject Sales Order",
      message: `Reject Order ${order.order_number}? Reason: "${reason}"`,
      confirmLabel: "Confirm Rejection",
      confirmVariant: "danger",
      onConfirm: async () => {
        try {
          await api.rejectSalesOrder(order.id, reason);
          showToast(`Order ${order.order_number} rejected`, "success");
          loadAllData();
          if (selectedOrder?.id === order.id) {
            const refreshed = await api.getSalesOrder(order.id);
            setSelectedOrder(refreshed);
          }
        } catch (err: any) {
          showToast(err.response?.data?.detail || err.message, "error");
        }
      },
    });
  };

  // Check Stock Availability
  const handleCheckStock = async (order: SalesOrderType) => {
    try {
      const res = await api.checkSalesOrderStock(order.id);
      setStockCheckResult(res);
      setShowStockCheckModal(true);
    } catch (err: any) {
      showToast(err.response?.data?.detail || err.message, "error");
    }
  };

  // Generate GST Invoice
  const handleGenerateInvoice = async (order: SalesOrderType) => {
    try {
      setLoading(true);
      const inv = await api.createSalesInvoice(order.id);
      showToast(`GST Tax Invoice ${inv.invoice_number} generated!`, "success");
      loadAllData();
      if (selectedOrder?.id === order.id) {
        const refreshed = await api.getSalesOrder(order.id);
        setSelectedOrder(refreshed);
      }
    } catch (err: any) {
      showToast(err.response?.data?.detail || err.message, "error");
    } finally {
      setLoading(false);
    }
  };

  // Open Dispatch Modal
  const openDispatchDialog = (order: SalesOrderType) => {
    setDispatchOrderTarget(order);
    setDispatchVehicle("");
    setDispatchTransporter("");
    setDispatchRef("");
    setDispatchNotes("");

    // Initialize line quantities to remaining un-dispatched amounts
    const initQtys: { [key: number]: number } = {};
    order.items.forEach((it) => {
      const remaining = Number(it.ordered_quantity) - Number(it.dispatched_quantity);
      if (remaining > 0) {
        initQtys[it.product_id] = remaining;
      }
    });
    setDispatchLineQtys(initQtys);
    setShowDispatchModal(true);
  };

  // Execute Dispatch
  const handleExecuteDispatch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!dispatchOrderTarget) return;

    try {
      setLoading(true);
      const payload = {
        vehicle_number: dispatchVehicle,
        transporter_name: dispatchTransporter,
        delivery_reference: dispatchRef,
        notes: dispatchNotes,
        items: Object.entries(dispatchLineQtys)
          .filter(([_, qty]) => Number(qty) > 0)
          .map(([prodId, qty]) => ({
            product_id: Number(prodId),
            quantity: Number(qty),
          })),
      };

      const dsp = await api.executeDispatch(dispatchOrderTarget.id, payload);
      showToast(`Dispatch ${dsp.dispatch_number} confirmed! Finished goods stock deducted.`, "success");
      setShowDispatchModal(false);
      loadAllData();
      if (onStockUpdated) onStockUpdated();
      if (selectedOrder?.id === dispatchOrderTarget.id) {
        const refreshed = await api.getSalesOrder(dispatchOrderTarget.id);
        setSelectedOrder(refreshed);
      }
    } catch (err: any) {
      showToast(err.response?.data?.detail || err.message || "Dispatch failed", "error");
    } finally {
      setLoading(false);
    }
  };

  // Open Payment Modal
  const openPaymentDialog = (rec: CustomerReceivableType) => {
    setTargetReceivable(rec);
    setPaymentAmount(String(rec.outstanding_amount));
    setPaymentMode("Bank Transfer");
    setPaymentNote("");
    setShowPaymentModal(true);
  };

  // Submit Payment
  const handleRecordPayment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!targetReceivable) return;

    try {
      setLoading(true);
      await api.recordCustomerPayment(
        targetReceivable.id,
        paymentAmount,
        paymentMode,
        paymentNote
      );
      showToast(`Payment of ₹${Number(paymentAmount).toLocaleString("en-IN")} recorded successfully!`, "success");
      setShowPaymentModal(false);
      loadAllData();
    } catch (err: any) {
      showToast(err.response?.data?.detail || err.message || "Payment collection failed", "error");
    } finally {
      setLoading(false);
    }
  };

  // Filtered orders list
  const filteredOrders = useMemo(() => {
    return orders.filter((o) => {
      const matchQuery =
        o.order_number.toLowerCase().includes(searchQuery.toLowerCase()) ||
        (o.customer_name || "").toLowerCase().includes(searchQuery.toLowerCase());
      const matchStatus = statusFilter === "all" || o.status === statusFilter;
      return matchQuery && matchStatus;
    });
  }, [orders, searchQuery, statusFilter]);

  // Color helper for badges
  const getStatusBadge = (status: string) => {
    const s = status.toLowerCase();
    if (s === "approved" || s === "dispatched" || s === "paid" || s === "confirmed") {
      return "bg-emerald-50 text-emerald-700 border-emerald-200";
    }
    if (s === "submitted" || s === "invoiced") {
      return "bg-blue-50 text-blue-700 border-blue-200";
    }
    if (s === "draft" || s === "partially_dispatched" || s === "partial" || s === "partially_paid") {
      return "bg-amber-50 text-amber-700 border-amber-200";
    }
    return "bg-rose-50 text-rose-700 border-rose-200";
  };

  return (
    <div className="space-y-6">
      {/* 1. Header Banner & Actions */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 bg-white p-6 rounded-2xl border border-slate-200/80 shadow-sm">
        <div>
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-emerald-50 text-emerald-700 rounded-xl">
              <ShoppingCart className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-slate-900 tracking-tight">Sales & Distribution Engine</h1>
              <p className="text-xs text-slate-500 font-medium mt-0.5">
                Phase 4 — Field Orders, GST Invoicing (Intra/Inter-State), Stock Shortage Protection & Receivables
              </p>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            onClick={loadAllData}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-semibold text-slate-700 bg-slate-50 hover:bg-slate-100 rounded-xl border border-slate-200 transition-all shadow-xs"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin text-emerald-600" : ""}`} />
            Refresh
          </button>

          <button
            onClick={() => {
              setNewOrderCustomerId("");
              setNewOrderLines([]);
              setShowNewOrderModal(true);
            }}
            className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-emerald-600 hover:bg-emerald-700 rounded-xl shadow-xs transition-all"
          >
            <Plus className="w-4 h-4" />
            New Sales Order
          </button>
        </div>
      </div>

      {/* 2. Workspace Tabs Navigation */}
      <div className="flex border-b border-slate-200 gap-1 bg-white px-4 rounded-xl shadow-xs">
        {[
          { key: "overview", label: "Overview & Analytics", count: null },
          { key: "orders", label: "Sales Orders", count: orders.length },
          { key: "invoices", label: "GST Tax Invoices", count: invoices.length },
          { key: "dispatches", label: "Dispatch Desk", count: dispatches.length },
          { key: "receivables", label: "Receivables & Ledger", count: receivables.length },
        ].map((tab) => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key as any)}
            className={`flex items-center gap-2 px-4 py-3 text-xs font-semibold border-b-2 transition-all ${
              activeTab === tab.key
                ? "border-emerald-600 text-emerald-700"
                : "border-transparent text-slate-500 hover:text-slate-800"
            }`}
          >
            <span>{tab.label}</span>
            {tab.count !== null && (
              <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                activeTab === tab.key ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-600"
              }`}>
                {tab.count}
              </span>
            )}
          </button>
        ))}
      </div>

      {/* ------------------------------------------------------------ */}
      {/* TAB 1: OVERVIEW & ANALYTICS */}
      {/* ------------------------------------------------------------ */}
      {activeTab === "overview" && dashboard && (
        <div className="space-y-6">
          {/* KPI Cards Row */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Total Sales (All Time)</span>
                <span className="p-2 bg-emerald-50 text-emerald-600 rounded-lg">
                  <DollarSign className="w-4 h-4" />
                </span>
              </div>
              <div className="mt-2 text-2xl font-bold text-slate-900">
                ₹{dashboard.total_sales_revenue.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                This Month: <span className="font-semibold text-emerald-700">₹{dashboard.month_sales_revenue.toLocaleString("en-IN")}</span>
              </div>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Outstanding Dues</span>
                <span className="p-2 bg-amber-50 text-amber-600 rounded-lg">
                  <Clock className="w-4 h-4" />
                </span>
              </div>
              <div className="mt-2 text-2xl font-bold text-amber-900">
                ₹{dashboard.total_receivables_outstanding.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                Collected: <span className="font-semibold text-emerald-700">₹{dashboard.total_receivables_collected.toLocaleString("en-IN")}</span>
              </div>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Active Orders</span>
                <span className="p-2 bg-blue-50 text-blue-600 rounded-lg">
                  <ShoppingCart className="w-4 h-4" />
                </span>
              </div>
              <div className="mt-2 text-2xl font-bold text-slate-900">
                {dashboard.order_counts.total}
              </div>
              <div className="mt-1 flex items-center gap-2 text-xs text-slate-500">
                <span className="text-amber-600 font-semibold">{dashboard.order_counts.draft} Draft</span>
                <span>•</span>
                <span className="text-blue-600 font-semibold">{dashboard.order_counts.submitted} Review</span>
                <span>•</span>
                <span className="text-emerald-600 font-semibold">{dashboard.order_counts.approved} Approved</span>
              </div>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Dispatches Completed</span>
                <span className="p-2 bg-teal-50 text-teal-600 rounded-lg">
                  <PackageCheck className="w-4 h-4" />
                </span>
              </div>
              <div className="mt-2 text-2xl font-bold text-slate-900">
                {dashboard.order_counts.dispatched + dashboard.order_counts.partially_dispatched}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                {dashboard.order_counts.partially_dispatched} partially dispatched
              </div>
            </div>
          </div>

          {/* Charts Row */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Top Products Bar Chart */}
            <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 className="text-sm font-bold text-slate-900">Top Selling Products by Revenue</h3>
                  <p className="text-xs text-slate-500">Real-time invoiced customer orders</p>
                </div>
                <TrendingUp className="w-4 h-4 text-emerald-600" />
              </div>

              {dashboard.top_selling_products.length > 0 ? (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={dashboard.top_selling_products}>
                      <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(val: any) => [`₹${Number(val).toLocaleString("en-IN")}`, "Revenue"]} />
                      <Bar dataKey="revenue" fill="#0f766e" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="h-64 flex items-center justify-center text-xs text-slate-400">
                  No sales order lines recorded yet
                </div>
              )}
            </div>

            {/* GST Tax Breakdown */}
            <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 className="text-sm font-bold text-slate-900">GST Supply Distribution (Tamil Nadu SEZ)</h3>
                  <p className="text-xs text-slate-500">Intra-State (CGST+SGST 5%) vs Inter-State (IGST 5%)</p>
                </div>
                <Building2 className="w-4 h-4 text-emerald-600" />
              </div>

              <div className="grid grid-cols-2 gap-4 mt-6">
                <div className="p-4 bg-emerald-50/50 rounded-xl border border-emerald-100">
                  <div className="text-xs font-semibold text-emerald-800 uppercase">Intra-State GST (TN - 33)</div>
                  <div className="text-lg font-bold text-emerald-950 mt-1">
                    ₹{dashboard.tax_breakdown.intra_state_gst.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                  </div>
                  <div className="text-[11px] text-emerald-700 mt-1">
                    Split equally as 2.5% CGST + 2.5% SGST
                  </div>
                </div>

                <div className="p-4 bg-blue-50/50 rounded-xl border border-blue-100">
                  <div className="text-xs font-semibold text-blue-800 uppercase">Inter-State IGST (Other States)</div>
                  <div className="text-lg font-bold text-blue-950 mt-1">
                    ₹{dashboard.tax_breakdown.inter_state_igst.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                  </div>
                  <div className="text-[11px] text-blue-700 mt-1">
                    Full 5.0% Integrated Goods & Service Tax
                  </div>
                </div>
              </div>

              <div className="mt-6 p-3 bg-slate-50 rounded-xl text-xs text-slate-600 flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                <span>
                  Automatic place-of-supply tax routing complies strictly with statutory GST regulations.
                </span>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------------ */}
      {/* TAB 2: SALES ORDERS MANAGEMENT */}
      {/* ------------------------------------------------------------ */}
      {activeTab === "orders" && (
        <div className="space-y-4">
          {/* Search & Filter Toolbar */}
          <div className="flex flex-col sm:flex-row items-center justify-between gap-3 bg-white p-4 rounded-xl border border-slate-200/80 shadow-xs">
            <div className="relative w-full sm:w-80">
              <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
              <input
                type="text"
                placeholder="Search Order # or Customer..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-9 pr-3 py-1.5 text-xs bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-1 focus:ring-emerald-500"
              />
            </div>

            <div className="flex items-center gap-2 w-full sm:w-auto">
              <span className="text-xs text-slate-500 font-medium">Status:</span>
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="text-xs bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 focus:outline-none focus:ring-1 focus:ring-emerald-500"
              >
                <option value="all">All Statuses</option>
                <option value="draft">Draft</option>
                <option value="submitted">Submitted</option>
                <option value="approved">Approved</option>
                <option value="partially_dispatched">Partially Dispatched</option>
                <option value="dispatched">Dispatched</option>
                <option value="rejected">Rejected</option>
              </select>
            </div>
          </div>

          {/* Orders Table */}
          <div className="bg-white rounded-xl border border-slate-200/80 shadow-xs overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="bg-slate-50/80 border-b border-slate-200 text-slate-600 font-semibold">
                    <th className="py-3 px-4">Order #</th>
                    <th className="py-3 px-4">Date</th>
                    <th className="py-3 px-4">Customer</th>
                    <th className="py-3 px-4">Place of Supply</th>
                    <th className="py-3 px-4 text-right">Taxable (₹)</th>
                    <th className="py-3 px-4 text-right">GST (₹)</th>
                    <th className="py-3 px-4 text-right">Grand Total (₹)</th>
                    <th className="py-3 px-4 text-center">Status</th>
                    <th className="py-3 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filteredOrders.length === 0 ? (
                    <tr>
                      <td colSpan={9} className="py-8 text-center text-slate-400">
                        No sales orders found matching your criteria.
                      </td>
                    </tr>
                  ) : (
                    filteredOrders.map((ord) => (
                      <tr key={ord.id} className="hover:bg-slate-50/50 transition-colors">
                        <td className="py-3 px-4 font-mono font-bold text-slate-900">
                          {ord.order_number}
                        </td>
                        <td className="py-3 px-4 text-slate-500">
                          {new Date(ord.order_date).toLocaleDateString("en-IN")}
                        </td>
                        <td className="py-3 px-4">
                          <div className="font-semibold text-slate-800">{ord.customer_name}</div>
                          <div className="text-[11px] text-slate-400">By: {ord.salesman_name || "Sales"}</div>
                        </td>
                        <td className="py-3 px-4 text-slate-600">
                          {ord.place_of_supply}
                        </td>
                        <td className="py-3 px-4 text-right font-mono text-slate-700">
                          ₹{Number(ord.taxable_amount).toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                        </td>
                        <td className="py-3 px-4 text-right font-mono text-slate-600">
                          ₹{(Number(ord.cgst_amount) + Number(ord.sgst_amount) + Number(ord.igst_amount)).toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                        </td>
                        <td className="py-3 px-4 text-right font-mono font-bold text-emerald-700">
                          ₹{Number(ord.grand_total).toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                        </td>
                        <td className="py-3 px-4 text-center">
                          <span className={`inline-block px-2.5 py-1 rounded-full text-[10px] font-bold border uppercase tracking-wider ${getStatusBadge(ord.status)}`}>
                            {ord.status.replace("_", " ")}
                          </span>
                        </td>
                        <td className="py-3 px-4 text-right">
                          <div className="flex items-center justify-end gap-1.5">
                            <button
                              onClick={() => setSelectedOrder(ord)}
                              className="p-1.5 text-slate-600 hover:text-emerald-700 hover:bg-slate-100 rounded-lg transition-colors"
                              title="View Details"
                            >
                              <Eye className="w-4 h-4" />
                            </button>

                            {ord.status === "draft" && (
                              <button
                                onClick={() => handleSubmitOrder(ord.id)}
                                className="px-2 py-1 text-[11px] font-semibold text-blue-700 bg-blue-50 hover:bg-blue-100 rounded-lg border border-blue-200 transition-colors"
                              >
                                Submit
                              </button>
                            )}

                            {canApprove && ord.status === "submitted" && (
                              <>
                                <button
                                  onClick={() => handleApproveOrder(ord)}
                                  className="p-1 text-emerald-700 hover:bg-emerald-50 rounded-lg"
                                  title="Approve Order"
                                >
                                  <Check className="w-4 h-4" />
                                </button>
                                <button
                                  onClick={() => handleRejectOrder(ord)}
                                  className="p-1 text-rose-700 hover:bg-rose-50 rounded-lg"
                                  title="Reject Order"
                                >
                                  <X className="w-4 h-4" />
                                </button>
                              </>
                            )}

                            {canInvoice && (ord.status === "approved" || ord.status === "partially_dispatched") && (
                              <button
                                onClick={() => handleGenerateInvoice(ord)}
                                className="px-2 py-1 text-[11px] font-semibold text-emerald-700 bg-emerald-50 hover:bg-emerald-100 rounded-lg border border-emerald-200 transition-colors"
                              >
                                Tax Invoice
                              </button>
                            )}

                            {canDispatch && (ord.status === "approved" || ord.status === "partially_dispatched") && (
                              <button
                                onClick={() => openDispatchDialog(ord)}
                                className="px-2 py-1 text-[11px] font-semibold text-teal-700 bg-teal-50 hover:bg-teal-100 rounded-lg border border-teal-200 transition-colors inline-flex items-center gap-1"
                              >
                                <Truck className="w-3 h-3" />
                                Dispatch
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------------ */}
      {/* TAB 3: GST TAX INVOICES */}
      {/* ------------------------------------------------------------ */}
      {activeTab === "invoices" && (
        <div className="space-y-4">
          <div className="bg-white rounded-xl border border-slate-200/80 shadow-xs overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="bg-slate-50/80 border-b border-slate-200 text-slate-600 font-semibold">
                    <th className="py-3 px-4">Invoice #</th>
                    <th className="py-3 px-4">Date</th>
                    <th className="py-3 px-4">Order Ref</th>
                    <th className="py-3 px-4">Buyer Details</th>
                    <th className="py-3 px-4">Place of Supply</th>
                    <th className="py-3 px-4 text-right">Taxable (₹)</th>
                    <th className="py-3 px-4 text-right">CGST (₹)</th>
                    <th className="py-3 px-4 text-right">SGST (₹)</th>
                    <th className="py-3 px-4 text-right">IGST (₹)</th>
                    <th className="py-3 px-4 text-right">Total Invoice (₹)</th>
                    <th className="py-3 px-4 text-center">PDF</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {invoices.length === 0 ? (
                    <tr>
                      <td colSpan={11} className="py-8 text-center text-slate-400">
                        No GST tax invoices issued yet. Approve sales orders to generate invoices.
                      </td>
                    </tr>
                  ) : (
                    invoices.map((inv) => (
                      <tr key={inv.id} className="hover:bg-slate-50/50 transition-colors">
                        <td className="py-3 px-4 font-mono font-bold text-slate-900">
                          {inv.invoice_number}
                        </td>
                        <td className="py-3 px-4 text-slate-500">
                          {new Date(inv.invoice_date).toLocaleDateString("en-IN")}
                        </td>
                        <td className="py-3 px-4 font-mono text-slate-600">
                          {inv.order_number || "—"}
                        </td>
                        <td className="py-3 px-4">
                          <div className="font-semibold text-slate-800">{inv.buyer_name}</div>
                          <div className="text-[11px] text-slate-400">GSTIN: {inv.buyer_gstin || "URP"}</div>
                        </td>
                        <td className="py-3 px-4 text-slate-600">
                          {inv.place_of_supply}
                        </td>
                        <td className="py-3 px-4 text-right font-mono">
                          ₹{Number(inv.taxable_amount).toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                        </td>
                        <td className="py-3 px-4 text-right font-mono text-slate-500">
                          ₹{Number(inv.cgst_amount).toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                        </td>
                        <td className="py-3 px-4 text-right font-mono text-slate-500">
                          ₹{Number(inv.sgst_amount).toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                        </td>
                        <td className="py-3 px-4 text-right font-mono text-slate-500">
                          ₹{Number(inv.igst_amount).toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                        </td>
                        <td className="py-3 px-4 text-right font-mono font-bold text-emerald-700">
                          ₹{Number(inv.grand_total).toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                        </td>
                        <td className="py-3 px-4 text-center">
                          <a
                            href={api.getInvoicePdfUrl(inv.id)}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 px-2.5 py-1 text-[11px] font-semibold text-emerald-700 bg-emerald-50 hover:bg-emerald-100 rounded-lg border border-emerald-200 transition-colors"
                          >
                            <Download className="w-3.5 h-3.5" />
                            GST PDF
                          </a>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------------ */}
      {/* TAB 4: DISPATCH DESK */}
      {/* ------------------------------------------------------------ */}
      {activeTab === "dispatches" && (
        <div className="space-y-4">
          <div className="bg-white rounded-xl border border-slate-200/80 shadow-xs overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="bg-slate-50/80 border-b border-slate-200 text-slate-600 font-semibold">
                    <th className="py-3 px-4">Dispatch #</th>
                    <th className="py-3 px-4">Date & Time</th>
                    <th className="py-3 px-4">Order Ref</th>
                    <th className="py-3 px-4">Customer</th>
                    <th className="py-3 px-4">Transporter & Vehicle</th>
                    <th className="py-3 px-4">Delivery Ref</th>
                    <th className="py-3 px-4">Items Dispatched</th>
                    <th className="py-3 px-4 text-center">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {dispatches.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="py-8 text-center text-slate-400">
                        No goods dispatched yet. Use the "Dispatch" action on approved sales orders.
                      </td>
                    </tr>
                  ) : (
                    dispatches.map((dsp) => (
                      <tr key={dsp.id} className="hover:bg-slate-50/50 transition-colors">
                        <td className="py-3 px-4 font-mono font-bold text-slate-900">
                          {dsp.dispatch_number}
                        </td>
                        <td className="py-3 px-4 text-slate-500">
                          {new Date(dsp.dispatch_date).toLocaleString("en-IN")}
                        </td>
                        <td className="py-3 px-4 font-mono text-slate-600">
                          {dsp.order_number || "—"}
                        </td>
                        <td className="py-3 px-4 font-semibold text-slate-800">
                          {dsp.customer_name}
                        </td>
                        <td className="py-3 px-4 text-slate-600">
                          <div>{dsp.transporter_name || "Self Logistics"}</div>
                          <div className="text-[11px] text-slate-400 font-mono">{dsp.vehicle_number || "—"}</div>
                        </td>
                        <td className="py-3 px-4 font-mono text-slate-600">
                          {dsp.delivery_reference || "—"}
                        </td>
                        <td className="py-3 px-4">
                          <div className="space-y-1">
                            {dsp.items.map((it, idx) => (
                              <div key={idx} className="text-[11px] text-slate-700">
                                <span className="font-semibold">{it.product_name || it.product_sku}:</span>{" "}
                                <span className="font-mono text-emerald-700">{Number(it.quantity)} pkts</span>
                              </div>
                            ))}
                          </div>
                        </td>
                        <td className="py-3 px-4 text-center">
                          <span className={`inline-block px-2.5 py-1 rounded-full text-[10px] font-bold border uppercase tracking-wider ${getStatusBadge(dsp.status)}`}>
                            {dsp.status}
                          </span>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------------ */}
      {/* TAB 5: RECEIVABLES & COLLECTIONS */}
      {/* ------------------------------------------------------------ */}
      {activeTab === "receivables" && (
        <div className="space-y-4">
          <div className="bg-white rounded-xl border border-slate-200/80 shadow-xs overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="bg-slate-50/80 border-b border-slate-200 text-slate-600 font-semibold">
                    <th className="py-3 px-4">Receivable ID</th>
                    <th className="py-3 px-4">Customer</th>
                    <th className="py-3 px-4">Invoice #</th>
                    <th className="py-3 px-4 text-right">Invoice Total (₹)</th>
                    <th className="py-3 px-4 text-right">Paid Amount (₹)</th>
                    <th className="py-3 px-4 text-right">Outstanding (₹)</th>
                    <th className="py-3 px-4">Due Date</th>
                    <th className="py-3 px-4 text-center">Status</th>
                    <th className="py-3 px-4 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {receivables.length === 0 ? (
                    <tr>
                      <td colSpan={9} className="py-8 text-center text-slate-400">
                        No customer receivables recorded.
                      </td>
                    </tr>
                  ) : (
                    receivables.map((rec) => (
                      <tr key={rec.id} className="hover:bg-slate-50/50 transition-colors">
                        <td className="py-3 px-4 font-mono font-bold text-slate-700">
                          REC-{rec.id.toString().padStart(4, "0")}
                        </td>
                        <td className="py-3 px-4 font-semibold text-slate-900">
                          {rec.customer_name}
                        </td>
                        <td className="py-3 px-4 font-mono text-slate-600">
                          {rec.invoice_number || "—"}
                        </td>
                        <td className="py-3 px-4 text-right font-mono font-bold text-slate-900">
                          ₹{Number(rec.invoice_total).toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                        </td>
                        <td className="py-3 px-4 text-right font-mono text-emerald-700">
                          ₹{Number(rec.paid_amount).toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                        </td>
                        <td className="py-3 px-4 text-right font-mono font-bold text-amber-800">
                          ₹{Number(rec.outstanding_amount).toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                        </td>
                        <td className="py-3 px-4 text-slate-500">
                          {rec.due_date ? new Date(rec.due_date).toLocaleDateString("en-IN") : "—"}
                        </td>
                        <td className="py-3 px-4 text-center">
                          <span className={`inline-block px-2.5 py-1 rounded-full text-[10px] font-bold border uppercase tracking-wider ${getStatusBadge(rec.payment_status)}`}>
                            {rec.payment_status.replace("_", " ")}
                          </span>
                        </td>
                        <td className="py-3 px-4 text-right">
                          {canRecordPayment && Number(rec.outstanding_amount) > 0 && (
                            <button
                              onClick={() => openPaymentDialog(rec)}
                              className="px-2.5 py-1 text-[11px] font-semibold text-emerald-700 bg-emerald-50 hover:bg-emerald-100 rounded-lg border border-emerald-200 transition-colors inline-flex items-center gap-1"
                            >
                              <CreditCard className="w-3.5 h-3.5" />
                              Record Payment
                            </button>
                          )}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------------ */}
      {/* MODAL: NEW SALES ORDER (FIELD SALES ENTRY) */}
      {/* ------------------------------------------------------------ */}
      {showNewOrderModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 backdrop-blur-xs p-4 overflow-y-auto">
          <div className="bg-white rounded-2xl max-w-3xl w-full p-6 shadow-xl border border-slate-200 my-8">
            <div className="flex items-center justify-between border-b border-slate-100 pb-4 mb-5">
              <div>
                <h3 className="text-base font-bold text-slate-900">Create New Sales Order</h3>
                <p className="text-xs text-slate-500 mt-0.5">Field Salesman Entry & Real-Time GST Calculation</p>
              </div>
              <button
                onClick={() => setShowNewOrderModal(false)}
                className="text-slate-400 hover:text-slate-600 p-1 rounded-lg"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleCreateOrder} className="space-y-5">
              {/* Customer Selector */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Customer / Retailer *</label>
                  <select
                    value={newOrderCustomerId}
                    onChange={(e) => handleCustomerChange(Number(e.target.value))}
                    required
                    className="w-full text-xs bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 focus:ring-1 focus:ring-emerald-500"
                  >
                    <option value="">-- Select Customer --</option>
                    {customers.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name} ({c.code}) - {c.state}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Place of Supply</label>
                  <input
                    type="text"
                    value={newOrderPlaceOfSupply}
                    onChange={(e) => setNewOrderPlaceOfSupply(e.target.value)}
                    placeholder="e.g. Tamil Nadu (33)"
                    className="w-full text-xs bg-slate-50 border border-slate-200 rounded-xl px-3 py-2"
                  />
                </div>
              </div>

              {/* Addresses */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Billing Address</label>
                  <textarea
                    rows={2}
                    value={newOrderBillingAddr}
                    onChange={(e) => setNewOrderBillingAddr(e.target.value)}
                    className="w-full text-xs bg-slate-50 border border-slate-200 rounded-xl px-3 py-2"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Shipping Address</label>
                  <textarea
                    rows={2}
                    value={newOrderShippingAddr}
                    onChange={(e) => setNewOrderShippingAddr(e.target.value)}
                    className="w-full text-xs bg-slate-50 border border-slate-200 rounded-xl px-3 py-2"
                  />
                </div>
              </div>

              {/* Order Lines */}
              <div className="border border-slate-200 rounded-xl p-4 bg-slate-50/50 space-y-3">
                <div className="flex items-center justify-between">
                  <h4 className="text-xs font-bold text-slate-800 uppercase tracking-wider">Order Line Items</h4>
                  <button
                    type="button"
                    onClick={addOrderLine}
                    className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-semibold text-emerald-700 bg-emerald-100 hover:bg-emerald-200 rounded-lg transition-colors"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    Add Item
                  </button>
                </div>

                {newOrderLines.length === 0 ? (
                  <div className="py-4 text-center text-xs text-slate-400">
                    No items added. Click "Add Item" to add packaged snacks to this order.
                  </div>
                ) : (
                  <div className="space-y-2">
                    {newOrderLines.map((line, idx) => (
                      <div key={idx} className="flex flex-col sm:flex-row items-center gap-2 bg-white p-2.5 rounded-lg border border-slate-200 text-xs">
                        <div className="flex-1 w-full">
                          <label className="block text-[10px] text-slate-400 font-semibold mb-0.5">Product</label>
                          <select
                            value={line.product_id}
                            onChange={(e) => updateOrderLine(idx, "product_id", e.target.value)}
                            className="w-full bg-slate-50 border border-slate-200 rounded-md px-2 py-1 text-xs"
                          >
                            {products.map((p) => (
                              <option key={p.id} value={p.id}>
                                {p.name} ({p.sku}) - ₹{Number(p.selling_price)}
                              </option>
                            ))}
                          </select>
                        </div>

                        <div className="w-24">
                          <label className="block text-[10px] text-slate-400 font-semibold mb-0.5">Quantity (pkts)</label>
                          <input
                            type="number"
                            min="1"
                            value={line.quantity}
                            onChange={(e) => updateOrderLine(idx, "quantity", e.target.value)}
                            className="w-full bg-slate-50 border border-slate-200 rounded-md px-2 py-1 text-xs text-right font-mono"
                          />
                        </div>

                        <div className="w-28">
                          <label className="block text-[10px] text-slate-400 font-semibold mb-0.5">Price (₹)</label>
                          <input
                            type="number"
                            step="0.01"
                            value={line.unit_price}
                            onChange={(e) => updateOrderLine(idx, "unit_price", e.target.value)}
                            className="w-full bg-slate-50 border border-slate-200 rounded-md px-2 py-1 text-xs text-right font-mono"
                          />
                        </div>

                        <div className="w-20">
                          <label className="block text-[10px] text-slate-400 font-semibold mb-0.5">Disc %</label>
                          <input
                            type="number"
                            step="0.1"
                            min="0"
                            max="100"
                            value={line.discount_percent}
                            onChange={(e) => updateOrderLine(idx, "discount_percent", e.target.value)}
                            className="w-full bg-slate-50 border border-slate-200 rounded-md px-2 py-1 text-xs text-right font-mono"
                          />
                        </div>

                        <button
                          type="button"
                          onClick={() => removeOrderLine(idx)}
                          className="p-1.5 text-rose-500 hover:bg-rose-50 rounded-md mt-3 sm:mt-0"
                          title="Remove item"
                        >
                          <X className="w-4 h-4" />
                        </button>
                      </div>
                    ))}
                  </div>
                )}

                {/* Calculation Summary Box */}
                {newOrderLines.length > 0 && (
                  <div className="bg-emerald-50/60 p-4 rounded-xl border border-emerald-100 text-xs space-y-1.5">
                    <div className="flex justify-between text-slate-600">
                      <span>Subtotal (Gross):</span>
                      <span className="font-mono">₹{orderPreviewCalculations.subtotal.toFixed(2)}</span>
                    </div>
                    {orderPreviewCalculations.totalDiscount > 0 && (
                      <div className="flex justify-between text-amber-700">
                        <span>Discount:</span>
                        <span className="font-mono">-₹{orderPreviewCalculations.totalDiscount.toFixed(2)}</span>
                      </div>
                    )}
                    <div className="flex justify-between text-slate-700 font-semibold">
                      <span>Taxable Value:</span>
                      <span className="font-mono">₹{orderPreviewCalculations.taxable.toFixed(2)}</span>
                    </div>

                    {orderPreviewCalculations.isInterstate ? (
                      <div className="flex justify-between text-blue-700">
                        <span>Integrated Tax (IGST 5%):</span>
                        <span className="font-mono">₹{orderPreviewCalculations.igst.toFixed(2)}</span>
                      </div>
                    ) : (
                      <>
                        <div className="flex justify-between text-emerald-800">
                          <span>Central Tax (CGST 2.5%):</span>
                          <span className="font-mono">₹{orderPreviewCalculations.cgst.toFixed(2)}</span>
                        </div>
                        <div className="flex justify-between text-emerald-800">
                          <span>State Tax (SGST 2.5%):</span>
                          <span className="font-mono">₹{orderPreviewCalculations.sgst.toFixed(2)}</span>
                        </div>
                      </>
                    )}

                    <div className="flex justify-between text-sm font-bold text-slate-900 border-t border-emerald-200/60 pt-2 mt-2">
                      <span>Grand Total (Payable):</span>
                      <span className="font-mono text-emerald-800">
                        ₹{orderPreviewCalculations.grandTotal.toFixed(2)}
                      </span>
                    </div>
                  </div>
                )}
              </div>

              {/* Notes */}
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Order Notes / Delivery Instructions</label>
                <input
                  type="text"
                  value={newOrderNotes}
                  onChange={(e) => setNewOrderNotes(e.target.value)}
                  placeholder="e.g. Priority dispatch, deliver before Friday"
                  className="w-full text-xs bg-slate-50 border border-slate-200 rounded-xl px-3 py-2"
                />
              </div>

              <div className="flex items-center justify-end gap-3 pt-4 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowNewOrderModal(false)}
                  className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-xl transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={loading}
                  className="px-5 py-2 text-xs font-semibold text-white bg-emerald-600 hover:bg-emerald-700 rounded-xl transition-colors shadow-xs"
                >
                  {loading ? "Creating..." : "Create Sales Order (Draft)"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------------ */}
      {/* DRAWER / MODAL: ORDER DETAILS & WORKFLOW */}
      {/* ------------------------------------------------------------ */}
      {selectedOrder && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 backdrop-blur-xs p-4 overflow-y-auto">
          <div className="bg-white rounded-2xl max-w-2xl w-full p-6 shadow-xl border border-slate-200 my-8">
            <div className="flex items-center justify-between border-b border-slate-100 pb-4 mb-4">
              <div>
                <div className="flex items-center gap-2">
                  <h3 className="text-base font-bold text-slate-900">{selectedOrder.order_number}</h3>
                  <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border uppercase ${getStatusBadge(selectedOrder.status)}`}>
                    {selectedOrder.status.replace("_", " ")}
                  </span>
                </div>
                <p className="text-xs text-slate-500 mt-0.5">
                  Customer: <span className="font-semibold text-slate-800">{selectedOrder.customer_name}</span> | Date: {new Date(selectedOrder.order_date).toLocaleDateString("en-IN")}
                </p>
              </div>
              <button
                onClick={() => setSelectedOrder(null)}
                className="text-slate-400 hover:text-slate-600 p-1 rounded-lg"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Content */}
            <div className="space-y-4 text-xs">
              {/* Meta Cards */}
              <div className="grid grid-cols-2 gap-3 bg-slate-50 p-3 rounded-xl border border-slate-200">
                <div>
                  <span className="text-slate-400 text-[11px] block">Place of Supply:</span>
                  <span className="font-semibold text-slate-800">{selectedOrder.place_of_supply}</span>
                </div>
                <div>
                  <span className="text-slate-400 text-[11px] block">Payment Terms:</span>
                  <span className="font-semibold text-slate-800">{selectedOrder.payment_terms}</span>
                </div>
                <div className="col-span-2">
                  <span className="text-slate-400 text-[11px] block">Delivery / Shipping Address:</span>
                  <span className="text-slate-700">{selectedOrder.shipping_address}</span>
                </div>
              </div>

              {/* Items List */}
              <div className="border border-slate-200 rounded-xl overflow-hidden">
                <table className="w-full text-left border-collapse text-xs">
                  <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 font-semibold">
                    <tr>
                      <th className="py-2 px-3">Product</th>
                      <th className="py-2 px-3 text-right">Ordered</th>
                      <th className="py-2 px-3 text-right">Dispatched</th>
                      <th className="py-2 px-3 text-right">Rate</th>
                      <th className="py-2 px-3 text-right">Taxable</th>
                      <th className="py-2 px-3 text-right">Total</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {selectedOrder.items.map((it) => (
                      <tr key={it.id}>
                        <td className="py-2 px-3">
                          <div className="font-semibold text-slate-800">{it.product_name}</div>
                          <div className="text-[10px] text-slate-400 font-mono">HSN: {it.hsn_code}</div>
                        </td>
                        <td className="py-2 px-3 text-right font-mono">{Number(it.ordered_quantity)}</td>
                        <td className="py-2 px-3 text-right font-mono text-emerald-700 font-semibold">
                          {Number(it.dispatched_quantity)}
                        </td>
                        <td className="py-2 px-3 text-right font-mono">₹{Number(it.unit_selling_price)}</td>
                        <td className="py-2 px-3 text-right font-mono">₹{Number(it.taxable_amount)}</td>
                        <td className="py-2 px-3 text-right font-mono font-bold text-slate-900">
                          ₹{Number(it.total_amount)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Totals Breakdown */}
              <div className="p-3 bg-emerald-50/50 rounded-xl border border-emerald-100 space-y-1">
                <div className="flex justify-between text-slate-600">
                  <span>Taxable Subtotal:</span>
                  <span className="font-mono">₹{Number(selectedOrder.taxable_amount).toFixed(2)}</span>
                </div>
                {Number(selectedOrder.igst_amount) > 0 ? (
                  <div className="flex justify-between text-blue-700">
                    <span>IGST (5%):</span>
                    <span className="font-mono">₹{Number(selectedOrder.igst_amount).toFixed(2)}</span>
                  </div>
                ) : (
                  <>
                    <div className="flex justify-between text-emerald-700">
                      <span>CGST (2.5%):</span>
                      <span className="font-mono">₹{Number(selectedOrder.cgst_amount).toFixed(2)}</span>
                    </div>
                    <div className="flex justify-between text-emerald-700">
                      <span>SGST (2.5%):</span>
                      <span className="font-mono">₹{Number(selectedOrder.sgst_amount).toFixed(2)}</span>
                    </div>
                  </>
                )}
                <div className="flex justify-between text-sm font-bold text-slate-900 border-t border-emerald-200 pt-1.5 mt-1.5">
                  <span>Grand Total:</span>
                  <span className="font-mono text-emerald-800">₹{Number(selectedOrder.grand_total).toFixed(2)}</span>
                </div>
              </div>

              {/* Action Buttons */}
              <div className="flex flex-wrap items-center justify-end gap-2 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => handleCheckStock(selectedOrder)}
                  className="px-3 py-1.5 text-xs font-semibold text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-xl transition-colors inline-flex items-center gap-1"
                >
                  <Eye className="w-3.5 h-3.5" />
                  Check Stock
                </button>

                {selectedOrder.status === "draft" && (
                  <button
                    type="button"
                    onClick={() => handleSubmitOrder(selectedOrder.id)}
                    className="px-3 py-1.5 text-xs font-semibold text-white bg-blue-600 hover:bg-blue-700 rounded-xl transition-colors"
                  >
                    Submit for Approval
                  </button>
                )}

                {canApprove && selectedOrder.status === "submitted" && (
                  <>
                    <button
                      type="button"
                      onClick={() => handleApproveOrder(selectedOrder)}
                      className="px-3 py-1.5 text-xs font-semibold text-white bg-emerald-600 hover:bg-emerald-700 rounded-xl transition-colors inline-flex items-center gap-1"
                    >
                      <Check className="w-3.5 h-3.5" />
                      Approve Order
                    </button>
                    <button
                      type="button"
                      onClick={() => handleRejectOrder(selectedOrder)}
                      className="px-3 py-1.5 text-xs font-semibold text-rose-700 bg-rose-50 hover:bg-rose-100 rounded-xl transition-colors border border-rose-200"
                    >
                      Reject
                    </button>
                  </>
                )}

                {canInvoice && (selectedOrder.status === "approved" || selectedOrder.status === "partially_dispatched") && (
                  <button
                    type="button"
                    onClick={() => handleGenerateInvoice(selectedOrder)}
                    className="px-3 py-1.5 text-xs font-semibold text-white bg-emerald-600 hover:bg-emerald-700 rounded-xl transition-colors inline-flex items-center gap-1"
                  >
                    <FileText className="w-3.5 h-3.5" />
                    Issue GST Invoice
                  </button>
                )}

                {canDispatch && (selectedOrder.status === "approved" || selectedOrder.status === "partially_dispatched") && (
                  <button
                    type="button"
                    onClick={() => {
                      const tgt = selectedOrder;
                      setSelectedOrder(null);
                      openDispatchDialog(tgt);
                    }}
                    className="px-3 py-1.5 text-xs font-semibold text-white bg-teal-600 hover:bg-teal-700 rounded-xl transition-colors inline-flex items-center gap-1"
                  >
                    <Truck className="w-3.5 h-3.5" />
                    Dispatch Goods
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------------ */}
      {/* MODAL: STOCK AVAILABILITY CHECK */}
      {/* ------------------------------------------------------------ */}
      {showStockCheckModal && stockCheckResult && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 backdrop-blur-xs p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 shadow-xl border border-slate-200">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3 mb-4">
              <h3 className="text-sm font-bold text-slate-900">
                Finished Goods Inventory Check — {stockCheckResult.order_number}
              </h3>
              <button
                onClick={() => setShowStockCheckModal(false)}
                className="text-slate-400 hover:text-slate-600 p-1"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="space-y-3 text-xs">
              {stockCheckResult.has_shortage ? (
                <div className="p-3 bg-amber-50 text-amber-900 rounded-xl border border-amber-200 flex items-center gap-2">
                  <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0" />
                  <div>
                    <span className="font-bold">Inventory Shortage Detected!</span> Available stock in warehouse is less than requested quantity. Over-dispatch will be blocked. Partial dispatch is allowed.
                  </div>
                </div>
              ) : (
                <div className="p-3 bg-emerald-50 text-emerald-900 rounded-xl border border-emerald-200 flex items-center gap-2">
                  <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0" />
                  <div>
                    <span className="font-bold">Stock Available!</span> All finished goods packets are available in inventory for complete dispatch.
                  </div>
                </div>
              )}

              <div className="border border-slate-200 rounded-xl overflow-hidden mt-2">
                <table className="w-full text-left border-collapse text-xs">
                  <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 font-semibold">
                    <tr>
                      <th className="py-2 px-3">Item</th>
                      <th className="py-2 px-3 text-right">Needed</th>
                      <th className="py-2 px-3 text-right">In Stock</th>
                      <th className="py-2 px-3 text-right">Shortage</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {stockCheckResult.items.map((it, idx) => (
                      <tr key={idx}>
                        <td className="py-2 px-3 font-semibold text-slate-800">{it.product_name} ({it.sku})</td>
                        <td className="py-2 px-3 text-right font-mono">{it.needed_quantity}</td>
                        <td className="py-2 px-3 text-right font-mono text-slate-700">{it.available_quantity}</td>
                        <td className={`py-2 px-3 text-right font-mono font-bold ${it.shortage > 0 ? "text-rose-600" : "text-emerald-600"}`}>
                          {it.shortage > 0 ? `-${it.shortage}` : "OK"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="flex justify-end pt-3">
                <button
                  type="button"
                  onClick={() => setShowStockCheckModal(false)}
                  className="px-4 py-2 text-xs font-semibold text-white bg-slate-800 hover:bg-slate-900 rounded-xl"
                >
                  Close
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------------ */}
      {/* MODAL: DISPATCH GOODS */}
      {/* ------------------------------------------------------------ */}
      {showDispatchModal && dispatchOrderTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 backdrop-blur-xs p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 shadow-xl border border-slate-200">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3 mb-4">
              <div>
                <h3 className="text-base font-bold text-slate-900">Dispatch Order {dispatchOrderTarget.order_number}</h3>
                <p className="text-xs text-slate-500">Warehouse stock deduction & transporter assignment</p>
              </div>
              <button
                onClick={() => setShowDispatchModal(false)}
                className="text-slate-400 hover:text-slate-600 p-1"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleExecuteDispatch} className="space-y-4 text-xs">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Vehicle Number</label>
                  <input
                    type="text"
                    placeholder="e.g. TN-38-BZ-4412"
                    value={dispatchVehicle}
                    onChange={(e) => setDispatchVehicle(e.target.value)}
                    className="w-full text-xs bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-mono"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Transporter Name</label>
                  <input
                    type="text"
                    placeholder="e.g. FastTrack Cargo"
                    value={dispatchTransporter}
                    onChange={(e) => setDispatchTransporter(e.target.value)}
                    className="w-full text-xs bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5"
                  />
                </div>
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Delivery Reference / LR Number</label>
                <input
                  type="text"
                  placeholder="e.g. LR-99218"
                  value={dispatchRef}
                  onChange={(e) => setDispatchRef(e.target.value)}
                  className="w-full text-xs bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-mono"
                />
              </div>

              {/* Items Quantity to Dispatch */}
              <div className="border border-slate-200 rounded-xl p-3 bg-slate-50 space-y-2">
                <span className="font-bold text-slate-700 block">Quantities to Dispatch (Packets)</span>
                {dispatchOrderTarget.items.map((it) => {
                  const rem = Number(it.ordered_quantity) - Number(it.dispatched_quantity);
                  return (
                    <div key={it.id} className="flex items-center justify-between bg-white p-2 rounded-lg border border-slate-200">
                      <div>
                        <div className="font-semibold text-slate-800">{it.product_name}</div>
                        <div className="text-[10px] text-slate-500">
                          Ordered: {Number(it.ordered_quantity)} | Dispatched: {Number(it.dispatched_quantity)} | Remaining: {rem}
                        </div>
                      </div>

                      <div className="w-24">
                        <input
                          type="number"
                          min="0"
                          max={rem}
                          value={dispatchLineQtys[it.product_id] || 0}
                          onChange={(e) =>
                            setDispatchLineQtys((prev) => ({
                              ...prev,
                              [it.product_id]: Number(e.target.value),
                            }))
                          }
                          className="w-full text-xs bg-slate-50 border border-slate-200 rounded-md px-2 py-1 text-right font-mono font-bold text-emerald-700"
                        />
                      </div>
                    </div>
                  );
                })}
              </div>

              <div className="p-3 bg-amber-50/70 border border-amber-200 text-amber-900 rounded-xl text-[11px] leading-relaxed">
                <span className="font-bold">Stock Deduction Notice:</span> Confirming dispatch will post an "OUT" movement in the Stock Ledger and deduct finished goods packets from the warehouse balance. Over-dispatch beyond stock is blocked.
              </div>

              <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowDispatchModal(false)}
                  className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-xl"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={loading}
                  className="px-5 py-2 text-xs font-semibold text-white bg-teal-600 hover:bg-teal-700 rounded-xl shadow-xs"
                >
                  {loading ? "Processing..." : "Confirm & Dispatch"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------------ */}
      {/* MODAL: RECORD CUSTOMER PAYMENT */}
      {/* ------------------------------------------------------------ */}
      {showPaymentModal && targetReceivable && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 backdrop-blur-xs p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-xl border border-slate-200">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3 mb-4">
              <div>
                <h3 className="text-base font-bold text-slate-900">Record Payment Collection</h3>
                <p className="text-xs text-slate-500">Customer: {targetReceivable.customer_name}</p>
              </div>
              <button
                onClick={() => setShowPaymentModal(false)}
                className="text-slate-400 hover:text-slate-600 p-1"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleRecordPayment} className="space-y-4 text-xs">
              <div className="p-3 bg-slate-50 rounded-xl border border-slate-200 space-y-1">
                <div className="flex justify-between text-slate-600">
                  <span>Invoice Total:</span>
                  <span className="font-mono">₹{Number(targetReceivable.invoice_total).toFixed(2)}</span>
                </div>
                <div className="flex justify-between text-emerald-700">
                  <span>Already Paid:</span>
                  <span className="font-mono">₹{Number(targetReceivable.paid_amount).toFixed(2)}</span>
                </div>
                <div className="flex justify-between text-amber-800 font-bold border-t border-slate-200 pt-1 mt-1">
                  <span>Current Outstanding:</span>
                  <span className="font-mono">₹{Number(targetReceivable.outstanding_amount).toFixed(2)}</span>
                </div>
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Amount Paid (₹) *</label>
                <input
                  type="number"
                  step="0.01"
                  max={Number(targetReceivable.outstanding_amount)}
                  min="1"
                  required
                  value={paymentAmount}
                  onChange={(e) => setPaymentAmount(e.target.value)}
                  className="w-full text-xs bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-mono font-bold text-emerald-800"
                />
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Payment Mode</label>
                <select
                  value={paymentMode}
                  onChange={(e) => setPaymentMode(e.target.value)}
                  className="w-full text-xs bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5"
                >
                  <option value="Bank Transfer">NEFT / RTGS / IMPS</option>
                  <option value="UPI">UPI / QR Code</option>
                  <option value="Cheque">Bank Cheque</option>
                  <option value="Cash">Cash Receipt</option>
                </select>
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Bank Reference / UTR Number</label>
                <input
                  type="text"
                  placeholder="e.g. UTR192837465"
                  value={paymentNote}
                  onChange={(e) => setPaymentNote(e.target.value)}
                  className="w-full text-xs bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 font-mono"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowPaymentModal(false)}
                  className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-xl"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={loading}
                  className="px-5 py-2 text-xs font-semibold text-white bg-emerald-600 hover:bg-emerald-700 rounded-xl shadow-xs"
                >
                  {loading ? "Recording..." : "Record Payment"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
