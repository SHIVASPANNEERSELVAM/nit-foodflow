import React, { useState, useEffect, useCallback } from "react";
import {
  Activity,
  TrendingUp,
  TrendingDown,
  Minus,
  ShoppingCart,
  Package,
  Factory,
  DollarSign,
  Bell,
  AlertTriangle,
  CheckCircle2,
  Lightbulb,
  RefreshCw,
  Calendar,
  Info,
  Sliders,
  Search,
  ArrowRight,
  Check,
  ShieldAlert,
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

export type IntelTabKey =
  | "overview"
  | "sales"
  | "inventory"
  | "production"
  | "finance"
  | "alerts";

interface IntelligenceWorkspaceProps {
  currentUser: UserProfile;
  initialTab?: IntelTabKey;
  showToast: (msg: string, type?: "success" | "error") => void;
  onNavigateModule?: (tabName: string) => void;
}

const DATE_PRESETS = [
  { value: "", label: "All Time" },
  { value: "today", label: "Today" },
  { value: "this_week", label: "This Week" },
  { value: "this_month", label: "This Month" },
  { value: "last_month", label: "Last Month" },
  { value: "this_quarter", label: "This Quarter" },
  { value: "this_year", label: "This Year" },
  { value: "custom", label: "Custom Date Range" },
];

const COLORS = ["#0f766e", "#14b8a6", "#0284c7", "#f59e0b", "#64748b"];

const fmtINR = (val: number | string | undefined | null) => {
  const num = Number(val || 0);
  return `₹${num.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
};

export const IntelligenceWorkspace: React.FC<IntelligenceWorkspaceProps> = ({
  currentUser,
  initialTab = "overview",
  showToast,
  onNavigateModule,
}) => {
  const role = currentUser.role;
  const [activeTab, setActiveTab] = useState<IntelTabKey>(initialTab);
  const [datePreset, setDatePreset] = useState<string>("");
  const [startDate, setStartDate] = useState<string>("");
  const [endDate, setEndDate] = useState<string>("");
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  // Payloads
  const [execData, setExecData] = useState<any>(null);
  const [salesData, setSalesData] = useState<any>(null);
  const [invData, setInvData] = useState<any>(null);
  const [prodData, setProdData] = useState<any>(null);
  const [finData, setFinData] = useState<any>(null);
  const [alertsData, setAlertsData] = useState<any>(null);
  const [recs, setRecs] = useState<any[]>([]);

  // Alert Center filters & resolution modal
  const [alertStatus, setAlertStatus] = useState<string>("all");
  const [alertCategory, setAlertCategory] = useState<string>("all");
  const [alertPriority, setAlertPriority] = useState<string>("all");
  const [alertSearch, setAlertSearch] = useState<string>("");
  const [resolvingAlert, setResolvingAlert] = useState<any>(null);
  const [resolutionNote, setResolutionNote] = useState<string>("");

  // Threshold Modal
  const [editingThreshold, setEditingThreshold] = useState<any>(null);

  useEffect(() => {
    setActiveTab(initialTab);
  }, [initialTab]);

  const canSeeTab = (tab: IntelTabKey): boolean => {
    if (role === "owner") return true;
    if (role === "admin") return true;
    if (role === "accountant") return ["overview", "sales", "finance", "alerts"].includes(tab);
    if (role === "production") return ["inventory", "production", "alerts"].includes(tab);
    if (role === "salesman") return ["sales", "alerts"].includes(tab);
    return false;
  };

  useEffect(() => {
    if (!canSeeTab(activeTab)) {
      if (role === "production") setActiveTab("production");
      else if (role === "salesman") setActiveTab("sales");
    }
  }, [role, activeTab]);

  const buildParams = useCallback(() => {
    const p: Record<string, any> = {};
    if (datePreset && datePreset !== "custom") p.date_preset = datePreset;
    if (datePreset === "custom") {
      if (startDate) p.start_date = startDate;
      if (endDate) p.end_date = endDate;
    }
    return p;
  }, [datePreset, startDate, endDate]);

  const loadData = useCallback(async () => {
    if (!canSeeTab(activeTab)) return;
    setLoading(true);
    setError(null);
    const params = buildParams();
    try {
      if (activeTab === "overview") {
        const [dash, al, recRes] = await Promise.all([
          api.getIntelligenceDashboard(params),
          api.getIntelligenceAlerts({ status: "active", page_size: 5 }),
          api.getIntelligenceRecommendations(),
        ]);
        setExecData(dash);
        setAlertsData(al);
        setRecs(recRes.items || []);
        if (role === "owner" || role === "admin" || role === "accountant") {
          setFinData(await api.getFinancialHealth(params));
        }
      } else if (activeTab === "sales") {
        setSalesData(await api.getSalesIntelligence(params));
      } else if (activeTab === "inventory") {
        setInvData(await api.getInventoryIntelligence(30));
      } else if (activeTab === "production") {
        setProdData(await api.getProductionIntelligence(params));
      } else if (activeTab === "finance") {
        setFinData(await api.getFinancialHealth(params));
      } else if (activeTab === "alerts") {
        const [al, recRes] = await Promise.all([
          api.getIntelligenceAlerts({
            status: alertStatus,
            category: alertCategory,
            priority: alertPriority,
            search: alertSearch || undefined,
          }),
          api.getIntelligenceRecommendations(),
        ]);
        setAlertsData(al);
        setRecs(recRes.items || []);
      }
    } catch (err: any) {
      const msg = err?.response?.data?.detail || "Failed to load intelligence data.";
      setError(msg);
      showToast(msg, "error");
    } finally {
      setLoading(false);
    }
  }, [activeTab, buildParams, alertStatus, alertCategory, alertPriority, alertSearch, role]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleEvaluateAlerts = async () => {
    try {
      const res = await api.evaluateIntelligenceAlerts();
      showToast(`Alert evaluation complete (${res.new_alerts_created} new alerts)`, "success");
      loadData();
    } catch (err: any) {
      showToast(err?.response?.data?.detail || "Failed to evaluate alerts", "error");
    }
  };

  const handleAcknowledge = async (alertId: number) => {
    try {
      await api.acknowledgeIntelligenceAlert(alertId, "Acknowledged from Alerts Center");
      showToast("Alert acknowledged", "success");
      loadData();
    } catch (err: any) {
      showToast(err?.response?.data?.detail || "Failed to acknowledge alert", "error");
    }
  };

  const handleResolveSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!resolvingAlert) return;
    try {
      await api.resolveIntelligenceAlert(resolvingAlert.id, resolutionNote);
      showToast("Alert resolved and archived in history", "success");
      setResolvingAlert(null);
      setResolutionNote("");
      loadData();
    } catch (err: any) {
      showToast(err?.response?.data?.detail || "Failed to resolve alert", "error");
    }
  };

  const handleThresholdSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingThreshold) return;
    try {
      await api.upsertInventoryThreshold({
        inventory_item_id: editingThreshold.inventory_item_id,
        minimum_stock: Number(editingThreshold.minimum_stock),
        reorder_level: Number(editingThreshold.reorder_level),
        safety_stock: Number(editingThreshold.safety_stock),
        maximum_stock: Number(editingThreshold.maximum_stock),
      });
      showToast(`Thresholds updated for ${editingThreshold.item_name}`, "success");
      setEditingThreshold(null);
      loadData();
    } catch (err: any) {
      showToast(err?.response?.data?.detail || "Failed to save threshold", "error");
    }
  };

  const renderKpiCard = (
    title: string,
    kpi: any,
    formatFn: (v: number) => string,
    onClick?: () => void
  ) => {
    if (!kpi) return null;
    const TrendIcon = kpi.trend === "up" ? TrendingUp : kpi.trend === "down" ? TrendingDown : Minus;
    const trendColor =
      kpi.trend === "up" ? "text-emerald-700 bg-emerald-50" : kpi.trend === "down" ? "text-red-700 bg-red-50" : "text-slate-600 bg-slate-100";

    return (
      <div
        onClick={onClick}
        title={kpi.tooltip}
        className={`bg-white border border-slate-200 rounded-xl p-4 transition-all ${onClick ? "cursor-pointer hover:border-emerald-400 hover:shadow-xs" : ""}`}
      >
        <div className="flex items-center justify-between gap-2">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">{title}</span>
          <span title={kpi.tooltip} className="text-slate-400 hover:text-emerald-700">
            <Info size={13} />
          </span>
        </div>
        <div className="text-2xl font-bold text-slate-900 mt-1.5">{formatFn(kpi.value)}</div>
        <div className="flex items-center justify-between mt-2">
          {kpi.change_pct !== null && kpi.change_pct !== undefined ? (
            <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold ${trendColor}`}>
              <TrendIcon size={11} />
              {kpi.change_pct > 0 ? `+${kpi.change_pct}%` : `${kpi.change_pct}%`} vs prev
            </span>
          ) : (
            <span className="text-[11px] text-slate-400">Live snapshot</span>
          )}
          {onClick && <span className="text-[10px] font-semibold text-emerald-700">Drill down →</span>}
        </div>
      </div>
    );
  };

  const navTabs: { key: IntelTabKey; label: string; icon: React.ComponentType<any> }[] = [
    { key: "overview", label: "Overview", icon: Activity },
    { key: "sales", label: "Sales Intelligence", icon: ShoppingCart },
    { key: "inventory", label: "Inventory Intelligence", icon: Package },
    { key: "production", label: "Production Intelligence", icon: Factory },
    { key: "finance", label: "Financial Health", icon: DollarSign },
    { key: "alerts", label: "Alerts Center", icon: Bell },
  ].filter((t) => canSeeTab(t.key as IntelTabKey)) as any;

  return (
    <div className="space-y-4">
      {/* Header & Date Filter Bar */}
      <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-xs space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-bold text-slate-900 flex items-center gap-2">
              <Activity size={20} className="text-emerald-700" />
              Business Intelligence &amp; Operational Insights
            </h2>
            <p className="text-xs text-slate-500">
              Real-time executive KPIs, demand &amp; stock risk forecasting, production yield analytics, and smart operational alerts
            </p>
          </div>
          <div className="flex items-center gap-2">
            {execData?.last_updated && (
              <span className="text-[11px] text-slate-400 hidden sm:inline">
                Updated {new Date(execData.last_updated).toLocaleTimeString()}
              </span>
            )}
            <button
              onClick={loadData}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg bg-emerald-700 text-white hover:bg-emerald-800 transition-colors"
            >
              <RefreshCw size={13} className={loading ? "animate-spin" : ""} />
              Refresh
            </button>
          </div>
        </div>

        {/* Date Filter Bar */}
        <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-100">
          <div className="flex items-center gap-1.5 text-xs text-slate-600 font-medium">
            <Calendar size={14} className="text-emerald-700" />
            <span>Period:</span>
          </div>
          <select
            value={datePreset}
            onChange={(e) => setDatePreset(e.target.value)}
            className="text-xs border border-slate-200 rounded-lg px-2.5 py-1.5 bg-slate-50 text-slate-700"
          >
            {DATE_PRESETS.map((p) => (
              <option key={p.value} value={p.value}>
                {p.label}
              </option>
            ))}
          </select>
          {datePreset === "custom" && (
            <>
              <input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} className="text-xs border border-slate-200 rounded-lg px-2 py-1.5" />
              <span className="text-xs text-slate-400">to</span>
              <input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} className="text-xs border border-slate-200 rounded-lg px-2 py-1.5" />
            </>
          )}
        </div>
      </div>

      {/* Top Navigation */}
      <div className="flex items-center gap-1.5 overflow-x-auto pb-1">
        {navTabs.map((t) => {
          const Icon = t.icon;
          const active = activeTab === t.key;
          return (
            <button
              key={t.key}
              onClick={() => setActiveTab(t.key)}
              className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold whitespace-nowrap transition-all ${
                active ? "bg-emerald-700 text-white shadow-xs" : "bg-white text-slate-600 border border-slate-200 hover:bg-slate-50"
              }`}
            >
              <Icon size={14} />
              {t.label}
              {t.key === "alerts" && execData?.alerts_badge?.active_count > 0 && (
                <span className="ml-1 px-1.5 py-0.2 rounded-full text-[10px] bg-red-500 text-white">
                  {execData.alerts_badge.active_count}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-xl text-xs flex items-center gap-2">
          <AlertTriangle size={15} /> {error}
        </div>
      )}

      {loading && (
        <div className="bg-white border border-slate-200 rounded-xl p-10 text-center text-xs text-slate-500">
          Computing real-time business intelligence...
        </div>
      )}

      {/* ============================================================ */}
      {/* 1. OVERVIEW */}
      {/* ============================================================ */}
      {!loading && activeTab === "overview" && execData && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            {renderKpiCard("Total Sales (Invoiced)", execData.kpis.total_sales, fmtINR, () => setActiveTab("sales"))}
            {renderKpiCard("Collected Payments", execData.kpis.collected_payments, fmtINR, () => setActiveTab("finance"))}
            {renderKpiCard("Outstanding Receivables", execData.kpis.outstanding_receivables, fmtINR, () => setActiveTab("finance"))}
            {renderKpiCard("Total Production", execData.kpis.total_production, (v) => `${v} pkts`, () => canSeeTab("production") && setActiveTab("production"))}
            {renderKpiCard("Finished Goods Stock", execData.kpis.finished_goods_stock, (v) => `${v} pkts`, () => canSeeTab("inventory") && setActiveTab("inventory"))}
            {renderKpiCard("Low Stock Items", execData.kpis.low_stock_items, (v) => `${v} items`, () => canSeeTab("inventory") && setActiveTab("inventory"))}
            {renderKpiCard("Production Yield", execData.kpis.production_yield, (v) => `${v}%`, () => canSeeTab("production") && setActiveTab("production"))}
            {renderKpiCard("Overdue Invoices", execData.kpis.overdue_invoices, (v) => `${v} inv (${fmtINR(execData.kpis.overdue_invoices.overdue_amount)})`, () => setActiveTab("alerts"))}
          </div>

          {finData && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="bg-white border border-slate-200 rounded-xl p-4">
                <h3 className="text-xs font-bold text-slate-700 uppercase mb-3">Monthly Invoiced Sales</h3>
                <div className="h-52">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={finData.revenue.monthly_sales}>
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
                <h3 className="text-xs font-bold text-slate-700 uppercase mb-3">Monthly Cash Collections</h3>
                <div className="h-52">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={finData.collections.collection_trend}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(v: any) => fmtINR(v)} />
                      <Line type="monotone" dataKey="collected" stroke="#14b8a6" strokeWidth={2} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          )}

          {/* Priority Alerts & Business Recommendations */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="bg-white border border-slate-200 rounded-xl p-4 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                  <Bell size={14} className="text-red-600" /> Priority Business Alerts
                </h3>
                <button onClick={() => setActiveTab("alerts")} className="text-[11px] font-semibold text-emerald-700 hover:underline">
                  Open Alerts Center →
                </button>
              </div>
              {!alertsData?.items?.length ? (
                <div className="text-xs text-slate-400 py-4 text-center">No active alerts. Click "Evaluate Alerts" in Alerts Center to scan.</div>
              ) : (
                <div className="space-y-2">
                  {alertsData.items.slice(0, 4).map((a: any) => (
                    <div key={a.id} className="p-2.5 rounded-lg border border-slate-100 bg-slate-50 flex items-start justify-between gap-2">
                      <div>
                        <div className="text-xs font-semibold text-slate-900">{a.title}</div>
                        <div className="text-[11px] text-slate-500">{a.description}</div>
                      </div>
                      <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${a.priority === "critical" ? "bg-red-100 text-red-700" : "bg-amber-100 text-amber-800"}`}>
                        {a.priority}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="bg-white border border-slate-200 rounded-xl p-4 space-y-3">
              <h3 className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                <Lightbulb size={14} className="text-amber-500" /> Rule-Based Business Recommendations
              </h3>
              {recs.length === 0 ? (
                <div className="text-xs text-slate-400 py-4 text-center">No immediate recommendations based on current thresholds.</div>
              ) : (
                <div className="space-y-2">
                  {recs.slice(0, 4).map((r: any) => (
                    <div key={r.id} className="p-2.5 rounded-lg border border-emerald-100 bg-emerald-50/40 space-y-1">
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-semibold text-slate-900">{r.title}</span>
                        {onNavigateModule && (
                          <button
                            onClick={() => onNavigateModule(r.target_module)}
                            className="inline-flex items-center gap-1 text-[10px] font-bold text-emerald-700 hover:underline"
                          >
                            {r.target_module} <ArrowRight size={10} />
                          </button>
                        )}
                      </div>
                      <div className="text-[11px] text-slate-600">{r.explanation}</div>
                      <div className="text-[10px] text-emerald-800 font-medium">{r.expected_impact}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* 2. SALES INTELLIGENCE */}
      {/* ============================================================ */}
      {!loading && activeTab === "sales" && salesData && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <div className="bg-white border border-slate-200 rounded-xl p-3">
              <div className="text-[11px] text-slate-500">Invoiced Revenue</div>
              <div className="text-lg font-bold text-emerald-700">{fmtINR(salesData.overview.total_revenue)}</div>
            </div>
            <div className="bg-white border border-slate-200 rounded-xl p-3">
              <div className="text-[11px] text-slate-500">Invoices Issued</div>
              <div className="text-lg font-bold text-slate-900">{salesData.overview.invoice_count}</div>
            </div>
            <div className="bg-white border border-slate-200 rounded-xl p-3">
              <div className="text-[11px] text-slate-500">Avg Invoice Value</div>
              <div className="text-lg font-bold text-slate-900">{fmtINR(salesData.overview.average_invoice_value)}</div>
            </div>
            <div className="bg-white border border-slate-200 rounded-xl p-3">
              <div className="text-[11px] text-slate-500">Tamil Nadu vs Other States</div>
              <div className="text-xs font-bold text-slate-800 mt-1">
                TN: {fmtINR(salesData.geography.tamil_nadu_sales)} | Other: {fmtINR(salesData.geography.other_state_sales)}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
              <div className="px-4 py-3 border-b border-slate-200 text-xs font-bold text-slate-800">Top Products by Revenue</div>
              <table className="w-full text-xs">
                <thead className="bg-slate-50 text-slate-500">
                  <tr>
                    <th className="text-left px-3 py-2">Product</th>
                    <th className="text-right px-3 py-2">Qty Sold</th>
                    <th className="text-right px-3 py-2">Revenue</th>
                    <th className="text-right px-3 py-2">Share %</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {salesData.products.top_by_revenue.map((p: any) => (
                    <tr key={p.product_id}>
                      <td className="px-3 py-2 font-medium">{p.product_name}</td>
                      <td className="px-3 py-2 text-right">{p.quantity}</td>
                      <td className="px-3 py-2 text-right font-semibold">{fmtINR(p.revenue)}</td>
                      <td className="px-3 py-2 text-right text-emerald-700">{p.contribution_pct}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
              <div className="px-4 py-3 border-b border-slate-200 text-xs font-bold text-slate-800">State-Wise Geographic Revenue</div>
              <table className="w-full text-xs">
                <thead className="bg-slate-50 text-slate-500">
                  <tr>
                    <th className="text-left px-3 py-2">State</th>
                    <th className="text-left px-3 py-2">GST Type</th>
                    <th className="text-right px-3 py-2">Invoices</th>
                    <th className="text-right px-3 py-2">Revenue</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {salesData.geography.state_wise.map((s: any) => (
                    <tr key={s.state}>
                      <td className="px-3 py-2 font-medium">{s.state} ({s.state_code})</td>
                      <td className="px-3 py-2">{s.gst_type}</td>
                      <td className="px-3 py-2 text-right">{s.invoices}</td>
                      <td className="px-3 py-2 text-right font-semibold">{fmtINR(s.revenue)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* 3. INVENTORY INTELLIGENCE */}
      {/* ============================================================ */}
      {!loading && activeTab === "inventory" && invData && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            <div className="bg-white border border-slate-200 rounded-xl p-3">
              <div className="text-[11px] text-slate-500">Total Items</div>
              <div className="text-lg font-bold text-slate-900">{invData.health.total_items}</div>
            </div>
            <div className="bg-white border border-red-200 rounded-xl p-3">
              <div className="text-[11px] text-red-600 font-semibold">Critical Risk</div>
              <div className="text-lg font-bold text-red-700">{invData.health.critical}</div>
            </div>
            <div className="bg-white border border-amber-200 rounded-xl p-3">
              <div className="text-[11px] text-amber-700 font-semibold">Low Stock</div>
              <div className="text-lg font-bold text-amber-700">{invData.health.low}</div>
            </div>
            <div className="bg-white border border-emerald-200 rounded-xl p-3">
              <div className="text-[11px] text-emerald-700 font-semibold">Healthy</div>
              <div className="text-lg font-bold text-emerald-700">{invData.health.healthy}</div>
            </div>
            <div className="bg-white border border-slate-200 rounded-xl p-3">
              <div className="text-[11px] text-slate-500">Finished Goods Avail</div>
              <div className="text-lg font-bold text-slate-900">{invData.health.finished_goods_available} pkts</div>
            </div>
          </div>

          <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200 text-xs font-bold text-slate-800">
              Inventory Risk Classification, Consumption Forecast &amp; Thresholds
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead className="bg-slate-50 text-slate-500">
                  <tr>
                    <th className="text-left px-3 py-2">Item</th>
                    <th className="text-right px-3 py-2">Available</th>
                    <th className="text-right px-3 py-2">Reorder Lvl</th>
                    <th className="text-left px-3 py-2">Days Remaining</th>
                    <th className="text-right px-3 py-2">Suggested Reorder</th>
                    <th className="text-left px-3 py-2">Risk</th>
                    <th className="text-right px-3 py-2">Thresholds</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {invData.items.map((it: any) => (
                    <tr key={it.inventory_item_id}>
                      <td className="px-3 py-2 font-medium">{it.item_name} <span className="text-[10px] text-slate-400">({it.item_code})</span></td>
                      <td className="px-3 py-2 text-right font-semibold">{it.available_stock} {it.unit}</td>
                      <td className="px-3 py-2 text-right">{it.reorder_level} {it.unit}</td>
                      <td className="px-3 py-2 text-slate-600">{it.days_remaining_display}</td>
                      <td className="px-3 py-2 text-right font-semibold text-emerald-700">
                        {it.suggested_reorder_quantity > 0 ? `${it.suggested_reorder_quantity} ${it.unit}` : "-"}
                      </td>
                      <td className="px-3 py-2">
                        <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                          it.risk_classification === "critical" ? "bg-red-100 text-red-700" :
                          it.risk_classification === "low" ? "bg-amber-100 text-amber-800" :
                          it.risk_classification === "overstocked" ? "bg-sky-100 text-sky-700" : "bg-emerald-100 text-emerald-700"
                        }`}>
                          {it.risk_classification}
                        </span>
                      </td>
                      <td className="px-3 py-2 text-right">
                        <button
                          onClick={() => setEditingThreshold({ ...it })}
                          className="inline-flex items-center gap-1 px-2 py-1 rounded border border-slate-200 hover:bg-slate-50 text-[11px]"
                        >
                          <Sliders size={11} /> Configure
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* 4. PRODUCTION INTELLIGENCE */}
      {/* ============================================================ */}
      {!loading && activeTab === "production" && prodData && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <div className="bg-white border border-slate-200 rounded-xl p-3">
              <div className="text-[11px] text-slate-500">Total Production Runs</div>
              <div className="text-lg font-bold text-slate-900">{prodData.kpis.total_runs}</div>
            </div>
            <div className="bg-white border border-slate-200 rounded-xl p-3">
              <div className="text-[11px] text-slate-500">Good Output</div>
              <div className="text-lg font-bold text-emerald-700">{prodData.kpis.actual_good_output} pkts</div>
            </div>
            <div className="bg-white border border-slate-200 rounded-xl p-3">
              <div className="text-[11px] text-slate-500">Average Yield</div>
              <div className="text-lg font-bold text-emerald-700">{prodData.kpis.average_yield_pct}%</div>
            </div>
            <div className="bg-white border border-slate-200 rounded-xl p-3">
              <div className="text-[11px] text-slate-500">Cost Per Good Packet</div>
              <div className="text-lg font-bold text-slate-900">{fmtINR(prodData.kpis.cost_per_unit)}</div>
            </div>
          </div>

          <div className="bg-white border border-slate-200 rounded-xl p-4">
            <h3 className="text-xs font-bold text-slate-700 uppercase mb-3">Planned vs Actual Good Output</h3>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={prodData.planned_vs_actual}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="work_order_number" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="planned_output" name="Planned" fill="#94a3b8" />
                  <Bar dataKey="good_output" name="Good Output" fill="#0f766e" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* 5. FINANCIAL HEALTH */}
      {/* ============================================================ */}
      {!loading && activeTab === "finance" && finData && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <div className="bg-white border border-slate-200 rounded-xl p-3">
              <div className="text-[11px] text-slate-500">Invoiced Sales (Incl. GST)</div>
              <div className="text-lg font-bold text-slate-900">{fmtINR(finData.revenue.total_invoiced_including_gst)}</div>
            </div>
            <div className="bg-white border border-slate-200 rounded-xl p-3">
              <div className="text-[11px] text-slate-500">Payments Received</div>
              <div className="text-lg font-bold text-emerald-700">{fmtINR(finData.collections.total_received)}</div>
            </div>
            <div className="bg-white border border-slate-200 rounded-xl p-3">
              <div className="text-[11px] text-slate-500">Collection Efficiency</div>
              <div className="text-lg font-bold text-emerald-700">{finData.business_health.collection_efficiency_pct}%</div>
            </div>
            <div className="bg-white border border-slate-200 rounded-xl p-3">
              <div className="text-[11px] text-slate-500">Est. Gross Contribution</div>
              <div className="text-lg font-bold text-emerald-700">{fmtINR(finData.business_health.estimated_gross_contribution)}</div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="bg-white border border-slate-200 rounded-xl p-4">
              <h3 className="text-xs font-bold text-slate-700 uppercase mb-3">Payment Method Breakdown</h3>
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={finData.collections.payment_method_breakdown} dataKey="amount" nameKey="method" cx="50%" cy="50%" outerRadius={75} label>
                      {finData.collections.payment_method_breakdown.map((_: any, i: number) => (
                        <Cell key={i} fill={COLORS[i % COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip formatter={(v: any) => fmtINR(v)} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-white border border-slate-200 rounded-xl p-4 space-y-2.5">
              <h3 className="text-xs font-bold text-slate-700 uppercase">Business Health &amp; Accounting Completeness</h3>
              <div className="flex justify-between text-xs"><span>Outstanding-to-Sales Ratio</span><span className="font-semibold">{finData.business_health.outstanding_to_sales_ratio_pct}%</span></div>
              <div className="flex justify-between text-xs"><span>Recorded Production Cost</span><span className="font-semibold">{fmtINR(finData.business_health.recorded_production_cost)}</span></div>
              <div className="flex justify-between text-xs"><span>Operating Expenses</span><span className="text-slate-400 italic">{finData.business_health.operating_expenses}</span></div>
              <div className="flex justify-between text-xs"><span>Supplier Payables</span><span className="text-slate-400 italic">{finData.business_health.supplier_payables}</span></div>
              <div className="flex justify-between text-xs"><span>Net Profit</span><span className="text-slate-400 italic">{finData.business_health.net_profit}</span></div>
            </div>
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* 6. ALERTS CENTER */}
      {/* ============================================================ */}
      {!loading && activeTab === "alerts" && alertsData && (
        <div className="space-y-4">
          <div className="bg-white border border-slate-200 rounded-xl p-4 flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <select value={alertStatus} onChange={(e) => setAlertStatus(e.target.value)} className="text-xs border border-slate-200 rounded-lg px-2.5 py-1.5">
                <option value="all">All Statuses</option>
                <option value="active">Active</option>
                <option value="acknowledged">Acknowledged</option>
                <option value="resolved">Resolved</option>
              </select>
              <select value={alertCategory} onChange={(e) => setAlertCategory(e.target.value)} className="text-xs border border-slate-200 rounded-lg px-2.5 py-1.5">
                <option value="all">All Categories</option>
                <option value="inventory">Inventory</option>
                <option value="production">Production</option>
                <option value="sales">Sales</option>
                <option value="finance">Finance</option>
              </select>
              <select value={alertPriority} onChange={(e) => setAlertPriority(e.target.value)} className="text-xs border border-slate-200 rounded-lg px-2.5 py-1.5">
                <option value="all">All Priorities</option>
                <option value="critical">Critical</option>
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
              </select>
              <div className="relative">
                <Search size={13} className="absolute left-2.5 top-2 text-slate-400" />
                <input
                  type="text"
                  placeholder="Search alerts..."
                  value={alertSearch}
                  onChange={(e) => setAlertSearch(e.target.value)}
                  className="pl-8 pr-3 py-1.5 text-xs border border-slate-200 rounded-lg"
                />
              </div>
            </div>

            {role !== "salesman" && (
              <button
                onClick={handleEvaluateAlerts}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg bg-emerald-700 text-white hover:bg-emerald-800"
              >
                <ShieldAlert size={13} /> Evaluate Alerts Now
              </button>
            )}
          </div>

          <div className="space-y-2.5">
            {alertsData.items.length === 0 ? (
              <div className="bg-white border border-slate-200 rounded-xl p-8 text-center text-xs text-slate-400">
                No alerts match the current filters.
              </div>
            ) : (
              alertsData.items.map((a: any) => (
                <div key={a.id} className="bg-white border border-slate-200 rounded-xl p-4 flex flex-wrap items-start justify-between gap-3">
                  <div className="space-y-1 max-w-2xl">
                    <div className="flex items-center gap-2">
                      <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                        a.priority === "critical" ? "bg-red-100 text-red-700" :
                        a.priority === "high" ? "bg-amber-100 text-amber-800" : "bg-sky-100 text-sky-700"
                      }`}>
                        {a.priority}
                      </span>
                      <span className="text-[10px] font-semibold uppercase text-slate-400">{a.category}</span>
                      <span className={`px-2 py-0.5 rounded text-[10px] font-semibold uppercase ${
                        a.status === "resolved" ? "bg-emerald-100 text-emerald-700" :
                        a.status === "acknowledged" ? "bg-slate-200 text-slate-700" : "bg-red-50 text-red-700"
                      }`}>
                        {a.status}
                      </span>
                    </div>
                    <div className="text-sm font-bold text-slate-900">{a.title}</div>
                    <div className="text-xs text-slate-600">{a.description}</div>
                    {a.suggested_action && (
                      <div className="text-[11px] text-emerald-700 font-medium">Suggested Action: {a.suggested_action}</div>
                    )}
                  </div>

                  {a.status !== "resolved" && role !== "salesman" && (
                    <div className="flex items-center gap-2">
                      {a.status === "active" && (
                        <button
                          onClick={() => handleAcknowledge(a.id)}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-semibold rounded-lg border border-slate-200 hover:bg-slate-50"
                        >
                          <Check size={12} /> Acknowledge
                        </button>
                      )}
                      <button
                        onClick={() => {
                          setResolvingAlert(a);
                          setResolutionNote("");
                        }}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-semibold rounded-lg bg-emerald-700 text-white hover:bg-emerald-800"
                      >
                        <CheckCircle2 size={12} /> Resolve
                      </button>
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {/* Resolve Alert Modal */}
      {resolvingAlert && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4">
          <form onSubmit={handleResolveSubmit} className="bg-white rounded-xl border border-slate-200 p-5 w-full max-w-md space-y-3 shadow-lg">
            <h3 className="text-sm font-bold text-slate-900">Resolve Alert #{resolvingAlert.id}</h3>
            <p className="text-xs text-slate-600">{resolvingAlert.title}</p>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Resolution Note (Required)</label>
              <textarea
                required
                minLength={3}
                rows={3}
                value={resolutionNote}
                onChange={(e) => setResolutionNote(e.target.value)}
                placeholder="Describe the corrective action taken..."
                className="w-full text-xs border border-slate-200 rounded-lg p-2.5"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setResolvingAlert(null)} className="px-3 py-1.5 text-xs rounded-lg border border-slate-200">
                Cancel
              </button>
              <button type="submit" className="px-3 py-1.5 text-xs font-semibold rounded-lg bg-emerald-700 text-white hover:bg-emerald-800">
                Confirm Resolution
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Edit Threshold Modal */}
      {editingThreshold && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4">
          <form onSubmit={handleThresholdSave} className="bg-white rounded-xl border border-slate-200 p-5 w-full max-w-md space-y-3 shadow-lg">
            <h3 className="text-sm font-bold text-slate-900">Configure Thresholds: {editingThreshold.item_name}</h3>
            <div className="grid grid-cols-2 gap-3">
              {[
                { key: "minimum_stock", label: "Minimum Stock" },
                { key: "reorder_level", label: "Reorder Level" },
                { key: "safety_stock", label: "Safety Stock" },
                { key: "maximum_stock", label: "Maximum Stock" },
              ].map((f) => (
                <div key={f.key}>
                  <label className="block text-[11px] font-semibold text-slate-600 mb-1">{f.label}</label>
                  <input
                    type="number"
                    step="0.001"
                    min="0"
                    value={editingThreshold[f.key]}
                    onChange={(e) => setEditingThreshold({ ...editingThreshold, [f.key]: e.target.value })}
                    className="w-full text-xs border border-slate-200 rounded-lg px-2.5 py-1.5"
                  />
                </div>
              ))}
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setEditingThreshold(null)} className="px-3 py-1.5 text-xs rounded-lg border border-slate-200">
                Cancel
              </button>
              <button type="submit" className="px-3 py-1.5 text-xs font-semibold rounded-lg bg-emerald-700 text-white hover:bg-emerald-800">
                Save Thresholds
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
