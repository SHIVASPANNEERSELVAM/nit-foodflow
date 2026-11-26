import React, { useState, useEffect, useCallback } from "react";
import {
  BarChart3,
  FileSpreadsheet,
  FileText,
  Download,
  Calendar,
  Search,
  AlertTriangle,
  CheckCircle2,
  ShieldAlert,
  TrendingUp,
  Package,
  Factory,
  ShoppingCart,
  ShoppingBag,
  CreditCard,
  DollarSign,
  History,
  RefreshCw,
  ChevronLeft,
  ChevronRight,
  Info,
  Layers,
} from "lucide-react";
import {
  BarChart,
  Bar,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  CartesianGrid,
} from "recharts";
import { api } from "./api";
import { UserProfile } from "./types";

export type ReportViewKey =
  | "dashboard"
  | "gst_reports"
  | "outward_supply"
  | "input_tax"
  | "sales_register"
  | "purchase_register"
  | "stock_summary"
  | "stock_ledger"
  | "stock_valuation"
  | "production_reports"
  | "receivables_reports"
  | "financial_summary"
  | "audit_reports"
  | "export_center";

interface ReportsWorkspaceProps {
  currentUser: UserProfile;
  initialView?: ReportViewKey;
  showToast: (msg: string, type?: "success" | "error") => void;
}

const DATE_PRESETS = [
  { value: "", label: "All Time" },
  { value: "today", label: "Today" },
  { value: "yesterday", label: "Yesterday" },
  { value: "this_week", label: "This Week" },
  { value: "this_month", label: "This Month" },
  { value: "previous_month", label: "Previous Month" },
  { value: "this_financial_year", label: "This Financial Year" },
  { value: "previous_financial_year", label: "Previous Financial Year" },
  { value: "custom", label: "Custom Date Range" },
];

const CHART_COLORS = ["#0f766e", "#14b8a6", "#0284c7", "#f59e0b", "#64748b", "#ef4444"];

const fmtINR = (val: number | string | undefined | null) => {
  const num = Number(val || 0);
  return `₹${num.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
};

const fmtNum = (val: number | string | undefined | null, dec = 2) => {
  const num = Number(val || 0);
  return num.toLocaleString("en-IN", { minimumFractionDigits: dec, maximumFractionDigits: dec });
};

export const ReportsWorkspace: React.FC<ReportsWorkspaceProps> = ({
  currentUser,
  initialView = "dashboard",
  showToast,
}) => {
  const role = currentUser.role;
  const [activeView, setActiveView] = useState<ReportViewKey>(initialView);
  const [datePreset, setDatePreset] = useState<string>("");
  const [startDate, setStartDate] = useState<string>("");
  const [endDate, setEndDate] = useState<string>("");
  const [search, setSearch] = useState<string>("");
  const [page, setPage] = useState<number>(1);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<string | null>(null);

  // Report state payloads
  const [dashboardData, setDashboardData] = useState<any>(null);
  const [gstOutward, setGstOutward] = useState<any>(null);
  const [gstInward, setGstInward] = useState<any>(null);
  const [gstReconcile, setGstReconcile] = useState<any>(null);
  const [salesReg, setSalesReg] = useState<any>(null);
  const [salesSum, setSalesSum] = useState<any>(null);
  const [purchaseReg, setPurchaseReg] = useState<any>(null);
  const [purchaseSum, setPurchaseSum] = useState<any>(null);
  const [invSummary, setInvSummary] = useState<any>(null);
  const [invReconcile, setInvReconcile] = useState<any>(null);
  const [invLedger, setInvLedger] = useState<any>(null);
  const [invValuation, setInvValuation] = useState<any>(null);
  const [invMovement, setInvMovement] = useState<any>(null);
  const [prodData, setProdData] = useState<any>(null);
  const [recSummary, setRecSummary] = useState<any>(null);
  const [recAgeing, setRecAgeing] = useState<any>(null);
  const [recCollections, setRecCollections] = useState<any>(null);
  const [finSummary, setFinSummary] = useState<any>(null);
  const [auditData, setAuditData] = useState<any>(null);

  useEffect(() => {
    setActiveView(initialView);
    setPage(1);
  }, [initialView]);

  const canView = (view: ReportViewKey): boolean => {
    if (role === "owner") return true;
    if (role === "admin") return view !== "audit_reports";
    if (role === "accountant") return view !== "production_reports";
    if (role === "salesman") return ["sales_register", "receivables_reports", "export_center"].includes(view);
    if (role === "production") return ["stock_summary", "stock_ledger", "stock_valuation", "production_reports", "export_center"].includes(view);
    return false;
  };

  useEffect(() => {
    if (!canView(activeView)) {
      if (role === "salesman") setActiveView("sales_register");
      else if (role === "production") setActiveView("production_reports");
    }
  }, [role, activeView]);

  const buildParams = useCallback(() => {
    const p: Record<string, any> = { page, page_size: 25 };
    if (datePreset && datePreset !== "custom") p.date_preset = datePreset;
    if (datePreset === "custom" || (!datePreset && (startDate || endDate))) {
      if (startDate) p.start_date = startDate;
      if (endDate) p.end_date = endDate;
    }
    if (search.trim()) p.search = search.trim();
    return p;
  }, [datePreset, startDate, endDate, search, page]);

  const loadViewData = useCallback(async () => {
    if (!canView(activeView) || activeView === "export_center") return;
    setLoading(true);
    setError(null);
    const params = buildParams();
    try {
      if (activeView === "dashboard") {
        setDashboardData(await api.getReportsDashboard(params));
      } else if (activeView === "gst_reports") {
        const [outw, rec] = await Promise.all([
          api.getGstOutwardReport(params),
          api.getGstReconciliation(params),
        ]);
        setGstOutward(outw);
        setGstReconcile(rec);
      } else if (activeView === "outward_supply") {
        setGstOutward(await api.getGstOutwardReport(params));
      } else if (activeView === "input_tax") {
        setGstInward(await api.getGstInwardReport(params));
      } else if (activeView === "sales_register") {
        const [reg, sum] = await Promise.all([
          api.getSalesRegisterReport(params),
          api.getSalesSummaryReport(params),
        ]);
        setSalesReg(reg);
        setSalesSum(sum);
      } else if (activeView === "purchase_register") {
        const [reg, sum] = await Promise.all([
          api.getPurchaseRegisterReport(params),
          api.getPurchaseSummaryReport(params),
        ]);
        setPurchaseReg(reg);
        setPurchaseSum(sum);
      } else if (activeView === "stock_summary") {
        const [sum, rec, mov] = await Promise.all([
          api.getInventorySummaryReport(params),
          api.getInventoryReconciliationReport(),
          api.getInventoryMovementReport(params),
        ]);
        setInvSummary(sum);
        setInvReconcile(rec);
        setInvMovement(mov);
      } else if (activeView === "stock_ledger") {
        setInvLedger(await api.getInventoryLedgerReport(params));
      } else if (activeView === "stock_valuation") {
        setInvValuation(await api.getInventoryValuationReport());
      } else if (activeView === "production_reports") {
        setProdData(await api.getProductionSummaryReport(params));
      } else if (activeView === "receivables_reports") {
        const [sum, age, col] = await Promise.all([
          api.getReceivablesSummary(),
          api.getReceivablesAgeing(),
          api.getReceivablesCollectionsReport(params),
        ]);
        setRecSummary(sum);
        setRecAgeing(age);
        setRecCollections(col);
      } else if (activeView === "financial_summary") {
        setFinSummary(await api.getFinancialSummaryReport(params));
      } else if (activeView === "audit_reports") {
        setAuditData(await api.getAuditReport(params));
      }
    } catch (err: any) {
      const msg = err?.response?.data?.detail || "Failed to load report data.";
      setError(msg);
      showToast(msg, "error");
    } finally {
      setLoading(false);
    }
  }, [activeView, buildParams, role]);

  useEffect(() => {
    loadViewData();
  }, [loadViewData]);

  const handleExport = async (reportName: string, format: "csv" | "xlsx" | "pdf") => {
    setExporting(`${reportName}-${format}`);
    try {
      await api.downloadReportExport(reportName, format, buildParams());
      showToast(`Exported ${reportName}.${format}`, "success");
    } catch (err: any) {
      showToast(err?.response?.data?.detail || `Export failed for ${reportName}`, "error");
    } finally {
      setExporting(null);
    }
  };

  const viewExportMapping: Partial<Record<ReportViewKey, string>> = {
    gst_reports: "gst_reconciliation",
    outward_supply: "gst_outward",
    input_tax: "gst_inward",
    sales_register: "sales_register",
    purchase_register: "purchase_register",
    stock_summary: "inventory_summary",
    stock_ledger: "inventory_ledger",
    stock_valuation: "inventory_valuation",
    production_reports: "production_summary",
    receivables_reports: "receivables_ageing",
    financial_summary: "financial_summary",
    audit_reports: "audit_logs",
  };

  const tabs: { key: ReportViewKey; label: string; icon: React.ComponentType<any> }[] = [
    { key: "dashboard", label: "Reporting Dashboard", icon: BarChart3 },
    { key: "gst_reports", label: "GST Reports", icon: Layers },
    { key: "outward_supply", label: "Outward Supply", icon: FileText },
    { key: "input_tax", label: "Input Tax", icon: FileSpreadsheet },
    { key: "sales_register", label: "Sales Register", icon: ShoppingCart },
    { key: "purchase_register", label: "Purchase Register", icon: ShoppingBag },
    { key: "stock_summary", label: "Stock Summary", icon: Package },
    { key: "stock_ledger", label: "Stock Ledger", icon: History },
    { key: "stock_valuation", label: "Stock Valuation", icon: TrendingUp },
    { key: "production_reports", label: "Production", icon: Factory },
    { key: "receivables_reports", label: "Receivables", icon: CreditCard },
    { key: "financial_summary", label: "Financial Summary", icon: DollarSign },
    { key: "audit_reports", label: "Audit Reports", icon: ShieldAlert },
    { key: "export_center", label: "Export Center", icon: Download },
  ].filter((t) => canView(t.key as ReportViewKey)) as any;

  const currentExportName = viewExportMapping[activeView];

  const renderExportButtons = (reportName?: string) => {
    if (!reportName) return null;
    return (
      <div className="flex items-center gap-1.5">
        {(["csv", "xlsx", "pdf"] as const).map((fmt) => (
          <button
            key={fmt}
            onClick={() => handleExport(reportName, fmt)}
            disabled={exporting === `${reportName}-${fmt}`}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-semibold rounded-lg border border-slate-200 bg-white text-slate-700 hover:bg-emerald-50 hover:text-emerald-800 hover:border-emerald-300 transition-colors disabled:opacity-50"
          >
            <Download size={12} />
            {exporting === `${reportName}-${fmt}` ? "..." : fmt.toUpperCase()}
          </button>
        ))}
      </div>
    );
  };

  const renderPagination = (data: any) => {
    if (!data || !data.total_pages || data.total_pages <= 1) return null;
    return (
      <div className="flex items-center justify-between px-4 py-3 border-t border-slate-200 bg-slate-50 text-xs text-slate-600">
        <span>
          Showing page <strong>{data.page}</strong> of <strong>{data.total_pages}</strong> ({data.total_count} records)
        </span>
        <div className="flex items-center gap-1.5">
          <button
            disabled={page <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            className="p-1.5 rounded border border-slate-200 bg-white disabled:opacity-40 hover:bg-slate-100"
          >
            <ChevronLeft size={14} />
          </button>
          <button
            disabled={page >= data.total_pages}
            onClick={() => setPage((p) => p + 1)}
            className="p-1.5 rounded border border-slate-200 bg-white disabled:opacity-40 hover:bg-slate-100"
          >
            <ChevronRight size={14} />
          </button>
        </div>
      </div>
    );
  };

  return (
    <div className="space-y-4">
      {/* Header & Global Filter Bar */}
      <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-xs space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-bold text-slate-900 flex items-center gap-2">
              <BarChart3 size={20} className="text-emerald-700" />
              Enterprise Reports & Analytics Center
            </h2>
            <p className="text-xs text-slate-500">
              Traceable GST, Sales, Purchase, Inventory, Production, Receivables, Financial & Audit Reports
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {renderExportButtons(currentExportName)}
            <button
              onClick={loadViewData}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg bg-emerald-700 text-white hover:bg-emerald-800 transition-colors"
            >
              <RefreshCw size={13} className={loading ? "animate-spin" : ""} />
              Refresh
            </button>
          </div>
        </div>

        {/* Date Preset & Search Filters */}
        <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-100">
          <div className="flex items-center gap-1.5 text-xs text-slate-600 font-medium">
            <Calendar size={14} className="text-emerald-700" />
            <span>Period:</span>
          </div>
          <select
            value={datePreset}
            onChange={(e) => {
              setDatePreset(e.target.value);
              setPage(1);
            }}
            className="text-xs border border-slate-200 rounded-lg px-2.5 py-1.5 bg-slate-50 text-slate-700 focus:outline-none focus:border-emerald-500"
          >
            {DATE_PRESETS.map((p) => (
              <option key={p.value} value={p.value}>
                {p.label}
              </option>
            ))}
          </select>

          {datePreset === "custom" && (
            <>
              <input
                type="date"
                value={startDate}
                onChange={(e) => {
                  setStartDate(e.target.value);
                  setPage(1);
                }}
                className="text-xs border border-slate-200 rounded-lg px-2 py-1.5 bg-white"
              />
              <span className="text-xs text-slate-400">to</span>
              <input
                type="date"
                value={endDate}
                onChange={(e) => {
                  setEndDate(e.target.value);
                  setPage(1);
                }}
                className="text-xs border border-slate-200 rounded-lg px-2 py-1.5 bg-white"
              />
            </>
          )}

          {["sales_register", "purchase_register"].includes(activeView) && (
            <div className="relative ml-auto min-w-[220px]">
              <Search size={13} className="absolute left-2.5 top-2 text-slate-400" />
              <input
                type="text"
                placeholder="Search invoice, customer, item..."
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                className="w-full pl-8 pr-3 py-1.5 text-xs border border-slate-200 rounded-lg bg-slate-50 focus:bg-white focus:outline-none focus:border-emerald-500"
              />
            </div>
          )}
        </div>
      </div>

      {/* Sub-navigation Pills */}
      <div className="flex items-center gap-1.5 overflow-x-auto pb-1">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          const isActive = activeView === tab.key;
          return (
            <button
              key={tab.key}
              onClick={() => {
                setActiveView(tab.key);
                setPage(1);
              }}
              className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold whitespace-nowrap transition-all ${
                isActive
                  ? "bg-emerald-700 text-white shadow-xs"
                  : "bg-white text-slate-600 border border-slate-200 hover:bg-slate-50"
              }`}
            >
              <Icon size={13} />
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* Error / Loading State */}
      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-xl text-xs flex items-center gap-2">
          <AlertTriangle size={15} />
          <span>{error}</span>
        </div>
      )}

      {loading && (
        <div className="bg-white border border-slate-200 rounded-xl p-10 text-center text-xs text-slate-500">
          Loading real-time database report...
        </div>
      )}

      {/* ============================================================ */}
      {/* 1. CONSOLIDATED REPORTING DASHBOARD */}
      {/* ============================================================ */}
      {!loading && activeView === "dashboard" && dashboardData && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            {[
              { label: "Total Sales", value: fmtINR(dashboardData.kpis.total_sales), target: "sales_register" as ReportViewKey, color: "text-emerald-700" },
              { label: "Total Purchases", value: fmtINR(dashboardData.kpis.total_purchases), target: "purchase_register" as ReportViewKey, color: "text-slate-900" },
              { label: "Total Collections", value: fmtINR(dashboardData.kpis.total_collections), target: "receivables_reports" as ReportViewKey, color: "text-emerald-700" },
              { label: "Outstanding Receivables", value: fmtINR(dashboardData.kpis.outstanding_receivables), target: "receivables_reports" as ReportViewKey, color: "text-amber-700" },
              { label: "Output GST", value: fmtINR(dashboardData.kpis.output_gst), target: "outward_supply" as ReportViewKey, color: "text-slate-900" },
              { label: "Recorded Input GST", value: fmtINR(dashboardData.kpis.recorded_input_gst), target: "input_tax" as ReportViewKey, color: "text-slate-900" },
              { label: "Inventory Valuation", value: fmtINR(dashboardData.kpis.inventory_valuation), target: "stock_valuation" as ReportViewKey, color: "text-emerald-700" },
              { label: "Production Cost", value: fmtINR(dashboardData.kpis.production_cost), target: "production_reports" as ReportViewKey, color: "text-slate-900" },
            ].map((kpi) => (
              <button
                key={kpi.label}
                onClick={() => canView(kpi.target) && setActiveView(kpi.target)}
                className="text-left bg-white border border-slate-200 rounded-xl p-4 hover:border-emerald-400 hover:shadow-xs transition-all"
              >
                <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">{kpi.label}</div>
                <div className={`text-xl font-bold mt-1 ${kpi.color}`}>{kpi.value}</div>
                <div className="text-[10px] text-emerald-700 mt-1 font-medium">Open detailed report →</div>
              </button>
            ))}
          </div>

          {dashboardData.warnings?.length > 0 && (
            <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 space-y-1">
              {dashboardData.warnings.map((w: string, i: number) => (
                <div key={i} className="text-xs text-amber-800 flex items-start gap-2">
                  <AlertTriangle size={14} className="mt-0.5 shrink-0" />
                  <span>{w}</span>
                </div>
              ))}
            </div>
          )}

          {/* Charts Grid */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="bg-white border border-slate-200 rounded-xl p-4">
              <h3 className="text-xs font-bold text-slate-700 uppercase mb-3">Monthly Sales Trend (INR)</h3>
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={dashboardData.charts.monthly_sales_trend}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(v: any) => fmtINR(v)} />
                    <Bar dataKey="invoiced" fill="#0f766e" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-white border border-slate-200 rounded-xl p-4">
              <h3 className="text-xs font-bold text-slate-700 uppercase mb-3">Inventory Value by Category</h3>
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={dashboardData.charts.inventory_value_by_category} dataKey="valuation" nameKey="category" cx="50%" cy="50%" outerRadius={75} label>
                      {dashboardData.charts.inventory_value_by_category.map((_: any, i: number) => (
                        <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip formatter={(v: any) => fmtINR(v)} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-white border border-slate-200 rounded-xl p-4">
              <h3 className="text-xs font-bold text-slate-700 uppercase mb-3">Collections Trend (INR)</h3>
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={dashboardData.charts.collections_trend}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(v: any) => fmtINR(v)} />
                    <Line type="monotone" dataKey="collected" stroke="#0f766e" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-white border border-slate-200 rounded-xl p-4">
              <h3 className="text-xs font-bold text-slate-700 uppercase mb-3">Receivables Ageing Distribution</h3>
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={dashboardData.charts.receivables_ageing_distribution}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="bucket" tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(v: any) => fmtINR(v)} />
                    <Bar dataKey="amount" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Summary Tables */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
              <div className="px-4 py-3 border-b border-slate-200 text-xs font-bold text-slate-800">Top Customers (Invoiced)</div>
              <table className="w-full text-xs">
                <thead className="bg-slate-50 text-slate-500">
                  <tr>
                    <th className="text-left px-3 py-2">Customer</th>
                    <th className="text-right px-3 py-2">Invoiced</th>
                    <th className="text-right px-3 py-2">Outstanding</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {dashboardData.tables.top_customers.map((c: any) => (
                    <tr key={c.customer_id}>
                      <td className="px-3 py-2 font-medium text-slate-800">{c.customer_name}</td>
                      <td className="px-3 py-2 text-right">{fmtINR(c.total)}</td>
                      <td className="px-3 py-2 text-right text-amber-700">{fmtINR(c.outstanding)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
              <div className="px-4 py-3 border-b border-slate-200 text-xs font-bold text-slate-800">Stock Reorder Alerts</div>
              <table className="w-full text-xs">
                <thead className="bg-slate-50 text-slate-500">
                  <tr>
                    <th className="text-left px-3 py-2">Item</th>
                    <th className="text-right px-3 py-2">Closing</th>
                    <th className="text-right px-3 py-2">Reorder Level</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {dashboardData.tables.stock_alerts.length === 0 ? (
                    <tr><td colSpan={3} className="px-3 py-4 text-center text-slate-400">All items above reorder level</td></tr>
                  ) : (
                    dashboardData.tables.stock_alerts.map((it: any) => (
                      <tr key={it.inventory_item_id}>
                        <td className="px-3 py-2 font-medium text-slate-800">{it.item_name}</td>
                        <td className="px-3 py-2 text-right text-red-600 font-semibold">{it.closing_quantity} {it.unit}</td>
                        <td className="px-3 py-2 text-right text-slate-500">{it.reorder_level} {it.unit}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* 2. GST REPORTS (GSTR-1 STYLE & RECONCILIATION) */}
      {/* ============================================================ */}
      {!loading && activeView === "gst_reports" && gstOutward && gstReconcile && (
        <div className="space-y-4">
          <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 text-xs text-amber-800 flex items-center gap-2">
            <Info size={15} className="shrink-0" />
            <span>{gstReconcile.disclaimer}</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <div className="bg-white border border-slate-200 rounded-xl p-4">
              <div className="text-xs text-slate-500 font-semibold">Total Output GST</div>
              <div className="text-xl font-bold text-slate-900 mt-1">{fmtINR(gstReconcile.output_tax.total)}</div>
              <div className="text-[11px] text-slate-500 mt-1">
                CGST: {fmtINR(gstReconcile.output_tax.cgst)} | SGST: {fmtINR(gstReconcile.output_tax.sgst)} | IGST: {fmtINR(gstReconcile.output_tax.igst)}
              </div>
            </div>
            <div className="bg-white border border-slate-200 rounded-xl p-4">
              <div className="text-xs text-slate-500 font-semibold">Recorded Purchase Input Tax</div>
              <div className="text-xl font-bold text-slate-900 mt-1">{fmtINR(gstReconcile.recorded_input_tax.total)}</div>
              <div className="text-[11px] text-slate-500 mt-1">Not verified as eligible ITC without GSTR-2B</div>
            </div>
            <div className="bg-white border border-slate-200 rounded-xl p-4">
              <div className="text-xs text-slate-500 font-semibold">Potential Net Tax Position</div>
              <div className="text-xl font-bold text-emerald-700 mt-1">{fmtINR(gstReconcile.potential_net_tax_position)}</div>
              <div className="text-[11px] text-slate-500 mt-1">Period: {gstReconcile.period}</div>
            </div>
          </div>

          {gstReconcile.warnings?.length > 0 && (
            <div className="bg-white border border-amber-200 rounded-xl p-4 space-y-1.5">
              <div className="text-xs font-bold text-amber-800">GST Data Completeness Warnings</div>
              {gstReconcile.warnings.map((w: string, idx: number) => (
                <div key={idx} className="text-xs text-amber-700 flex items-center gap-2">
                  <AlertTriangle size={13} /> {w}
                </div>
              ))}
            </div>
          )}

          {/* HSN-wise Summary */}
          <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200 flex justify-between items-center">
              <span className="text-xs font-bold text-slate-800">HSN-Wise Outward Supply Summary</span>
              {renderExportButtons("gst_hsn")}
            </div>
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500">
                <tr>
                  <th className="text-left px-3 py-2">HSN Code</th>
                  <th className="text-right px-3 py-2">Quantity</th>
                  <th className="text-right px-3 py-2">Taxable Value</th>
                  <th className="text-right px-3 py-2">CGST</th>
                  <th className="text-right px-3 py-2">SGST</th>
                  <th className="text-right px-3 py-2">IGST</th>
                  <th className="text-right px-3 py-2">Total Value</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {gstOutward.hsn_wise.map((h: any) => (
                  <tr key={h.hsn_code}>
                    <td className="px-3 py-2 font-mono font-semibold">{h.hsn_code}</td>
                    <td className="px-3 py-2 text-right">{fmtNum(h.total_quantity, 2)}</td>
                    <td className="px-3 py-2 text-right">{fmtINR(h.taxable_value)}</td>
                    <td className="px-3 py-2 text-right">{fmtINR(h.cgst)}</td>
                    <td className="px-3 py-2 text-right">{fmtINR(h.sgst)}</td>
                    <td className="px-3 py-2 text-right">{fmtINR(h.igst)}</td>
                    <td className="px-3 py-2 text-right font-semibold">{fmtINR(h.total_value)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* 3. OUTWARD SUPPLY REGISTER */}
      {/* ============================================================ */}
      {!loading && activeView === "outward_supply" && gstOutward && (
        <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-200 flex justify-between items-center">
            <div>
              <div className="text-xs font-bold text-slate-800">{gstOutward.report_name}</div>
              <div className="text-[11px] text-slate-500">Period: {gstOutward.period}</div>
            </div>
            <div className="text-xs font-semibold text-emerald-700">
              Total Output GST: {fmtINR(gstOutward.summary.total_output_gst)}
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500">
                <tr>
                  <th className="text-left px-3 py-2">Invoice #</th>
                  <th className="text-left px-3 py-2">Date</th>
                  <th className="text-left px-3 py-2">Customer</th>
                  <th className="text-left px-3 py-2">GSTIN</th>
                  <th className="text-left px-3 py-2">Supply</th>
                  <th className="text-left px-3 py-2">HSN</th>
                  <th className="text-right px-3 py-2">Taxable</th>
                  <th className="text-right px-3 py-2">CGST</th>
                  <th className="text-right px-3 py-2">SGST</th>
                  <th className="text-right px-3 py-2">IGST</th>
                  <th className="text-right px-3 py-2">Total</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {gstOutward.items.length === 0 ? (
                  <tr><td colSpan={11} className="px-4 py-8 text-center text-slate-400">No outward supply invoices in this period.</td></tr>
                ) : (
                  gstOutward.items.map((r: any, idx: number) => (
                    <tr key={idx}>
                      <td className="px-3 py-2 font-semibold text-emerald-700">{r.invoice_number}</td>
                      <td className="px-3 py-2">{r.invoice_date.slice(0, 10)}</td>
                      <td className="px-3 py-2">{r.customer_name}</td>
                      <td className="px-3 py-2 font-mono">{r.customer_gstin || <span className="text-amber-600">Unregistered</span>}</td>
                      <td className="px-3 py-2">{r.supply_type}</td>
                      <td className="px-3 py-2 font-mono">{r.hsn_code}</td>
                      <td className="px-3 py-2 text-right">{fmtINR(r.taxable_value)}</td>
                      <td className="px-3 py-2 text-right">{fmtINR(r.cgst)}</td>
                      <td className="px-3 py-2 text-right">{fmtINR(r.sgst)}</td>
                      <td className="px-3 py-2 text-right">{fmtINR(r.igst)}</td>
                      <td className="px-3 py-2 text-right font-semibold">{fmtINR(r.invoice_total)}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
          {renderPagination(gstOutward)}
        </div>
      )}

      {/* ============================================================ */}
      {/* 4. INPUT TAX SUMMARY */}
      {/* ============================================================ */}
      {!loading && activeView === "input_tax" && gstInward && (
        <div className="space-y-3">
          <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 text-xs text-amber-800 flex items-center gap-2">
            <Info size={15} className="shrink-0" />
            <span>{gstInward.disclaimer}</span>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200 flex justify-between items-center">
              <span className="text-xs font-bold text-slate-800">Recorded Purchase Input Tax ({gstInward.period})</span>
              <span className="text-xs font-semibold text-slate-800">Recorded Tax: {fmtINR(gstInward.summary.recorded_input_tax)}</span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead className="bg-slate-50 text-slate-500">
                  <tr>
                    <th className="text-left px-3 py-2">PO #</th>
                    <th className="text-left px-3 py-2">Supplier Inv #</th>
                    <th className="text-left px-3 py-2">Supplier</th>
                    <th className="text-left px-3 py-2">GSTIN</th>
                    <th className="text-right px-3 py-2">Taxable</th>
                    <th className="text-right px-3 py-2">CGST</th>
                    <th className="text-right px-3 py-2">SGST</th>
                    <th className="text-right px-3 py-2">IGST</th>
                    <th className="text-right px-3 py-2">Recorded Tax</th>
                    <th className="text-left px-3 py-2">ITC Note</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {gstInward.items.length === 0 ? (
                    <tr><td colSpan={10} className="px-4 py-8 text-center text-slate-400">No confirmed purchases in this period.</td></tr>
                  ) : (
                    gstInward.items.map((r: any) => (
                      <tr key={r.purchase_id}>
                        <td className="px-3 py-2 font-semibold text-emerald-700">{r.purchase_number}</td>
                        <td className="px-3 py-2">{r.supplier_invoice_no}</td>
                        <td className="px-3 py-2">{r.supplier_name}</td>
                        <td className="px-3 py-2 font-mono">{r.supplier_gstin || <span className="text-amber-600">Missing</span>}</td>
                        <td className="px-3 py-2 text-right">{fmtINR(r.taxable_value)}</td>
                        <td className="px-3 py-2 text-right">{fmtINR(r.input_cgst)}</td>
                        <td className="px-3 py-2 text-right">{fmtINR(r.input_sgst)}</td>
                        <td className="px-3 py-2 text-right">{fmtINR(r.input_igst)}</td>
                        <td className="px-3 py-2 text-right font-semibold">{fmtINR(r.recorded_tax_amount)}</td>
                        <td className="px-3 py-2 text-[11px] text-slate-600">{r.itc_eligibility_note}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
            {renderPagination(gstInward)}
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* 5. SALES REGISTER */}
      {/* ============================================================ */}
      {!loading && activeView === "sales_register" && salesReg && (
        <div className="space-y-4">
          {salesSum && (
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              <div className="bg-white border border-slate-200 rounded-xl p-3">
                <div className="text-[11px] text-slate-500">Invoiced Sales</div>
                <div className="text-lg font-bold text-emerald-700">{fmtINR(salesSum.kpis.invoiced_sales_total)}</div>
              </div>
              <div className="bg-white border border-slate-200 rounded-xl p-3">
                <div className="text-[11px] text-slate-500">Approved Orders (Separate)</div>
                <div className="text-lg font-bold text-slate-800">{fmtINR(salesSum.kpis.approved_orders_value)}</div>
              </div>
              <div className="bg-white border border-slate-200 rounded-xl p-3">
                <div className="text-[11px] text-slate-500">Collected</div>
                <div className="text-lg font-bold text-emerald-700">{fmtINR(salesSum.kpis.collected_against_invoices)}</div>
              </div>
              <div className="bg-white border border-slate-200 rounded-xl p-3">
                <div className="text-[11px] text-slate-500">Outstanding</div>
                <div className="text-lg font-bold text-amber-700">{fmtINR(salesSum.kpis.outstanding_against_invoices)}</div>
              </div>
            </div>
          )}

          <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200 text-xs font-bold text-slate-800">
              Invoiced Sales Register ({salesReg.period})
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead className="bg-slate-50 text-slate-500">
                  <tr>
                    <th className="text-left px-3 py-2">Invoice #</th>
                    <th className="text-left px-3 py-2">Date</th>
                    <th className="text-left px-3 py-2">Customer</th>
                    <th className="text-left px-3 py-2">Product</th>
                    <th className="text-right px-3 py-2">Qty</th>
                    <th className="text-right px-3 py-2">Taxable</th>
                    <th className="text-right px-3 py-2">GST</th>
                    <th className="text-right px-3 py-2">Inv Total</th>
                    <th className="text-right px-3 py-2">Paid</th>
                    <th className="text-right px-3 py-2">Due</th>
                    <th className="text-left px-3 py-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {salesReg.items.length === 0 ? (
                    <tr><td colSpan={11} className="px-4 py-8 text-center text-slate-400">No invoiced sales found.</td></tr>
                  ) : (
                    salesReg.items.map((r: any, idx: number) => (
                      <tr key={idx}>
                        <td className="px-3 py-2 font-semibold text-emerald-700">{r.invoice_number}</td>
                        <td className="px-3 py-2">{r.invoice_date.slice(0, 10)}</td>
                        <td className="px-3 py-2">{r.customer_name}</td>
                        <td className="px-3 py-2">{r.product_name}</td>
                        <td className="px-3 py-2 text-right">{r.quantity}</td>
                        <td className="px-3 py-2 text-right">{fmtINR(r.taxable_amount)}</td>
                        <td className="px-3 py-2 text-right">{fmtINR(r.cgst + r.sgst + r.igst)}</td>
                        <td className="px-3 py-2 text-right font-semibold">{fmtINR(r.invoice_total)}</td>
                        <td className="px-3 py-2 text-right text-emerald-700">{fmtINR(r.paid_amount)}</td>
                        <td className="px-3 py-2 text-right text-amber-700">{fmtINR(r.outstanding_amount)}</td>
                        <td className="px-3 py-2 capitalize">{r.payment_status.replace("_", " ")}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
            {renderPagination(salesReg)}
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* 6. PURCHASE REGISTER */}
      {/* ============================================================ */}
      {!loading && activeView === "purchase_register" && purchaseReg && (
        <div className="space-y-4">
          {purchaseSum && (
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              <div className="bg-white border border-slate-200 rounded-xl p-3">
                <div className="text-[11px] text-slate-500">Confirmed Purchases</div>
                <div className="text-lg font-bold text-slate-900">{purchaseSum.kpis.confirmed_purchases_count}</div>
              </div>
              <div className="bg-white border border-slate-200 rounded-xl p-3">
                <div className="text-[11px] text-slate-500">Taxable Purchases</div>
                <div className="text-lg font-bold text-slate-900">{fmtINR(purchaseSum.kpis.taxable_purchases)}</div>
              </div>
              <div className="bg-white border border-slate-200 rounded-xl p-3">
                <div className="text-[11px] text-slate-500">Recorded Input Tax</div>
                <div className="text-lg font-bold text-slate-900">{fmtINR(purchaseSum.kpis.recorded_input_tax)}</div>
              </div>
              <div className="bg-white border border-slate-200 rounded-xl p-3">
                <div className="text-[11px] text-slate-500">Total Purchase Value</div>
                <div className="text-lg font-bold text-emerald-700">{fmtINR(purchaseSum.kpis.total_purchases)}</div>
              </div>
            </div>
          )}

          <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200 text-xs font-bold text-slate-800">
              Confirmed Purchase Register ({purchaseReg.period})
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead className="bg-slate-50 text-slate-500">
                  <tr>
                    <th className="text-left px-3 py-2">PO #</th>
                    <th className="text-left px-3 py-2">Supplier Inv #</th>
                    <th className="text-left px-3 py-2">Supplier</th>
                    <th className="text-left px-3 py-2">Date</th>
                    <th className="text-left px-3 py-2">Item</th>
                    <th className="text-right px-3 py-2">Qty</th>
                    <th className="text-right px-3 py-2">Unit Price</th>
                    <th className="text-right px-3 py-2">Taxable</th>
                    <th className="text-right px-3 py-2">Total</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {purchaseReg.items.length === 0 ? (
                    <tr><td colSpan={9} className="px-4 py-8 text-center text-slate-400">No confirmed purchases found.</td></tr>
                  ) : (
                    purchaseReg.items.map((r: any, idx: number) => (
                      <tr key={idx}>
                        <td className="px-3 py-2 font-semibold text-emerald-700">{r.purchase_number}</td>
                        <td className="px-3 py-2">{r.supplier_invoice_no}</td>
                        <td className="px-3 py-2">{r.supplier_name}</td>
                        <td className="px-3 py-2">{r.purchase_date.slice(0, 10)}</td>
                        <td className="px-3 py-2">{r.item_name}</td>
                        <td className="px-3 py-2 text-right">{r.quantity} {r.unit}</td>
                        <td className="px-3 py-2 text-right">{fmtINR(r.unit_price)}</td>
                        <td className="px-3 py-2 text-right">{fmtINR(r.taxable_value)}</td>
                        <td className="px-3 py-2 text-right font-semibold">{fmtINR(r.total_purchase_value)}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
            {renderPagination(purchaseReg)}
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* 7. STOCK SUMMARY & RECONCILIATION */}
      {/* ============================================================ */}
      {!loading && activeView === "stock_summary" && invSummary && invReconcile && (
        <div className="space-y-4">
          <div className={`border rounded-xl p-3 text-xs flex items-center justify-between ${invReconcile.is_fully_reconciled ? "bg-emerald-50 border-emerald-200 text-emerald-800" : "bg-amber-50 border-amber-200 text-amber-800"}`}>
            <div className="flex items-center gap-2 font-semibold">
              {invReconcile.is_fully_reconciled ? <CheckCircle2 size={15} /> : <AlertTriangle size={15} />}
              {invReconcile.is_fully_reconciled
                ? "Stock Ledger & Stored Stock Balances are 100% Reconciled."
                : `${invReconcile.discrepancy_count} item(s) have discrepancies between Stock Ledger sum and Stored Stock Balance (flagged below; balances not altered).`}
            </div>
            {renderExportButtons("inventory_reconciliation")}
          </div>

          <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200 flex justify-between items-center">
              <span className="text-xs font-bold text-slate-800">Stock Summary ({invSummary.period})</span>
              <span className="text-xs font-bold text-emerald-700">Total Value: {fmtINR(invSummary.total_stock_value)}</span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead className="bg-slate-50 text-slate-500">
                  <tr>
                    <th className="text-left px-3 py-2">Code</th>
                    <th className="text-left px-3 py-2">Item</th>
                    <th className="text-left px-3 py-2">Category</th>
                    <th className="text-right px-3 py-2">Opening</th>
                    <th className="text-right px-3 py-2">Inward</th>
                    <th className="text-right px-3 py-2">Outward</th>
                    <th className="text-right px-3 py-2">Adjustments</th>
                    <th className="text-right px-3 py-2">Closing</th>
                    <th className="text-right px-3 py-2">Avg Cost</th>
                    <th className="text-right px-3 py-2">Value</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {invSummary.items.map((it: any) => (
                    <tr key={it.inventory_item_id}>
                      <td className="px-3 py-2 font-mono font-semibold">{it.item_code}</td>
                      <td className="px-3 py-2">{it.item_name}</td>
                      <td className="px-3 py-2 capitalize">{it.category.replace("_", " ")}</td>
                      <td className="px-3 py-2 text-right">{fmtNum(it.opening_quantity, 3)}</td>
                      <td className="px-3 py-2 text-right text-emerald-700">{fmtNum(it.total_inward, 3)}</td>
                      <td className="px-3 py-2 text-right text-amber-700">{fmtNum(it.total_outward, 3)}</td>
                      <td className="px-3 py-2 text-right">{fmtNum(it.adjustments, 3)}</td>
                      <td className="px-3 py-2 text-right font-semibold">{fmtNum(it.closing_quantity, 3)} {it.unit}</td>
                      <td className="px-3 py-2 text-right">{fmtINR(it.avg_unit_cost)}</td>
                      <td className="px-3 py-2 text-right font-semibold">{fmtINR(it.stock_value)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {invMovement && (
            <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
              <div className="px-4 py-3 border-b border-slate-200 text-xs font-bold text-slate-800">Stock Movement by Source Document</div>
              <table className="w-full text-xs">
                <thead className="bg-slate-50 text-slate-500">
                  <tr>
                    <th className="text-left px-3 py-2">Source Document</th>
                    <th className="text-right px-3 py-2">Transactions</th>
                    <th className="text-right px-3 py-2">Total Inward</th>
                    <th className="text-right px-3 py-2">Total Outward</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {invMovement.movements.map((m: any) => (
                    <tr key={m.source_type}>
                      <td className="px-3 py-2 font-medium capitalize">{m.source_type.replace(/_/g, " ")}</td>
                      <td className="px-3 py-2 text-right">{m.transaction_count}</td>
                      <td className="px-3 py-2 text-right text-emerald-700">{fmtNum(m.total_inward, 3)}</td>
                      <td className="px-3 py-2 text-right text-amber-700">{fmtNum(m.total_outward, 3)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* ============================================================ */}
      {/* 8. STOCK LEDGER */}
      {/* ============================================================ */}
      {!loading && activeView === "stock_ledger" && invLedger && (
        <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-200 text-xs font-bold text-slate-800">
            Chronological Stock Ledger ({invLedger.period})
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500">
                <tr>
                  <th className="text-left px-3 py-2">Date</th>
                  <th className="text-left px-3 py-2">Ref #</th>
                  <th className="text-left px-3 py-2">Source</th>
                  <th className="text-left px-3 py-2">Item</th>
                  <th className="text-right px-3 py-2">Inward</th>
                  <th className="text-right px-3 py-2">Outward</th>
                  <th className="text-right px-3 py-2">Balance</th>
                  <th className="text-right px-3 py-2">Unit Cost</th>
                  <th className="text-left px-3 py-2">By</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {invLedger.items.map((l: any) => (
                  <tr key={l.id}>
                    <td className="px-3 py-2">{l.date.slice(0, 10)}</td>
                    <td className="px-3 py-2 font-mono">{l.reference_number}</td>
                    <td className="px-3 py-2 capitalize">{l.source_document.replace(/_/g, " ")}</td>
                    <td className="px-3 py-2 font-medium">{l.item_name}</td>
                    <td className="px-3 py-2 text-right text-emerald-700">{l.inward_quantity > 0 ? fmtNum(l.inward_quantity, 3) : "-"}</td>
                    <td className="px-3 py-2 text-right text-amber-700">{l.outward_quantity > 0 ? fmtNum(l.outward_quantity, 3) : "-"}</td>
                    <td className="px-3 py-2 text-right font-semibold">{fmtNum(l.running_balance, 3)}</td>
                    <td className="px-3 py-2 text-right">{fmtINR(l.unit_cost)}</td>
                    <td className="px-3 py-2">{l.created_by}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {renderPagination(invLedger)}
        </div>
      )}

      {/* ============================================================ */}
      {/* 9. STOCK VALUATION */}
      {/* ============================================================ */}
      {!loading && activeView === "stock_valuation" && invValuation && (
        <div className="space-y-4">
          <div className="bg-white border border-slate-200 rounded-xl p-4 flex items-center justify-between">
            <div>
              <div className="text-xs text-slate-500 font-semibold">Total Weighted-Average Inventory Valuation</div>
              <div className="text-2xl font-bold text-emerald-700 mt-1">{fmtINR(invValuation.total_valuation)}</div>
            </div>
            <div className="flex gap-4">
              {invValuation.by_category.map((c: any) => (
                <div key={c.category} className="text-right">
                  <div className="text-[11px] uppercase text-slate-500">{c.category.replace("_", " ")}</div>
                  <div className="text-sm font-bold text-slate-800">{fmtINR(c.valuation)}</div>
                </div>
              ))}
            </div>
          </div>

          <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500">
                <tr>
                  <th className="text-left px-3 py-2">Code</th>
                  <th className="text-left px-3 py-2">Item Name</th>
                  <th className="text-left px-3 py-2">Category</th>
                  <th className="text-right px-3 py-2">Qty on Hand</th>
                  <th className="text-right px-3 py-2">Avg Unit Cost</th>
                  <th className="text-right px-3 py-2">Total Valuation</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {invValuation.items.map((it: any) => (
                  <tr key={it.item_id}>
                    <td className="px-3 py-2 font-mono">{it.item_code}</td>
                    <td className="px-3 py-2 font-medium">{it.item_name}</td>
                    <td className="px-3 py-2 capitalize">{it.category.replace("_", " ")}</td>
                    <td className="px-3 py-2 text-right">{fmtNum(it.quantity_on_hand, 3)} {it.unit}</td>
                    <td className="px-3 py-2 text-right">{fmtINR(it.avg_unit_cost)}</td>
                    <td className="px-3 py-2 text-right font-bold text-emerald-700">{fmtINR(it.total_valuation)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* 10. PRODUCTION REPORTS */}
      {/* ============================================================ */}
      {!loading && activeView === "production_reports" && prodData && (
        <div className="space-y-4">
          {prodData.warnings?.length > 0 && (
            <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 space-y-1">
              {prodData.warnings.map((w: string, i: number) => (
                <div key={i} className="text-xs text-amber-800 flex items-center gap-2">
                  <AlertTriangle size={14} className="shrink-0" />
                  <span>{w}</span>
                </div>
              ))}
            </div>
          )}

          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <div className="bg-white border border-slate-200 rounded-xl p-3">
              <div className="text-[11px] text-slate-500">Good Packets Output</div>
              <div className="text-lg font-bold text-emerald-700">{fmtNum(prodData.kpis.total_good_output, 0)}</div>
            </div>
            <div className="bg-white border border-slate-200 rounded-xl p-3">
              <div className="text-[11px] text-slate-500">Rejected Qty</div>
              <div className="text-lg font-bold text-red-600">{fmtNum(prodData.kpis.total_rejected_quantity, 0)}</div>
            </div>
            <div className="bg-white border border-slate-200 rounded-xl p-3">
              <div className="text-[11px] text-slate-500">Total Production Cost</div>
              <div className="text-lg font-bold text-slate-900">{fmtINR(prodData.kpis.total_production_cost)}</div>
            </div>
            <div className="bg-white border border-slate-200 rounded-xl p-3">
              <div className="text-[11px] text-slate-500">Avg Cost / Good Packet</div>
              <div className="text-lg font-bold text-emerald-700">{fmtINR(prodData.kpis.avg_cost_per_packet)}</div>
            </div>
          </div>

          <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200 flex justify-between items-center">
              <span className="text-xs font-bold text-slate-800">Production Run Register</span>
              {renderExportButtons("production_variance")}
            </div>
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500">
                <tr>
                  <th className="text-left px-3 py-2">WO #</th>
                  <th className="text-left px-3 py-2">Product</th>
                  <th className="text-left px-3 py-2">Status</th>
                  <th className="text-right px-3 py-2">Planned</th>
                  <th className="text-right px-3 py-2">Good</th>
                  <th className="text-right px-3 py-2">Rejected</th>
                  <th className="text-right px-3 py-2">Total Cost</th>
                  <th className="text-right px-3 py-2">Cost/Pkt</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {prodData.run_register.map((r: any) => (
                  <tr key={r.work_order_id}>
                    <td className="px-3 py-2 font-semibold text-emerald-700">{r.work_order_number}</td>
                    <td className="px-3 py-2">{r.product_name}</td>
                    <td className="px-3 py-2 capitalize">{r.status.replace("_", " ")}</td>
                    <td className="px-3 py-2 text-right">{r.planned_output}</td>
                    <td className="px-3 py-2 text-right font-semibold text-emerald-700">{r.good_output}</td>
                    <td className="px-3 py-2 text-right text-red-600">{r.rejected_quantity}</td>
                    <td className="px-3 py-2 text-right">{fmtINR(r.total_cost)}</td>
                    <td className="px-3 py-2 text-right font-semibold">{fmtINR(r.cost_per_packet)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200 text-xs font-bold text-slate-800">Material & Yield Variance Analysis</div>
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500">
                <tr>
                  <th className="text-left px-3 py-2">WO #</th>
                  <th className="text-left px-3 py-2">Type</th>
                  <th className="text-left px-3 py-2">Item</th>
                  <th className="text-right px-3 py-2">Planned</th>
                  <th className="text-right px-3 py-2">Actual</th>
                  <th className="text-right px-3 py-2">Var %</th>
                  <th className="text-left px-3 py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {prodData.variances.map((v: any, idx: number) => (
                  <tr key={idx}>
                    <td className="px-3 py-2 font-semibold">{v.work_order_number}</td>
                    <td className="px-3 py-2 capitalize">{v.variance_type.replace("_", " ")}</td>
                    <td className="px-3 py-2">{v.item_name}</td>
                    <td className="px-3 py-2 text-right">{v.planned_quantity}</td>
                    <td className="px-3 py-2 text-right">{v.actual_quantity}</td>
                    <td className={`px-3 py-2 text-right font-semibold ${v.percentage_variance > 0 ? "text-red-600" : "text-emerald-700"}`}>
                      {v.percentage_variance > 0 ? `+${v.percentage_variance}%` : `${v.percentage_variance}%`}
                    </td>
                    <td className="px-3 py-2 capitalize">{v.status.replace("_", " ")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* 11. RECEIVABLES REPORTS */}
      {/* ============================================================ */}
      {!loading && activeView === "receivables_reports" && recSummary && recAgeing && recCollections && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <div className="bg-white border border-slate-200 rounded-xl p-3">
              <div className="text-[11px] text-slate-500">Total Invoiced</div>
              <div className="text-lg font-bold text-slate-900">{fmtINR(recSummary.total_invoiced)}</div>
            </div>
            <div className="bg-white border border-slate-200 rounded-xl p-3">
              <div className="text-[11px] text-slate-500">Total Collected</div>
              <div className="text-lg font-bold text-emerald-700">{fmtINR(recSummary.total_received)}</div>
            </div>
            <div className="bg-white border border-slate-200 rounded-xl p-3">
              <div className="text-[11px] text-slate-500">Total Outstanding</div>
              <div className="text-lg font-bold text-amber-700">{fmtINR(recSummary.total_outstanding)}</div>
            </div>
            <div className="bg-white border border-slate-200 rounded-xl p-3">
              <div className="text-[11px] text-slate-500">Unallocated Advances</div>
              <div className="text-lg font-bold text-emerald-700">{fmtINR(recSummary.unallocated_advances)}</div>
            </div>
          </div>

          <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200 flex justify-between items-center">
              <span className="text-xs font-bold text-slate-800">AR Ageing Breakdown (As of {recAgeing.as_of_date})</span>
              {renderExportButtons("receivables_collections")}
            </div>
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500">
                <tr>
                  <th className="text-left px-3 py-2">Customer</th>
                  <th className="text-right px-3 py-2">Current</th>
                  <th className="text-right px-3 py-2">1–30 Days</th>
                  <th className="text-right px-3 py-2">31–60 Days</th>
                  <th className="text-right px-3 py-2">61–90 Days</th>
                  <th className="text-right px-3 py-2">&gt;90 Days</th>
                  <th className="text-right px-3 py-2">Total Due</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {recAgeing.customer_ageing.map((c: any) => (
                  <tr key={c.customer_id}>
                    <td className="px-3 py-2 font-medium">{c.customer_name}</td>
                    <td className="px-3 py-2 text-right">{fmtINR(c.current)}</td>
                    <td className="px-3 py-2 text-right">{fmtINR(c["1_30_days"])}</td>
                    <td className="px-3 py-2 text-right">{fmtINR(c["31_60_days"])}</td>
                    <td className="px-3 py-2 text-right">{fmtINR(c["61_90_days"])}</td>
                    <td className="px-3 py-2 text-right">{fmtINR(c.above_90_days)}</td>
                    <td className="px-3 py-2 text-right font-bold text-amber-700">{fmtINR(c.total_outstanding)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* 12. FINANCIAL SUMMARY */}
      {/* ============================================================ */}
      {!loading && activeView === "financial_summary" && finSummary && (
        <div className="space-y-4">
          <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 text-xs text-amber-800 flex items-center gap-2">
            <Info size={15} className="shrink-0" />
            <span>{finSummary.disclaimer}</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="bg-white border border-slate-200 rounded-xl p-4 space-y-2">
              <div className="text-xs font-bold text-emerald-700 uppercase">A. Revenue Summary</div>
              <div className="flex justify-between text-xs"><span>Gross Invoiced Sales</span><span className="font-semibold">{fmtINR(finSummary.revenue_summary.gross_invoiced_sales)}</span></div>
              <div className="flex justify-between text-xs"><span>Discounts</span><span className="font-semibold">{fmtINR(finSummary.revenue_summary.discounts)}</span></div>
              <div className="flex justify-between text-xs"><span>Net Sales Before GST</span><span className="font-bold text-slate-900">{fmtINR(finSummary.revenue_summary.net_sales_before_gst)}</span></div>
              <div className="flex justify-between text-xs"><span>Output GST</span><span className="font-semibold">{fmtINR(finSummary.revenue_summary.output_gst)}</span></div>
            </div>

            <div className="bg-white border border-slate-200 rounded-xl p-4 space-y-2">
              <div className="text-xs font-bold text-emerald-700 uppercase">B. Collection Summary</div>
              <div className="flex justify-between text-xs"><span>Total Payments Received</span><span className="font-semibold">{fmtINR(finSummary.collection_summary.total_payments_received)}</span></div>
              <div className="flex justify-between text-xs"><span>Allocated Payments</span><span className="font-semibold">{fmtINR(finSummary.collection_summary.allocated_payments)}</span></div>
              <div className="flex justify-between text-xs"><span>Unallocated Advances</span><span className="font-semibold">{fmtINR(finSummary.collection_summary.unallocated_advances)}</span></div>
              <div className="flex justify-between text-xs"><span>Outstanding Receivables</span><span className="font-bold text-amber-700">{fmtINR(finSummary.collection_summary.outstanding_receivables)}</span></div>
            </div>

            <div className="bg-white border border-slate-200 rounded-xl p-4 space-y-2">
              <div className="text-xs font-bold text-emerald-700 uppercase">C. Production Cost Summary</div>
              <div className="flex justify-between text-xs"><span>Raw Material Cost</span><span className="font-semibold">{fmtINR(finSummary.production_cost_summary.raw_material_cost)}</span></div>
              <div className="flex justify-between text-xs"><span>Packaging Cost</span><span className="font-semibold">{fmtINR(finSummary.production_cost_summary.packaging_cost)}</span></div>
              <div className="flex justify-between text-xs"><span>Labour Cost</span><span className="font-semibold">{fmtINR(finSummary.production_cost_summary.labour_cost)}</span></div>
              <div className="flex justify-between text-xs"><span>Utilities Cost</span><span className="font-semibold">{fmtINR(finSummary.production_cost_summary.utilities_cost)}</span></div>
              <div className="flex justify-between text-xs border-t pt-2"><span>Total Recorded Production Cost</span><span className="font-bold">{fmtINR(finSummary.production_cost_summary.total_recorded_production_cost)}</span></div>
            </div>

            <div className="bg-white border border-slate-200 rounded-xl p-4 space-y-2">
              <div className="text-xs font-bold text-emerald-700 uppercase">D &amp; E. Expense &amp; Operational Profitability</div>
              <div className="flex justify-between text-xs"><span>Recorded Production Expenses</span><span className="font-semibold">{fmtINR(finSummary.expense_summary.recorded_production_expenses)}</span></div>
              <div className="flex justify-between text-xs"><span>General Operating Expenses</span><span className="text-slate-400 italic">Unavailable</span></div>
              <div className="flex justify-between text-xs border-t pt-2"><span>Estimated Gross Contribution</span><span className="font-bold text-emerald-700">{fmtINR(finSummary.profitability_overview.estimated_gross_contribution)}</span></div>
              <p className="text-[11px] text-slate-500 mt-1">{finSummary.expense_summary.missing_categories_note}</p>
            </div>
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* 13. AUDIT REPORTS */}
      {/* ============================================================ */}
      {!loading && activeView === "audit_reports" && auditData && (
        <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-200 text-xs font-bold text-slate-800">
            System Audit &amp; Transaction Trail ({auditData.period}) — Read-Only
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500">
                <tr>
                  <th className="text-left px-3 py-2">Timestamp</th>
                  <th className="text-left px-3 py-2">User</th>
                  <th className="text-left px-3 py-2">Role</th>
                  <th className="text-left px-3 py-2">Action</th>
                  <th className="text-left px-3 py-2">Module</th>
                  <th className="text-left px-3 py-2">Record</th>
                  <th className="text-left px-3 py-2">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {auditData.items.map((a: any) => (
                  <tr key={a.id}>
                    <td className="px-3 py-2 whitespace-nowrap">{a.timestamp.slice(0, 19).replace("T", " ")}</td>
                    <td className="px-3 py-2 font-medium">{a.user_name}</td>
                    <td className="px-3 py-2 capitalize">{a.role}</td>
                    <td className="px-3 py-2 font-mono text-[11px] text-emerald-700">{a.action}</td>
                    <td className="px-3 py-2">{a.module}</td>
                    <td className="px-3 py-2 font-mono">{a.source_record}</td>
                    <td className="px-3 py-2 text-slate-600 max-w-xs truncate">{a.details}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {renderPagination(auditData)}
        </div>
      )}

      {/* ============================================================ */}
      {/* 14. EXPORT CENTER */}
      {/* ============================================================ */}
      {!loading && activeView === "export_center" && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
          {[
            { id: "gst_outward", title: "GST Outward Supply Register", desc: "Issued sales invoices, HSN, CGST/SGST/IGST", view: "outward_supply" as ReportViewKey },
            { id: "gst_inward", title: "GST Input Tax Summary", desc: "Confirmed supplier purchases & recorded tax", view: "input_tax" as ReportViewKey },
            { id: "gst_hsn", title: "GST HSN Summary", desc: "HSN-wise quantities, taxable & tax totals", view: "gst_reports" as ReportViewKey },
            { id: "gst_reconciliation", title: "GST Reconciliation", desc: "Output vs recorded input tax summary", view: "gst_reports" as ReportViewKey },
            { id: "sales_register", title: "Sales Register", desc: "Line-level invoiced sales, collections & dues", view: "sales_register" as ReportViewKey },
            { id: "purchase_register", title: "Purchase Register", desc: "Confirmed purchase transactions by item", view: "purchase_register" as ReportViewKey },
            { id: "inventory_summary", title: "Stock Summary", desc: "Opening, inward, outward, adjustments & closing", view: "stock_summary" as ReportViewKey },
            { id: "inventory_ledger", title: "Stock Ledger", desc: "Chronological inventory movements & balances", view: "stock_ledger" as ReportViewKey },
            { id: "inventory_valuation", title: "Inventory Valuation", desc: "Weighted-average unit costs & stock values", view: "stock_valuation" as ReportViewKey },
            { id: "inventory_reconciliation", title: "Stock Reconciliation", desc: "Stock ledger vs stored balance comparison", view: "stock_summary" as ReportViewKey },
            { id: "production_summary", title: "Production Run Register", desc: "Work orders, output, rejected & costing", view: "production_reports" as ReportViewKey },
            { id: "production_variance", title: "Production Variance Report", desc: "Material consumption & yield variance %", view: "production_reports" as ReportViewKey },
            { id: "receivables_ageing", title: "AR Ageing Report", desc: "Customer & invoice overdue buckets", view: "receivables_reports" as ReportViewKey },
            { id: "receivables_collections", title: "Collections Register", desc: "Customer receipts, allocations & advances", view: "receivables_reports" as ReportViewKey },
            { id: "financial_summary", title: "Operational Financial Summary", desc: "Revenue, collections & production costs", view: "financial_summary" as ReportViewKey },
            { id: "audit_logs", title: "Audit & Security Trail", desc: "Authorized system activity & change logs", view: "audit_reports" as ReportViewKey },
          ]
            .filter((item) => canView(item.view))
            .map((item) => (
              <div key={item.id} className="bg-white border border-slate-200 rounded-xl p-4 flex flex-col justify-between gap-3">
                <div>
                  <div className="text-xs font-bold text-slate-900">{item.title}</div>
                  <div className="text-[11px] text-slate-500 mt-1">{item.desc}</div>
                </div>
                <div className="flex items-center justify-between pt-2 border-t border-slate-100">
                  {renderExportButtons(item.id)}
                </div>
              </div>
            ))}
        </div>
      )}
    </div>
  );
};
