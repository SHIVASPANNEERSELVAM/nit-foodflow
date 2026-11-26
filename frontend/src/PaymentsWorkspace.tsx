import React, { useState, useEffect, useCallback, useMemo } from "react";
import {
  CreditCard,
  Search,
  Plus,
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
  Building2,
  Phone,
  Mail,
  MessageSquare,
  UserCheck,
  Calendar,
  Layers,
  ArrowRight,
  TrendingUp,
  ShieldAlert,
  Sliders,
  Share2,
  Trash2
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
  CustomerPaymentType,
  ReceivablesSummaryType,
  ReceivablesAgeingType,
  CustomerLedgerType,
  PaymentReminderType,
  CustomerReceivableType
} from "./types";

interface PaymentsWorkspaceProps {
  currentUser: UserProfile | null;
  customers: CustomerItem[];
  showToast: (msg: string, type?: "success" | "error") => void;
  setConfirmDialog: (dialog: any) => void;
}

export const PaymentsWorkspace: React.FC<PaymentsWorkspaceProps> = ({
  currentUser,
  customers,
  showToast,
  setConfirmDialog,
}) => {
  const [activeTab, setActiveTab] = useState<
    "overview" | "payments" | "receivables" | "ageing" | "ledger" | "reminders"
  >("overview");
  const [loading, setLoading] = useState<boolean>(false);

  // Core Data
  const [summary, setSummary] = useState<ReceivablesSummaryType | null>(null);
  const [payments, setPayments] = useState<CustomerPaymentType[]>([]);
  const [receivables, setReceivables] = useState<CustomerReceivableType[]>([]);
  const [ageing, setAgeing] = useState<ReceivablesAgeingType | null>(null);
  const [reminders, setReminders] = useState<PaymentReminderType[]>([]);

  // Filters
  const [searchQuery, setSearchQuery] = useState("");
  const [customerFilter, setCustomerFilter] = useState<number | "all">("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [paymentMethodFilter, setPaymentMethodFilter] = useState("all");

  // Ledger state
  const [selectedLedgerCustomerId, setSelectedLedgerCustomerId] = useState<number>(
    customers.length > 0 ? customers[0].id : 1
  );
  const [customerLedger, setCustomerLedger] = useState<CustomerLedgerType | null>(null);
  const [ledgerLoading, setLedgerLoading] = useState(false);

  // Modals
  const [showRecordPaymentModal, setShowRecordPaymentModal] = useState(false);
  const [selectedPaymentDetails, setSelectedPaymentDetails] = useState<CustomerPaymentType | null>(null);
  const [showAllocateModal, setShowAllocateModal] = useState(false);
  const [allocatingPayment, setAllocatingPayment] = useState<CustomerPaymentType | null>(null);
  const [showReminderModal, setShowReminderModal] = useState(false);
  const [reminderTargetCustomer, setReminderTargetCustomer] = useState<number | "">("");
  const [reminderTargetInvoice, setReminderTargetInvoice] = useState<number | "">("");

  // Record Payment Form
  const [payCustId, setPayCustId] = useState<number | "">("");
  const [payAmount, setPayAmount] = useState<string>("");
  const [payMethod, setPayMethod] = useState<string>("bank_transfer");
  const [payRef, setPayRef] = useState<string>("");
  const [payBank, setPayBank] = useState<string>("State Bank of India");
  const [payNotes, setPayNotes] = useState<string>("");
  const [payDate, setPayDate] = useState<string>(new Date().toISOString().slice(0, 10));
  const [payAllocations, setPayAllocations] = useState<{ [invoiceId: number]: string }>({});
  const [custPendingInvoices, setCustPendingInvoices] = useState<any[]>([]);

  // Allocate Advance Form
  const [advanceAllocations, setAdvanceAllocations] = useState<{ [invoiceId: number]: string }>({});

  // Record Reminder Form
  const [remCustId, setRemCustId] = useState<number | "">("");
  const [remInvId, setRemInvId] = useState<number | "">("");
  const [remChannel, setRemChannel] = useState<string>("phone");
  const [remContactPerson, setRemContactPerson] = useState<string>("");
  const [remContactInfo, setRemContactInfo] = useState<string>("");
  const [remResponseStatus, setRemResponseStatus] = useState<string>("promised_payment");
  const [remPromisedDate, setRemPromisedDate] = useState<string>("");
  const [remNotes, setRemNotes] = useState<string>("");

  // Role permissions
  const role = currentUser?.role || "salesman";
  const isAccountantOrAdmin = role === "owner" || role === "admin" || role === "accountant";
  const isProduction = role === "production";

  // ------------------------------------------------------------
  // Data Fetching
  // ------------------------------------------------------------

  const loadData = useCallback(async () => {
    if (isProduction) return;
    setLoading(true);
    try {
      const [sumData, payData, recData, ageData, remData] = await Promise.all([
        api.getReceivablesSummary().catch(() => null),
        api.getPayments().catch(() => []),
        api.getReceivablesList().catch(() => []),
        api.getReceivablesAgeing().catch(() => null),
        api.getPaymentReminders().catch(() => []),
      ]);

      if (sumData) setSummary(sumData);
      setPayments(payData);
      setReceivables(recData);
      if (ageData) setAgeing(ageData);
      setReminders(remData);
    } catch (err: any) {
      showToast(err.message || "Failed to load payments data", "error");
    } finally {
      setLoading(false);
    }
  }, [isProduction, showToast]);

  const loadLedger = useCallback(async (custId: number) => {
    if (!custId) return;
    setLedgerLoading(true);
    try {
      const data = await api.getCustomerLedger(custId);
      setCustomerLedger(data);
    } catch (err: any) {
      showToast(err.response?.data?.detail || "Failed to fetch customer ledger", "error");
    } finally {
      setLedgerLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    if (activeTab === "ledger" && selectedLedgerCustomerId) {
      loadLedger(selectedLedgerCustomerId);
    }
  }, [activeTab, selectedLedgerCustomerId, loadLedger]);

  // Handle Customer Selection in Payment Form (load pending invoices)
  const handlePaymentCustomerChange = async (custId: number) => {
    setPayCustId(custId);
    setPayAllocations({});
    if (!custId) {
      setCustPendingInvoices([]);
      return;
    }
    try {
      const details = await api.getCustomerReceivablesDetails(custId);
      setCustPendingInvoices(details.pending_invoices || []);
    } catch (e) {
      setCustPendingInvoices([]);
    }
  };

  // Submit Payment
  const handleRecordPayment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!payCustId) {
      showToast("Please select a customer", "error");
      return;
    }
    const amt = parseFloat(payAmount);
    if (isNaN(amt) || amt <= 0) {
      showToast("Please enter a valid payment amount", "error");
      return;
    }

    const allocList = Object.entries(payAllocations)
      .filter(([_, val]) => parseFloat(val) > 0)
      .map(([invId, val]) => ({
        invoice_id: parseInt(invId),
        allocated_amount: parseFloat(val),
        notes: "Direct payment allocation"
      }));

    const totalAlloc = allocList.reduce((acc, it) => acc + it.allocated_amount, 0);
    if (totalAlloc > amt) {
      showToast(`Total allocations (₹${totalAlloc.toLocaleString()}) cannot exceed amount received (₹${amt.toLocaleString()})`, "error");
      return;
    }

    setLoading(true);
    try {
      const payload = {
        customer_id: payCustId,
        amount_received: amt,
        payment_method: payMethod,
        transaction_reference: payRef,
        bank_details: payBank,
        notes: payNotes,
        payment_date: payDate,
        allocations: allocList
      };

      const res = await api.recordPayment(payload);
      showToast(`Payment ${res.receipt_number} recorded successfully! Receipt PDF generated.`, "success");
      setShowRecordPaymentModal(false);
      setPayCustId("");
      setPayAmount("");
      setPayRef("");
      setPayNotes("");
      setPayAllocations({});
      loadData();
      if (selectedLedgerCustomerId === payCustId) {
        loadLedger(payCustId);
      }
    } catch (err: any) {
      showToast(err.response?.data?.detail || "Failed to record payment", "error");
    } finally {
      setLoading(false);
    }
  };

  // Open Advance Allocation Modal
  const handleOpenAllocateModal = async (payment: CustomerPaymentType) => {
    setAllocatingPayment(payment);
    setAdvanceAllocations({});
    setShowAllocateModal(true);
    try {
      const details = await api.getCustomerReceivablesDetails(payment.customer_id);
      setCustPendingInvoices(details.pending_invoices || []);
    } catch (e) {
      setCustPendingInvoices([]);
    }
  };

  // Submit Advance Allocation
  const handleSaveAllocation = async () => {
    if (!allocatingPayment) return;
    const allocList = Object.entries(advanceAllocations)
      .filter(([_, val]) => parseFloat(val) > 0)
      .map(([invId, val]) => ({
        invoice_id: parseInt(invId),
        allocated_amount: parseFloat(val),
        notes: "Advance allocation"
      }));

    if (allocList.length === 0) {
      showToast("Please enter an amount to allocate", "error");
      return;
    }

    const totalAlloc = allocList.reduce((acc, it) => acc + it.allocated_amount, 0);
    const unallocatedAvail = parseFloat(String(allocatingPayment.unallocated_amount));
    if (totalAlloc > unallocatedAvail) {
      showToast(`Total allocation (₹${totalAlloc.toLocaleString()}) exceeds available advance (₹${unallocatedAvail.toLocaleString()})`, "error");
      return;
    }

    setLoading(true);
    try {
      await api.allocatePayment(allocatingPayment.id, allocList);
      showToast(`Advance allocated successfully! Invoices updated.`, "success");
      setShowAllocateModal(false);
      setAllocatingPayment(null);
      loadData();
    } catch (err: any) {
      showToast(err.response?.data?.detail || "Failed to allocate advance", "error");
    } finally {
      setLoading(false);
    }
  };

  // Reverse Allocation
  const handleReverseAllocation = (paymentId: number, allocationId: number, amount: string | number) => {
    setConfirmDialog({
      isOpen: true,
      title: "Reverse Allocation?",
      message: `Are you sure you want to reverse allocation of ₹${Number(amount).toLocaleString()}? The invoice balance and payment unallocated advance will be restored.`,
      confirmText: "Reverse Allocation",
      onConfirm: async () => {
        try {
          await api.reversePaymentAllocation(paymentId, allocationId);
          showToast("Allocation reversed successfully!", "success");
          loadData();
          if (selectedPaymentDetails) {
            const updated = await api.getPaymentDetails(paymentId);
            setSelectedPaymentDetails(updated);
          }
        } catch (err: any) {
          showToast(err.response?.data?.detail || "Failed to reverse allocation", "error");
        } finally {
          setConfirmDialog(null);
        }
      }
    });
  };

  // Submit Reminder
  const handleRecordReminder = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!remCustId) {
      showToast("Please select a customer", "error");
      return;
    }

    setLoading(true);
    try {
      await api.recordPaymentReminder({
        customer_id: remCustId,
        invoice_id: remInvId || undefined,
        reminder_channel: remChannel,
        contact_person: remContactPerson,
        contact_phone_or_email: remContactInfo,
        notes: remNotes,
        response_status: remResponseStatus,
        promised_payment_date: remPromisedDate || undefined
      });
      showToast("Payment reminder recorded successfully!", "success");
      setShowReminderModal(false);
      setRemNotes("");
      loadData();
    } catch (err: any) {
      showToast(err.response?.data?.detail || "Failed to record reminder", "error");
    } finally {
      setLoading(false);
    }
  };

  // Filtered Payments
  const filteredPayments = useMemo(() => {
    return payments.filter((p) => {
      const matchQuery =
        !searchQuery ||
        p.receipt_number.toLowerCase().includes(searchQuery.toLowerCase()) ||
        (p.customer_name && p.customer_name.toLowerCase().includes(searchQuery.toLowerCase())) ||
        p.transaction_reference.toLowerCase().includes(searchQuery.toLowerCase());
      const matchCust = customerFilter === "all" || p.customer_id === customerFilter;
      const matchMethod = paymentMethodFilter === "all" || p.payment_method === paymentMethodFilter;
      return matchQuery && matchCust && matchMethod;
    });
  }, [payments, searchQuery, customerFilter, paymentMethodFilter]);

  // Filtered Receivables
  const filteredReceivables = useMemo(() => {
    return receivables.filter((r) => {
      const matchQuery =
        !searchQuery ||
        (r.invoice_number && r.invoice_number.toLowerCase().includes(searchQuery.toLowerCase())) ||
        (r.customer_name && r.customer_name.toLowerCase().includes(searchQuery.toLowerCase()));
      const matchCust = customerFilter === "all" || r.customer_id === customerFilter;
      const matchStatus = statusFilter === "all" || r.payment_status === statusFilter;
      return matchQuery && matchCust && matchStatus;
    });
  }, [receivables, searchQuery, customerFilter, statusFilter]);

  if (isProduction) {
    return (
      <div className="panel-card" style={{ padding: 40, textAlign: "center" }}>
        <ShieldAlert size={48} color="#ef4444" style={{ margin: "0 auto 16px" }} />
        <h3>Access Restricted</h3>
        <p style={{ color: "#64748b", maxWidth: 450, margin: "0 auto" }}>
          Production personnel do not have access to financial payments, receivables, and customer accounting ledgers.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* 1. Header Banner */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 bg-white p-6 rounded-2xl border border-slate-200/80 shadow-sm">
        <div>
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-emerald-50 text-emerald-700 rounded-xl">
              <CreditCard className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-slate-900 tracking-tight">Payments & Receivables Engine</h1>
              <p className="text-xs text-slate-500 font-medium mt-0.5">
                Phase 5 — Customer Payments, Multi-Invoice Allocations, Account Ledger Reconciliation & AR Ageing
              </p>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            onClick={loadData}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-semibold text-slate-700 bg-slate-50 hover:bg-slate-100 rounded-xl border border-slate-200 transition-all shadow-xs"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin text-emerald-600" : ""}`} />
            Refresh
          </button>

          {isAccountantOrAdmin && (
            <button
              onClick={() => {
                setPayCustId("");
                setPayAmount("");
                setPayRef("");
                setPayNotes("");
                setPayAllocations({});
                setShowRecordPaymentModal(true);
              }}
              className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-emerald-600 hover:bg-emerald-700 rounded-xl shadow-xs transition-all"
            >
              <Plus className="w-4 h-4" />
              Record Payment
            </button>
          )}

          <button
            onClick={() => {
              setRemCustId("");
              setRemInvId("");
              setRemNotes("");
              setShowReminderModal(true);
            }}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold text-slate-700 bg-white hover:bg-slate-50 border border-slate-200 rounded-xl shadow-xs transition-all"
          >
            <Phone className="w-4 h-4 text-emerald-600" />
            Payment Reminder
          </button>
        </div>
      </div>

      {/* 2. Workspace Navigation Tabs */}
      <div className="flex border-b border-slate-200 gap-1 bg-white px-4 rounded-xl shadow-xs overflow-x-auto">
        {[
          { key: "overview", label: "Receivables Dashboard", icon: DollarSign, count: null },
          { key: "payments", label: "Payment Register", icon: CreditCard, count: payments.length },
          { key: "receivables", label: "Outstanding Invoices", icon: Clock, count: receivables.filter(r => Number(r.outstanding_amount) > 0).length },
          { key: "ageing", label: "AR Ageing Report", icon: Layers, count: null },
          { key: "ledger", label: "Customer Ledger", icon: FileText, count: null },
          { key: "reminders", label: "Follow-up Reminders", icon: Phone, count: reminders.length },
        ].map((tab) => {
          const IconComponent = tab.icon;
          return (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key as any)}
              className={`flex items-center gap-2 px-4 py-3 text-xs font-semibold border-b-2 transition-all whitespace-nowrap ${
                activeTab === tab.key
                  ? "border-emerald-600 text-emerald-700"
                  : "border-transparent text-slate-500 hover:text-slate-800"
              }`}
            >
              <IconComponent className="w-4 h-4" />
              <span>{tab.label}</span>
              {tab.count !== null && (
                <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                  activeTab === tab.key ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-600"
                }`}>
                  {tab.count}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* ------------------------------------------------------------ */}
      {/* TAB 1: RECEIVABLES DASHBOARD OVERVIEW */}
      {/* ------------------------------------------------------------ */}
      {activeTab === "overview" && summary && (
        <div className="space-y-6">
          {/* KPI Cards Row */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Total Invoiced</span>
                <span className="p-2 bg-blue-50 text-blue-600 rounded-lg">
                  <FileText className="w-4 h-4" />
                </span>
              </div>
              <div className="mt-2 text-2xl font-bold text-slate-900">
                ₹{summary.total_invoiced.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                Invoiced Records: <span className="font-semibold text-slate-800">{summary.total_receivables_records}</span>
              </div>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Total Received</span>
                <span className="p-2 bg-emerald-50 text-emerald-600 rounded-lg">
                  <CheckCircle2 className="w-4 h-4" />
                </span>
              </div>
              <div className="mt-2 text-2xl font-bold text-emerald-700">
                ₹{summary.total_received.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                Collection Ratio: <span className="font-semibold text-emerald-700">
                  {summary.total_invoiced > 0 ? ((summary.total_received / summary.total_invoiced) * 100).toFixed(1) : 0}%
                </span>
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
                ₹{summary.total_outstanding.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                Unpaid: <span className="font-semibold text-amber-800">{summary.unpaid_invoices}</span> | Partial: <span className="font-semibold text-amber-800">{summary.partially_paid_invoices}</span>
              </div>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Overdue / Advances</span>
                <span className="p-2 bg-rose-50 text-rose-600 rounded-lg">
                  <AlertTriangle className="w-4 h-4" />
                </span>
              </div>
              <div className="mt-2 text-2xl font-bold text-rose-700">
                ₹{summary.overdue_amount.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                Unallocated Advances: <span className="font-semibold text-emerald-700">₹{summary.unallocated_advances.toLocaleString("en-IN")}</span>
              </div>
            </div>
          </div>

          {/* Charts Row */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs">
              <h3 className="text-sm font-bold text-slate-900 mb-1">Financial Reconciliation Overview</h3>
              <p className="text-xs text-slate-500 mb-4">Total Invoiced vs Realized Collections vs Pending Dues</p>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={[
                    { name: "Invoiced", amount: summary.total_invoiced, fill: "#0284c7" },
                    { name: "Collected", amount: summary.total_received, fill: "#059669" },
                    { name: "Outstanding", amount: summary.total_outstanding, fill: "#d97706" },
                    { name: "Overdue", amount: summary.overdue_amount, fill: "#e11d48" },
                    { name: "Advances", amount: summary.unallocated_advances, fill: "#10b981" }
                  ]}>
                    <XAxis dataKey="name" fontSize={11} stroke="#64748b" />
                    <YAxis fontSize={11} stroke="#64748b" tickFormatter={(v) => `₹${(v / 1000).toFixed(0)}k`} />
                    <Tooltip formatter={(v: any) => [`₹${Number(v).toLocaleString()}`, "Amount"]} />
                    <Bar dataKey="amount" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs">
              <h3 className="text-sm font-bold text-slate-900 mb-1">Invoice Payment Status</h3>
              <p className="text-xs text-slate-500 mb-4">Breakdown of invoices across statuses</p>
              <div className="h-48">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={[
                        { name: "Fully Paid", value: summary.paid_invoices, fill: "#059669" },
                        { name: "Partially Paid", value: summary.partially_paid_invoices, fill: "#d97706" },
                        { name: "Unpaid", value: summary.unpaid_invoices, fill: "#ef4444" },
                      ]}
                      dataKey="value"
                      cx="50%"
                      cy="50%"
                      outerRadius={65}
                      innerRadius={40}
                      paddingAngle={4}
                    >
                      <Cell fill="#059669" />
                      <Cell fill="#d97706" />
                      <Cell fill="#ef4444" />
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="mt-4 space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <span className="flex items-center gap-2"><span className="w-2.5 h-2.5 rounded-full bg-emerald-600" /> Fully Paid</span>
                  <span className="font-bold text-slate-800">{summary.paid_invoices} invoices</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="flex items-center gap-2"><span className="w-2.5 h-2.5 rounded-full bg-amber-500" /> Partially Paid</span>
                  <span className="font-bold text-slate-800">{summary.partially_paid_invoices} invoices</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="flex items-center gap-2"><span className="w-2.5 h-2.5 rounded-full bg-rose-500" /> Unpaid</span>
                  <span className="font-bold text-slate-800">{summary.unpaid_invoices} invoices</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------------ */}
      {/* TAB 2: PAYMENT REGISTER */}
      {/* ------------------------------------------------------------ */}
      {activeTab === "payments" && (
        <div className="space-y-4">
          {/* Filter Bar */}
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 bg-white p-4 rounded-xl border border-slate-200/80">
            <div className="flex items-center gap-2 flex-1">
              <div className="relative flex-1 max-w-sm">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                <input
                  type="text"
                  placeholder="Search receipt #, reference, customer..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-full text-xs pl-9 pr-4 py-2 border border-slate-200 rounded-lg focus:outline-none focus:ring-1 focus:ring-emerald-500 bg-slate-50"
                />
              </div>

              <select
                value={customerFilter}
                onChange={(e) => setCustomerFilter(e.target.value === "all" ? "all" : parseInt(e.target.value))}
                className="text-xs border border-slate-200 rounded-lg px-2.5 py-2 bg-slate-50"
              >
                <option value="all">All Customers</option>
                {customers.map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>

              <select
                value={paymentMethodFilter}
                onChange={(e) => setPaymentMethodFilter(e.target.value)}
                className="text-xs border border-slate-200 rounded-lg px-2.5 py-2 bg-slate-50"
              >
                <option value="all">All Payment Methods</option>
                <option value="bank_transfer">Bank Transfer (NEFT/RTGS)</option>
                <option value="upi">UPI</option>
                <option value="cheque">Cheque</option>
                <option value="cash">Cash</option>
                <option value="other">Other</option>
              </select>
            </div>
          </div>

          {/* Payments Table */}
          <div className="bg-white rounded-xl border border-slate-200/80 shadow-xs overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 border-b border-slate-200 font-semibold text-slate-600">
                  <tr>
                    <th className="py-3 px-4">Receipt #</th>
                    <th className="py-3 px-4">Customer</th>
                    <th className="py-3 px-4">Date</th>
                    <th className="py-3 px-4 text-right">Amount Received</th>
                    <th className="py-3 px-4 text-right">Allocated</th>
                    <th className="py-3 px-4 text-right">Advance Balance</th>
                    <th className="py-3 px-4">Method / Ref</th>
                    <th className="py-3 px-4 text-center">Status</th>
                    <th className="py-3 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-700">
                  {filteredPayments.length === 0 ? (
                    <tr>
                      <td colSpan={9} className="py-8 text-center text-slate-400">
                        No customer payment records found. Click "Record Payment" to post a receipt.
                      </td>
                    </tr>
                  ) : (
                    filteredPayments.map((p) => {
                      const unalloc = Number(p.unallocated_amount);
                      return (
                        <tr key={p.id} className="hover:bg-slate-50/70 transition-colors">
                          <td className="py-3 px-4 font-mono font-bold text-emerald-800">
                            {p.receipt_number}
                          </td>
                          <td className="py-3 px-4">
                            <span className="font-semibold text-slate-900 block">{p.customer_name || `Customer #${p.customer_id}`}</span>
                            <span className="text-[11px] text-slate-400 font-mono">{p.customer_code}</span>
                          </td>
                          <td className="py-3 px-4 text-slate-600">
                            {p.payment_date ? p.payment_date.slice(0, 10) : "-"}
                          </td>
                          <td className="py-3 px-4 text-right font-bold text-slate-900">
                            ₹{Number(p.amount_received).toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                          </td>
                          <td className="py-3 px-4 text-right font-semibold text-emerald-700">
                            ₹{Number(p.allocated_amount).toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                          </td>
                          <td className="py-3 px-4 text-right font-semibold">
                            {unalloc > 0 ? (
                              <span className="inline-block px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-50 text-amber-700 border border-amber-200">
                                ₹{unalloc.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                              </span>
                            ) : (
                              <span className="text-slate-400">₹0.00</span>
                            )}
                          </td>
                          <td className="py-3 px-4">
                            <span className="capitalize font-medium block">{p.payment_method.replace("_", " ")}</span>
                            {p.transaction_reference && (
                              <span className="text-[10px] text-slate-400 font-mono">Ref: {p.transaction_reference}</span>
                            )}
                          </td>
                          <td className="py-3 px-4 text-center">
                            <span className="inline-block px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-emerald-50 text-emerald-700 border border-emerald-200">
                              {p.status}
                            </span>
                          </td>
                          <td className="py-3 px-4 text-right">
                            <div className="flex items-center justify-end gap-1.5">
                              <button
                                onClick={() => setSelectedPaymentDetails(p)}
                                title="View Receipt Details"
                                className="p-1.5 text-slate-600 hover:text-emerald-700 hover:bg-slate-100 rounded-lg"
                              >
                                <Eye className="w-4 h-4" />
                              </button>

                              <a
                                href={api.getPaymentReceiptPdfUrl(p.id)}
                                target="_blank"
                                rel="noreferrer"
                                title="Download PDF Receipt"
                                className="p-1.5 text-emerald-700 hover:bg-emerald-50 rounded-lg border border-emerald-200 inline-flex items-center"
                              >
                                <Download className="w-3.5 h-3.5" />
                              </a>

                              {isAccountantOrAdmin && unalloc > 0 && (
                                <button
                                  onClick={() => handleOpenAllocateModal(p)}
                                  title="Allocate Advance"
                                  className="px-2 py-1 text-[11px] font-bold text-amber-800 bg-amber-50 hover:bg-amber-100 rounded-lg border border-amber-200"
                                >
                                  Allocate
                                </button>
                              )}
                            </div>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------------ */}
      {/* TAB 3: OUTSTANDING INVOICES LIST */}
      {/* ------------------------------------------------------------ */}
      {activeTab === "receivables" && (
        <div className="space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 bg-white p-4 rounded-xl border border-slate-200/80">
            <div className="flex items-center gap-2 flex-1">
              <div className="relative flex-1 max-w-sm">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                <input
                  type="text"
                  placeholder="Search invoice #, customer..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-full text-xs pl-9 pr-4 py-2 border border-slate-200 rounded-lg focus:outline-none focus:ring-1 focus:ring-emerald-500 bg-slate-50"
                />
              </div>

              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="text-xs border border-slate-200 rounded-lg px-2.5 py-2 bg-slate-50"
              >
                <option value="all">All Statuses</option>
                <option value="unpaid">Unpaid</option>
                <option value="partially_paid">Partially Paid</option>
                <option value="paid">Paid</option>
              </select>

              <select
                value={customerFilter}
                onChange={(e) => setCustomerFilter(e.target.value === "all" ? "all" : parseInt(e.target.value))}
                className="text-xs border border-slate-200 rounded-lg px-2.5 py-2 bg-slate-50"
              >
                <option value="all">All Customers</option>
                {customers.map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="bg-white rounded-xl border border-slate-200/80 shadow-xs overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 border-b border-slate-200 font-semibold text-slate-600">
                  <tr>
                    <th className="py-3 px-4">Invoice #</th>
                    <th className="py-3 px-4">Customer</th>
                    <th className="py-3 px-4">Invoice Date</th>
                    <th className="py-3 px-4">Due Date</th>
                    <th className="py-3 px-4 text-right">Invoice Total</th>
                    <th className="py-3 px-4 text-right">Paid Amount</th>
                    <th className="py-3 px-4 text-right">Outstanding</th>
                    <th className="py-3 px-4 text-center">Status</th>
                    <th className="py-3 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-700">
                  {filteredReceivables.length === 0 ? (
                    <tr>
                      <td colSpan={9} className="py-8 text-center text-slate-400">
                        No outstanding customer invoices found matching criteria.
                      </td>
                    </tr>
                  ) : (
                    filteredReceivables.map((r) => {
                      const out = Number(r.outstanding_amount);
                      const isPastDue = r.due_date && new Date(r.due_date) < new Date() && out > 0;
                      return (
                        <tr key={r.id} className="hover:bg-slate-50/70 transition-colors">
                          <td className="py-3 px-4 font-mono font-bold text-slate-900">
                            {r.invoice_number}
                          </td>
                          <td className="py-3 px-4 font-semibold text-slate-900">
                            {r.customer_name}
                          </td>
                          <td className="py-3 px-4 text-slate-600">
                            {r.created_at ? r.created_at.slice(0, 10) : "-"}
                          </td>
                          <td className="py-3 px-4">
                            <span className={isPastDue ? "text-rose-600 font-bold" : "text-slate-600"}>
                              {r.due_date ? r.due_date.slice(0, 10) : "-"}
                              {isPastDue && " (Overdue)"}
                            </span>
                          </td>
                          <td className="py-3 px-4 text-right font-semibold text-slate-900">
                            ₹{Number(r.invoice_total).toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                          </td>
                          <td className="py-3 px-4 text-right font-medium text-emerald-700">
                            ₹{Number(r.paid_amount).toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                          </td>
                          <td className="py-3 px-4 text-right font-bold text-amber-900">
                            ₹{out.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                          </td>
                          <td className="py-3 px-4 text-center">
                            <span className={`inline-block px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider ${
                              r.payment_status === "paid"
                                ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                                : r.payment_status === "partially_paid"
                                ? "bg-amber-50 text-amber-700 border border-amber-200"
                                : "bg-rose-50 text-rose-700 border border-rose-200"
                            }`}>
                              {r.payment_status.replace("_", " ")}
                            </span>
                          </td>
                          <td className="py-3 px-4 text-right">
                            <div className="flex items-center justify-end gap-1.5">
                              {out > 0 && isAccountantOrAdmin && (
                                <button
                                  onClick={() => {
                                    setPayCustId(r.customer_id);
                                    setPayAmount(String(out));
                                    setPayAllocations({ [r.invoice_id]: String(out) });
                                    setShowRecordPaymentModal(true);
                                  }}
                                  className="px-2.5 py-1 text-[11px] font-bold text-white bg-emerald-600 hover:bg-emerald-700 rounded-lg shadow-xs"
                                >
                                  Collect
                                </button>
                              )}

                              {out > 0 && (
                                <button
                                  onClick={() => {
                                    setRemCustId(r.customer_id);
                                    setRemInvId(r.invoice_id);
                                    setShowReminderModal(true);
                                  }}
                                  title="Send Reminder"
                                  className="p-1.5 text-slate-500 hover:text-emerald-700 hover:bg-slate-100 rounded-lg"
                                >
                                  <Phone className="w-3.5 h-3.5" />
                                </button>
                              )}
                            </div>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------------ */}
      {/* TAB 4: RECEIVABLES AGEING REPORT */}
      {/* ------------------------------------------------------------ */}
      {activeTab === "ageing" && ageing && (
        <div className="space-y-6">
          {/* Ageing Summary Bar Cards */}
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
            <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-xs">
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">Current (Not Due)</span>
              <div className="text-lg font-bold text-emerald-700 mt-1">
                ₹{ageing.overall_summary.current.toLocaleString("en-IN")}
              </div>
            </div>

            <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-xs">
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">1–30 Days Overdue</span>
              <div className="text-lg font-bold text-amber-600 mt-1">
                ₹{ageing.overall_summary["1_30_days"].toLocaleString("en-IN")}
              </div>
            </div>

            <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-xs">
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">31–60 Days Overdue</span>
              <div className="text-lg font-bold text-amber-800 mt-1">
                ₹{ageing.overall_summary["31_60_days"].toLocaleString("en-IN")}
              </div>
            </div>

            <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-xs">
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">61–90 Days Overdue</span>
              <div className="text-lg font-bold text-rose-600 mt-1">
                ₹{ageing.overall_summary["61_90_days"].toLocaleString("en-IN")}
              </div>
            </div>

            <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-xs">
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">&gt;90 Days Overdue</span>
              <div className="text-lg font-bold text-rose-900 mt-1">
                ₹{ageing.overall_summary.above_90_days.toLocaleString("en-IN")}
              </div>
            </div>

            <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-xs bg-slate-50">
              <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider block">Total Outstanding</span>
              <div className="text-lg font-extrabold text-slate-900 mt-1">
                ₹{ageing.overall_summary.total_outstanding.toLocaleString("en-IN")}
              </div>
            </div>
          </div>

          {/* Customer-wise Ageing Matrix */}
          <div className="bg-white rounded-xl border border-slate-200/80 shadow-xs overflow-hidden">
            <div className="p-4 border-b border-slate-200 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-bold text-slate-900">Customer-Wise Accounts Receivable Ageing</h3>
                <p className="text-xs text-slate-500">Categorized by invoice due date policy</p>
              </div>
              <span className="text-xs text-slate-500">As of: <b>{ageing.as_of_date}</b></span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 border-b border-slate-200 font-semibold text-slate-600">
                  <tr>
                    <th className="py-3 px-4">Customer</th>
                    <th className="py-3 px-4">Location</th>
                    <th className="py-3 px-4 text-right text-emerald-700">Current</th>
                    <th className="py-3 px-4 text-right text-amber-600">1–30 Days</th>
                    <th className="py-3 px-4 text-right text-amber-800">31–60 Days</th>
                    <th className="py-3 px-4 text-right text-rose-600">61–90 Days</th>
                    <th className="py-3 px-4 text-right text-rose-900">&gt;90 Days</th>
                    <th className="py-3 px-4 text-right font-bold text-slate-900">Total Dues</th>
                    <th className="py-3 px-4 text-center">Overdue?</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-700">
                  {ageing.customer_ageing.length === 0 ? (
                    <tr>
                      <td colSpan={9} className="py-8 text-center text-slate-400">
                        No outstanding receivable accounts at this time.
                      </td>
                    </tr>
                  ) : (
                    ageing.customer_ageing.map((c) => (
                      <tr key={c.customer_id} className="hover:bg-slate-50/70 transition-colors">
                        <td className="py-3 px-4">
                          <span className="font-semibold text-slate-900 block">{c.customer_name}</span>
                          <span className="text-[11px] text-slate-400 font-mono">{c.customer_code}</span>
                        </td>
                        <td className="py-3 px-4 text-slate-600">
                          {c.city}, {c.state}
                        </td>
                        <td className="py-3 px-4 text-right font-medium">
                          {c.current > 0 ? `₹${c.current.toLocaleString()}` : "-"}
                        </td>
                        <td className="py-3 px-4 text-right font-medium text-amber-600">
                          {c["1_30_days"] > 0 ? `₹${c["1_30_days"].toLocaleString()}` : "-"}
                        </td>
                        <td className="py-3 px-4 text-right font-medium text-amber-800">
                          {c["31_60_days"] > 0 ? `₹${c["31_60_days"].toLocaleString()}` : "-"}
                        </td>
                        <td className="py-3 px-4 text-right font-medium text-rose-600">
                          {c["61_90_days"] > 0 ? `₹${c["61_90_days"].toLocaleString()}` : "-"}
                        </td>
                        <td className="py-3 px-4 text-right font-medium text-rose-900">
                          {c.above_90_days > 0 ? `₹${c.above_90_days.toLocaleString()}` : "-"}
                        </td>
                        <td className="py-3 px-4 text-right font-bold text-slate-900">
                          ₹{c.total_outstanding.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                        </td>
                        <td className="py-3 px-4 text-center">
                          {c.is_overdue ? (
                            <span className="inline-block px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-50 text-rose-700 border border-rose-200">
                              OVERDUE
                            </span>
                          ) : (
                            <span className="inline-block px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                              NORMAL
                            </span>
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
      {/* TAB 5: CUSTOMER ACCOUNT LEDGER */}
      {/* ------------------------------------------------------------ */}
      {activeTab === "ledger" && (
        <div className="space-y-4">
          {/* Customer Selector & Reconciliation Bar */}
          <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs flex flex-col md:flex-row md:items-center md:justify-between gap-4">
            <div className="flex items-center gap-3">
              <label className="text-xs font-bold text-slate-700 uppercase tracking-wider">Select Account:</label>
              <select
                value={selectedLedgerCustomerId}
                onChange={(e) => setSelectedLedgerCustomerId(parseInt(e.target.value))}
                className="text-xs font-semibold border border-slate-300 rounded-xl px-3 py-2 bg-slate-50 focus:outline-none focus:ring-1 focus:ring-emerald-500"
              >
                {customers.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} ({c.code}) - {c.city}
                  </option>
                ))}
              </select>
            </div>

            {customerLedger && (
              <div className="flex items-center gap-4 text-xs flex-wrap">
                <div>
                  <span className="text-slate-400 block text-[10px] uppercase font-bold">Total Invoiced (Debits)</span>
                  <span className="font-bold text-slate-900">₹{customerLedger.summary.total_debit.toLocaleString("en-IN", { minimumFractionDigits: 2 })}</span>
                </div>
                <div>
                  <span className="text-slate-400 block text-[10px] uppercase font-bold">Total Received (Credits)</span>
                  <span className="font-bold text-emerald-700">₹{customerLedger.summary.total_credit.toLocaleString("en-IN", { minimumFractionDigits: 2 })}</span>
                </div>
                <div>
                  <span className="text-slate-400 block text-[10px] uppercase font-bold">Closing Balance Due</span>
                  <span className="font-extrabold text-amber-900">₹{customerLedger.summary.closing_balance.toLocaleString("en-IN", { minimumFractionDigits: 2 })}</span>
                </div>
                <div className="pl-3 border-l border-slate-200">
                  {customerLedger.summary.is_reconciled ? (
                    <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                      <Check className="w-3.5 h-3.5" /> 100% Reconciled
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold bg-amber-50 text-amber-700 border border-amber-200">
                      <AlertTriangle className="w-3.5 h-3.5" /> Variance Detected
                    </span>
                  )}
                </div>
              </div>
            )}
          </div>

          {/* Ledger Table */}
          <div className="bg-white rounded-xl border border-slate-200/80 shadow-xs overflow-hidden">
            <div className="p-4 border-b border-slate-200 bg-slate-50 flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900">
                General Ledger Statement — {customerLedger?.customer.name}
              </h3>
              <span className="text-xs text-slate-500 font-mono">
                GSTIN: {customerLedger?.customer.gstin || "N/A"}
              </span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-100/70 border-b border-slate-200 font-semibold text-slate-600">
                  <tr>
                    <th className="py-3 px-4">Date & Time</th>
                    <th className="py-3 px-4">Entry Type</th>
                    <th className="py-3 px-4">Reference #</th>
                    <th className="py-3 px-4">Description</th>
                    <th className="py-3 px-4 text-right text-blue-700">Debit (Invoice ₹)</th>
                    <th className="py-3 px-4 text-right text-emerald-700">Credit (Payment ₹)</th>
                    <th className="py-3 px-4 text-right font-bold text-slate-900">Running Balance (₹)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-700">
                  {ledgerLoading ? (
                    <tr>
                      <td colSpan={7} className="py-8 text-center text-slate-400">
                        Loading chronological customer ledger...
                      </td>
                    </tr>
                  ) : !customerLedger || customerLedger.entries.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="py-8 text-center text-slate-400">
                        No transactions recorded for this customer account yet.
                      </td>
                    </tr>
                  ) : (
                    customerLedger.entries.map((ent, idx) => (
                      <tr key={idx} className="hover:bg-slate-50/70 transition-colors">
                        <td className="py-3 px-4 text-slate-600 font-mono">{ent.date}</td>
                        <td className="py-3 px-4">
                          <span className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-bold ${
                            ent.entry_type === "INVOICE"
                              ? "bg-blue-50 text-blue-700 border border-blue-200"
                              : "bg-emerald-50 text-emerald-700 border border-emerald-200"
                          }`}>
                            {ent.entry_type}
                          </span>
                        </td>
                        <td className="py-3 px-4 font-mono font-bold text-slate-900">{ent.reference}</td>
                        <td className="py-3 px-4 text-slate-600">{ent.description}</td>
                        <td className="py-3 px-4 text-right font-medium text-blue-700">
                          {ent.debit > 0 ? `₹${ent.debit.toLocaleString("en-IN", { minimumFractionDigits: 2 })}` : "-"}
                        </td>
                        <td className="py-3 px-4 text-right font-medium text-emerald-700">
                          {ent.credit > 0 ? `₹${ent.credit.toLocaleString("en-IN", { minimumFractionDigits: 2 })}` : "-"}
                        </td>
                        <td className="py-3 px-4 text-right font-extrabold text-slate-900">
                          ₹{ent.running_balance.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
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
      {/* TAB 6: PAYMENT REMINDERS HISTORY */}
      {/* ------------------------------------------------------------ */}
      {activeTab === "reminders" && (
        <div className="space-y-4">
          <div className="bg-white rounded-xl border border-slate-200/80 shadow-xs overflow-hidden">
            <div className="p-4 border-b border-slate-200 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-bold text-slate-900">Payment Follow-Up & Reminder History</h3>
                <p className="text-xs text-slate-500">Track phone calls, emails, WhatsApp messages and in-person collection visits</p>
              </div>
              <button
                onClick={() => {
                  setRemCustId("");
                  setRemInvId("");
                  setRemNotes("");
                  setShowReminderModal(true);
                }}
                className="px-3 py-1.5 text-xs font-semibold text-white bg-emerald-600 hover:bg-emerald-700 rounded-lg shadow-xs"
              >
                + Log Follow-Up
              </button>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 border-b border-slate-200 font-semibold text-slate-600">
                  <tr>
                    <th className="py-3 px-4">Date</th>
                    <th className="py-3 px-4">Customer</th>
                    <th className="py-3 px-4">Invoice #</th>
                    <th className="py-3 px-4">Channel</th>
                    <th className="py-3 px-4">Contact Person</th>
                    <th className="py-3 px-4">Promised Payment Date</th>
                    <th className="py-3 px-4">Response Status</th>
                    <th className="py-3 px-4">Notes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-700">
                  {reminders.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="py-8 text-center text-slate-400">
                        No payment reminders logged yet.
                      </td>
                    </tr>
                  ) : (
                    reminders.map((rem) => (
                      <tr key={rem.id} className="hover:bg-slate-50/70 transition-colors">
                        <td className="py-3 px-4 text-slate-600 font-mono">
                          {rem.reminder_date ? rem.reminder_date.slice(0, 10) : "-"}
                        </td>
                        <td className="py-3 px-4 font-semibold text-slate-900">
                          {rem.customer_name}
                        </td>
                        <td className="py-3 px-4 font-mono font-medium text-slate-700">
                          {rem.invoice_number || "All Pending"}
                        </td>
                        <td className="py-3 px-4 capitalize">
                          <span className="inline-flex items-center gap-1.5">
                            {rem.reminder_channel === "phone" && <Phone className="w-3.5 h-3.5 text-blue-600" />}
                            {rem.reminder_channel === "email" && <Mail className="w-3.5 h-3.5 text-amber-600" />}
                            {rem.reminder_channel === "whatsapp" && <MessageSquare className="w-3.5 h-3.5 text-emerald-600" />}
                            {rem.reminder_channel === "in_person" && <UserCheck className="w-3.5 h-3.5 text-purple-600" />}
                            {rem.reminder_channel.replace("_", " ")}
                          </span>
                        </td>
                        <td className="py-3 px-4">
                          <span className="block font-medium">{rem.contact_person || "-"}</span>
                          <span className="text-[11px] text-slate-400">{rem.contact_phone_or_email}</span>
                        </td>
                        <td className="py-3 px-4 text-emerald-700 font-medium">
                          {rem.promised_payment_date ? rem.promised_payment_date.slice(0, 10) : "-"}
                        </td>
                        <td className="py-3 px-4">
                          <span className="inline-block px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-slate-100 text-slate-700 border border-slate-200">
                            {rem.response_status.replace("_", " ")}
                          </span>
                        </td>
                        <td className="py-3 px-4 text-slate-600 max-w-xs truncate">
                          {rem.notes || "-"}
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
      {/* MODAL 1: RECORD CUSTOMER PAYMENT */}
      {/* ------------------------------------------------------------ */}
      {showRecordPaymentModal && (
        <div className="modal-overlay">
          <div className="modal-dialog wide">
            <div className="modal-header">
              <div>
                <h3>Record Customer Money Receipt</h3>
                <p>Post customer payment with real-time multi-invoice allocation and receipt PDF generation</p>
              </div>
              <button className="btn-close-modal" onClick={() => setShowRecordPaymentModal(false)}>
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleRecordPayment} className="space-y-4">
              <div className="form-grid">
                <div className="form-group">
                  <label>Customer *</label>
                  <select
                    value={payCustId}
                    onChange={(e) => handlePaymentCustomerChange(parseInt(e.target.value))}
                    required
                  >
                    <option value="">Select Customer...</option>
                    {customers.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name} ({c.code}) - {c.city}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="form-group">
                  <label>Payment Date *</label>
                  <input
                    type="date"
                    value={payDate}
                    onChange={(e) => setPayDate(e.target.value)}
                    required
                  />
                </div>

                <div className="form-group">
                  <label>Amount Received (₹) *</label>
                  <input
                    type="number"
                    step="0.01"
                    min="1"
                    placeholder="e.g. 4000.00"
                    value={payAmount}
                    onChange={(e) => setPayAmount(e.target.value)}
                    required
                  />
                </div>

                <div className="form-group">
                  <label>Payment Method *</label>
                  <select
                    value={payMethod}
                    onChange={(e) => setPayMethod(e.target.value)}
                    required
                  >
                    <option value="bank_transfer">Bank Transfer (NEFT/RTGS/IMPS)</option>
                    <option value="upi">UPI (GPay / PhonePe / Paytm)</option>
                    <option value="cheque">Bank Cheque / DD</option>
                    <option value="cash">Cash Collection</option>
                    <option value="other">Other Mode</option>
                  </select>
                </div>

                <div className="form-group">
                  <label>Transaction Reference / UTR #</label>
                  <input
                    type="text"
                    placeholder="e.g. UTR39820019482 or Cheque No"
                    value={payRef}
                    onChange={(e) => setPayRef(e.target.value)}
                  />
                </div>

                <div className="form-group">
                  <label>Deposit Bank Details</label>
                  <input
                    type="text"
                    placeholder="e.g. State Bank of India | A/C: 39820019482"
                    value={payBank}
                    onChange={(e) => setPayBank(e.target.value)}
                  />
                </div>

                <div className="form-group full">
                  <label>Payment Notes & Remarks</label>
                  <input
                    type="text"
                    placeholder="e.g. Partial advance for weekly delivery"
                    value={payNotes}
                    onChange={(e) => setPayNotes(e.target.value)}
                  />
                </div>
              </div>

              {/* Dynamic Invoice Allocation Table */}
              {payCustId && (
                <div className="border border-slate-200 rounded-xl p-4 bg-slate-50 space-y-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <h4 className="text-xs font-bold text-slate-900 uppercase">Allocate Payment Towards Outstanding Invoices</h4>
                      <p className="text-[11px] text-slate-500">Unallocated funds will automatically remain as Customer Advance</p>
                    </div>
                  </div>

                  {custPendingInvoices.length === 0 ? (
                    <div className="text-xs text-slate-500 italic p-2 bg-white rounded-lg border border-slate-200">
                      No unpaid invoices for this customer. Entire payment amount will be recorded as Unallocated Advance.
                    </div>
                  ) : (
                    <div className="overflow-x-auto bg-white rounded-lg border border-slate-200">
                      <table className="w-full text-left text-xs">
                        <thead className="bg-slate-100 font-semibold text-slate-600">
                          <tr>
                            <th className="py-2 px-3">Invoice #</th>
                            <th className="py-2 px-3">Date</th>
                            <th className="py-2 px-3 text-right">Invoice Total</th>
                            <th className="py-2 px-3 text-right text-amber-800">Outstanding</th>
                            <th className="py-2 px-3 text-right w-40">Allocate (₹)</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {custPendingInvoices.map((inv) => (
                            <tr key={inv.invoice_id}>
                              <td className="py-2 px-3 font-mono font-bold">{inv.invoice_number}</td>
                              <td className="py-2 px-3 text-slate-500">{inv.invoice_date}</td>
                              <td className="py-2 px-3 text-right font-medium">₹{Number(inv.invoice_total).toLocaleString()}</td>
                              <td className="py-2 px-3 text-right font-bold text-amber-800">₹{Number(inv.outstanding_amount).toLocaleString()}</td>
                              <td className="py-2 px-3 text-right">
                                <input
                                  type="number"
                                  step="0.01"
                                  max={inv.outstanding_amount}
                                  placeholder="0.00"
                                  value={payAllocations[inv.invoice_id] || ""}
                                  onChange={(e) => setPayAllocations({ ...payAllocations, [inv.invoice_id]: e.target.value })}
                                  className="w-32 text-right text-xs p-1 border border-slate-300 rounded focus:ring-1 focus:ring-emerald-500"
                                />
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              )}

              <div className="modal-footer">
                <button type="button" className="btn-secondary" onClick={() => setShowRecordPaymentModal(false)}>
                  Cancel
                </button>
                <button type="submit" disabled={loading} className="btn-primary">
                  {loading ? "Recording..." : "Post Payment & Generate Receipt"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------------ */}
      {/* MODAL 2: PAYMENT DETAILS & RECEIPT PREVIEW */}
      {/* ------------------------------------------------------------ */}
      {selectedPaymentDetails && (
        <div className="modal-overlay">
          <div className="modal-dialog wide">
            <div className="modal-header">
              <div>
                <h3>Money Receipt — {selectedPaymentDetails.receipt_number}</h3>
                <p>Payment recorded on {selectedPaymentDetails.payment_date?.slice(0, 10)}</p>
              </div>
              <button className="btn-close-modal" onClick={() => setSelectedPaymentDetails(null)}>
                <X size={18} />
              </button>
            </div>

            <div className="space-y-4">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 bg-slate-50 p-4 rounded-xl border border-slate-200">
                <div>
                  <span className="text-[10px] font-bold text-slate-400 uppercase">Customer</span>
                  <div className="font-bold text-slate-900 text-xs mt-0.5">{selectedPaymentDetails.customer_name}</div>
                </div>
                <div>
                  <span className="text-[10px] font-bold text-slate-400 uppercase">Amount Received</span>
                  <div className="font-extrabold text-emerald-700 text-sm mt-0.5">₹{Number(selectedPaymentDetails.amount_received).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</div>
                </div>
                <div>
                  <span className="text-[10px] font-bold text-slate-400 uppercase">Allocated</span>
                  <div className="font-bold text-slate-800 text-xs mt-0.5">₹{Number(selectedPaymentDetails.allocated_amount).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</div>
                </div>
                <div>
                  <span className="text-[10px] font-bold text-slate-400 uppercase">Unallocated Advance</span>
                  <div className="font-bold text-amber-700 text-xs mt-0.5">₹{Number(selectedPaymentDetails.unallocated_amount).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</div>
                </div>
              </div>

              <div>
                <h4 className="text-xs font-bold text-slate-900 uppercase mb-2">Allocated Invoices</h4>
                <div className="overflow-x-auto border border-slate-200 rounded-xl">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-50 border-b border-slate-200 font-semibold text-slate-600">
                      <tr>
                        <th className="py-2.5 px-3">Invoice #</th>
                        <th className="py-2.5 px-3">Allocation Date</th>
                        <th className="py-2.5 px-3 text-right">Allocated Amount</th>
                        <th className="py-2.5 px-3">Notes</th>
                        {isAccountantOrAdmin && <th className="py-2.5 px-3 text-right">Reverse</th>}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {selectedPaymentDetails.allocations.length === 0 ? (
                        <tr>
                          <td colSpan={5} className="py-4 text-center text-slate-400">
                            Entire amount held as Unallocated Customer Advance.
                          </td>
                        </tr>
                      ) : (
                        selectedPaymentDetails.allocations.map((a) => (
                          <tr key={a.id}>
                            <td className="py-2.5 px-3 font-mono font-bold text-slate-900">{a.invoice_number || `#${a.invoice_id}`}</td>
                            <td className="py-2.5 px-3 text-slate-600">{a.allocation_date?.slice(0, 10)}</td>
                            <td className="py-2.5 px-3 text-right font-bold text-emerald-700">₹{Number(a.allocated_amount).toLocaleString()}</td>
                            <td className="py-2.5 px-3 text-slate-500">{a.notes || "-"}</td>
                            {isAccountantOrAdmin && (
                              <td className="py-2.5 px-3 text-right">
                                <button
                                  onClick={() => handleReverseAllocation(selectedPaymentDetails.id, a.id, a.allocated_amount)}
                                  className="text-rose-600 hover:text-rose-800 text-[11px] font-bold"
                                >
                                  Reverse
                                </button>
                              </td>
                            )}
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="flex items-center justify-between pt-3 border-t border-slate-200">
                <a
                  href={api.getPaymentReceiptPdfUrl(selectedPaymentDetails.id)}
                  target="_blank"
                  rel="noreferrer"
                  className="btn-primary"
                >
                  <Download size={14} /> Download Official PDF Receipt
                </a>
                <button className="btn-secondary" onClick={() => setSelectedPaymentDetails(null)}>
                  Close
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------------ */}
      {/* MODAL 3: ALLOCATE CUSTOMER ADVANCE */}
      {/* ------------------------------------------------------------ */}
      {showAllocateModal && allocatingPayment && (
        <div className="modal-overlay">
          <div className="modal-dialog">
            <div className="modal-header">
              <div>
                <h3>Allocate Customer Advance</h3>
                <p>Apply available unallocated funds (₹{Number(allocatingPayment.unallocated_amount).toLocaleString()}) to pending invoices</p>
              </div>
              <button className="btn-close-modal" onClick={() => setShowAllocateModal(false)}>
                <X size={18} />
              </button>
            </div>

            <div className="space-y-4">
              <div className="overflow-x-auto border border-slate-200 rounded-xl">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 font-semibold text-slate-600">
                    <tr>
                      <th className="py-2 px-3">Invoice #</th>
                      <th className="py-2 px-3 text-right">Outstanding</th>
                      <th className="py-2 px-3 text-right w-36">Allocate (₹)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {custPendingInvoices.length === 0 ? (
                      <tr>
                        <td colSpan={3} className="py-4 text-center text-slate-400">
                          No outstanding invoices available for this customer.
                        </td>
                      </tr>
                    ) : (
                      custPendingInvoices.map((inv) => (
                        <tr key={inv.invoice_id}>
                          <td className="py-2.5 px-3 font-mono font-bold">{inv.invoice_number}</td>
                          <td className="py-2.5 px-3 text-right font-bold text-amber-800">₹{Number(inv.outstanding_amount).toLocaleString()}</td>
                          <td className="py-2.5 px-3 text-right">
                            <input
                              type="number"
                              step="0.01"
                              max={Math.min(Number(inv.outstanding_amount), Number(allocatingPayment.unallocated_amount))}
                              placeholder="0.00"
                              value={advanceAllocations[inv.invoice_id] || ""}
                              onChange={(e) => setAdvanceAllocations({ ...advanceAllocations, [inv.invoice_id]: e.target.value })}
                              className="w-32 text-right text-xs p-1 border border-slate-300 rounded focus:ring-1 focus:ring-emerald-500"
                            />
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>

              <div className="modal-footer">
                <button className="btn-secondary" onClick={() => setShowAllocateModal(false)}>
                  Cancel
                </button>
                <button className="btn-primary" onClick={handleSaveAllocation} disabled={loading || custPendingInvoices.length === 0}>
                  Confirm Allocation
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------------ */}
      {/* MODAL 4: RECORD PAYMENT REMINDER */}
      {/* ------------------------------------------------------------ */}
      {showReminderModal && (
        <div className="modal-overlay">
          <div className="modal-dialog">
            <div className="modal-header">
              <div>
                <h3>Record Follow-Up Payment Reminder</h3>
                <p>Log customer collection interactions, promised dates, and channel notes</p>
              </div>
              <button className="btn-close-modal" onClick={() => setShowReminderModal(false)}>
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleRecordReminder} className="space-y-4">
              <div className="form-group">
                <label>Customer *</label>
                <select
                  value={remCustId}
                  onChange={(e) => setRemCustId(parseInt(e.target.value))}
                  required
                >
                  <option value="">Select Customer...</option>
                  {customers.map((c) => (
                    <option key={c.id} value={c.id}>{c.name} ({c.code})</option>
                  ))}
                </select>
              </div>

              <div className="form-grid">
                <div className="form-group">
                  <label>Channel *</label>
                  <select
                    value={remChannel}
                    onChange={(e) => setRemChannel(e.target.value)}
                    required
                  >
                    <option value="phone">Phone Call</option>
                    <option value="whatsapp">WhatsApp Message</option>
                    <option value="email">Email</option>
                    <option value="in_person">In-Person Visit</option>
                  </select>
                </div>

                <div className="form-group">
                  <label>Response Status *</label>
                  <select
                    value={remResponseStatus}
                    onChange={(e) => setRemResponseStatus(e.target.value)}
                    required
                  >
                    <option value="promised_payment">Promised Payment</option>
                    <option value="follow_up_needed">Follow-Up Needed</option>
                    <option value="disputed">Invoice Disputed</option>
                    <option value="no_response">No Response / Unreachable</option>
                    <option value="resolved">Resolved / Settled</option>
                  </select>
                </div>

                <div className="form-group">
                  <label>Contact Person</label>
                  <input
                    type="text"
                    placeholder="e.g. K. Ramasamy"
                    value={remContactPerson}
                    onChange={(e) => setRemContactPerson(e.target.value)}
                  />
                </div>

                <div className="form-group">
                  <label>Promised Payment Date</label>
                  <input
                    type="date"
                    value={remPromisedDate}
                    onChange={(e) => setRemPromisedDate(e.target.value)}
                  />
                </div>
              </div>

              <div className="form-group">
                <label>Follow-Up Notes *</label>
                <textarea
                  rows={3}
                  placeholder="e.g. Spoke with account manager. Promised NEFT payment by Friday."
                  value={remNotes}
                  onChange={(e) => setRemNotes(e.target.value)}
                  required
                />
              </div>

              <div className="modal-footer">
                <button type="button" className="btn-secondary" onClick={() => setShowReminderModal(false)}>
                  Cancel
                </button>
                <button type="submit" disabled={loading} className="btn-primary">
                  Save Follow-Up
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
