import React, { useState, useEffect, useCallback } from "react";
import {
  Boxes,
  Clock,
  Calendar,
  ShoppingBag,
  Receipt,
  Zap,
  RefreshCw,
  Plus,
  GitBranch,
  CheckCircle2,
  AlertTriangle,
  Play,
  RotateCcw,
  Award,
} from "lucide-react";
import { api } from "./api";
import { UserProfile, InventoryItemType, ProductItem, SupplierItem } from "./types";

export type OpsTabKey =
  | "batches"
  | "expiry"
  | "planning"
  | "purchase_planning"
  | "expenses_ap"
  | "automation";

interface OperationsWorkspaceProps {
  currentUser: UserProfile;
  initialTab?: OpsTabKey;
  inventory: InventoryItemType[];
  products: ProductItem[];
  suppliers: SupplierItem[];
  showToast: (msg: string, type?: "success" | "error") => void;
}

const fmtINR = (val: number | string | undefined | null) =>
  `₹${Number(val || 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export const OperationsWorkspace: React.FC<OperationsWorkspaceProps> = ({
  currentUser,
  initialTab = "batches",
  inventory,
  products,
  suppliers,
  showToast,
}) => {
  const role = currentUser.role;
  const [activeTab, setActiveTab] = useState<OpsTabKey>(initialTab);
  const [loading, setLoading] = useState<boolean>(false);

  // Data states
  const [batchesData, setBatchesData] = useState<any>(null);
  const [genealogyModal, setGenealogyModal] = useState<any>(null);
  const [expiryActions, setExpiryActions] = useState<any[]>([]);
  const [plans, setPlans] = useState<any[]>([]);
  const [calendarEvents, setCalendarEvents] = useState<any[]>([]);
  const [suggestions, setSuggestions] = useState<any[]>([]);
  const [supplierPerf, setSupplierPerf] = useState<any>(null);
  const [expenses, setExpenses] = useState<any[]>([]);
  const [supInvoices, setSupInvoices] = useState<any[]>([]);
  const [apAgeing, setApAgeing] = useState<any>(null);
  const [rules, setRules] = useState<any[]>([]);
  const [executions, setExecutions] = useState<any[]>([]);

  // Modals / Forms
  const [showNewBatch, setShowNewBatch] = useState(false);
  const [newBatch, setNewBatch] = useState({ batch_number: "", inventory_item_id: inventory[0]?.id || 1, initial_quantity: "50", expiry_date: "", unit_cost: "40" });
  const [showNewPlan, setShowNewPlan] = useState(false);
  const [newPlan, setNewPlan] = useState({ product_id: products[0]?.id || 1, target_quantity: "200", target_date: new Date().toISOString().slice(0, 10) });
  const [showNewExpense, setShowNewExpense] = useState(false);
  const [newExpense, setNewExpense] = useState({ category: "electricity", description: "", amount: "5000", payee_name: "" });

  useEffect(() => {
    setActiveTab(initialTab);
  }, [initialTab]);

  const canView = (tab: OpsTabKey): boolean => {
    if (role === "owner") return true;
    if (role === "admin") return true;
    if (role === "production") return ["batches", "expiry", "planning", "purchase_planning", "automation"].includes(tab);
    if (role === "accountant") return ["batches", "expiry", "purchase_planning", "expenses_ap", "automation"].includes(tab);
    return false;
  };

  const loadData = useCallback(async () => {
    if (!canView(activeTab)) return;
    setLoading(true);
    try {
      if (activeTab === "batches") {
        setBatchesData(await api.getBatches());
      } else if (activeTab === "expiry") {
        const [b, acts] = await Promise.all([api.getBatches(), api.getExpiryActions()]);
        setBatchesData(b);
        setExpiryActions(acts);
      } else if (activeTab === "planning") {
        const [pl, cal] = await Promise.all([api.getProductionPlans(), api.getProductionCalendar()]);
        setPlans(pl);
        setCalendarEvents(cal.events || []);
      } else if (activeTab === "purchase_planning") {
        const [sugs, perf] = await Promise.all([
          api.getPurchaseSuggestions("all"),
          role !== "production" ? api.getSupplierPerformance() : Promise.resolve(null),
        ]);
        setSuggestions(sugs);
        setSupplierPerf(perf);
      } else if (activeTab === "expenses_ap") {
        const [exps, invs, age] = await Promise.all([
          api.getOperatingExpenses(),
          api.getSupplierInvoices(),
          role === "owner" || role === "accountant" ? api.getSupplierApAgeing() : Promise.resolve(null),
        ]);
        setExpenses(exps);
        setSupInvoices(invs);
        setApAgeing(age);
      } else if (activeTab === "automation") {
        const [r, ex] = await Promise.all([api.getWorkflowRules(), api.getWorkflowExecutions()]);
        setRules(r);
        setExecutions(ex);
      }
    } catch (err: any) {
      showToast(err?.response?.data?.detail || "Failed to load Phase 8 module", "error");
    } finally {
      setLoading(false);
    }
  }, [activeTab, role]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleOpenGenealogy = async (batchId: number) => {
    try {
      setGenealogyModal(await api.getBatchGenealogy(batchId));
    } catch (err: any) {
      showToast(err?.response?.data?.detail || "Failed to load genealogy", "error");
    }
  };

  const handleCreateBatch = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createBatch({
        ...newBatch,
        inventory_item_id: Number(newBatch.inventory_item_id),
        initial_quantity: Number(newBatch.initial_quantity),
        unit_cost: Number(newBatch.unit_cost),
        expiry_date: newBatch.expiry_date || null,
      });
      showToast("Batch created", "success");
      setShowNewBatch(false);
      loadData();
    } catch (err: any) {
      showToast(err?.response?.data?.detail || "Failed to create batch", "error");
    }
  };

  const handleCreatePlan = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createProductionPlan({
        product_id: Number(newPlan.product_id),
        target_quantity: Number(newPlan.target_quantity),
        target_date: newPlan.target_date,
      });
      showToast("Production plan created with MRP calculation", "success");
      setShowNewPlan(false);
      loadData();
    } catch (err: any) {
      showToast(err?.response?.data?.detail || "Failed to create production plan", "error");
    }
  };

  const handleCreateExpense = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createOperatingExpense({
        ...newExpense,
        amount: Number(newExpense.amount),
        submit_for_approval: true,
      });
      showToast("Operating expense submitted for approval", "success");
      setShowNewExpense(false);
      loadData();
    } catch (err: any) {
      showToast(err?.response?.data?.detail || "Failed to create expense", "error");
    }
  };

  const tabs: { key: OpsTabKey; label: string; icon: React.ComponentType<any> }[] = [
    { key: "batches", label: "Batches & Genealogy", icon: Boxes },
    { key: "expiry", label: "Expiry & FEFO", icon: Clock },
    { key: "planning", label: "Production Planning", icon: Calendar },
    { key: "purchase_planning", label: "Purchase Planning & Suppliers", icon: ShoppingBag },
    { key: "expenses_ap", label: "Expenses & Supplier AP", icon: Receipt },
    { key: "automation", label: "Workflow Automation", icon: Zap },
  ].filter((t) => canView(t.key as OpsTabKey)) as any;

  return (
    <div className="space-y-4">
      <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-xs flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-slate-900 flex items-center gap-2">
            <Boxes size={20} className="text-emerald-700" />
            Manufacturing Operations, Planning &amp; Automation
          </h2>
          <p className="text-xs text-slate-500">
            Batch &amp; Lot Traceability, Shelf-Life FEFO, MRP Production Planning, Supplier Intelligence, Expenses/AP &amp; Rule Automation
          </p>
        </div>
        <button
          onClick={loadData}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg bg-emerald-700 text-white hover:bg-emerald-800"
        >
          <RefreshCw size={13} className={loading ? "animate-spin" : ""} /> Refresh
        </button>
      </div>

      <div className="flex items-center gap-1.5 overflow-x-auto pb-1">
        {tabs.map((t) => {
          const Icon = t.icon;
          const active = activeTab === t.key;
          return (
            <button
              key={t.key}
              onClick={() => setActiveTab(t.key)}
              className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold whitespace-nowrap ${
                active ? "bg-emerald-700 text-white" : "bg-white text-slate-600 border border-slate-200 hover:bg-slate-50"
              }`}
            >
              <Icon size={13} /> {t.label}
            </button>
          );
        })}
      </div>

      {/* 1. BATCHES & GENEALOGY */}
      {activeTab === "batches" && batchesData && (
        <div className="space-y-3">
          <div className="flex justify-end">
            {role !== "accountant" && (
              <button onClick={() => setShowNewBatch(true)} className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg bg-emerald-700 text-white">
                <Plus size={13} /> New Batch
              </button>
            )}
          </div>
          <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500">
                <tr>
                  <th className="text-left px-3 py-2">Batch #</th>
                  <th className="text-left px-3 py-2">Item</th>
                  <th className="text-left px-3 py-2">Expiry</th>
                  <th className="text-right px-3 py-2">Initial</th>
                  <th className="text-right px-3 py-2">Available</th>
                  <th className="text-left px-3 py-2">Status</th>
                  <th className="text-right px-3 py-2">Traceability</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {batchesData.items.length === 0 ? (
                  <tr><td colSpan={7} className="px-4 py-8 text-center text-slate-400">No inventory batches recorded yet.</td></tr>
                ) : (
                  batchesData.items.map((b: any) => (
                    <tr key={b.id}>
                      <td className="px-3 py-2 font-mono font-semibold text-emerald-700">{b.batch_number}</td>
                      <td className="px-3 py-2">{b.item_name}</td>
                      <td className="px-3 py-2">{b.expiry_date ? b.expiry_date.slice(0, 10) : "N/A"}</td>
                      <td className="px-3 py-2 text-right">{b.initial_quantity} {b.unit}</td>
                      <td className="px-3 py-2 text-right font-semibold">{b.available_quantity} {b.unit}</td>
                      <td className="px-3 py-2 capitalize">{b.batch_status.replace("_", " ")}</td>
                      <td className="px-3 py-2 text-right">
                        <button onClick={() => handleOpenGenealogy(b.id)} className="inline-flex items-center gap-1 px-2 py-1 rounded border border-slate-200 hover:bg-emerald-50 text-emerald-700 font-semibold">
                          <GitBranch size={11} /> Genealogy
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* 2. EXPIRY & FEFO */}
      {activeTab === "expiry" && batchesData && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            <div className="bg-white border border-red-200 rounded-xl p-3"><div className="text-[11px] text-red-600">Expired</div><div className="text-lg font-bold text-red-700">{batchesData.summary.expired_count}</div></div>
            <div className="bg-white border border-amber-200 rounded-xl p-3"><div className="text-[11px] text-amber-700">Expiring ≤ 7d</div><div className="text-lg font-bold text-amber-700">{batchesData.summary.expiring_7_days}</div></div>
            <div className="bg-white border border-slate-200 rounded-xl p-3"><div className="text-[11px] text-slate-500">Expiring ≤ 30d</div><div className="text-lg font-bold text-slate-900">{batchesData.summary.expiring_30_days}</div></div>
            <div className="bg-white border border-slate-200 rounded-xl p-3"><div className="text-[11px] text-slate-500">Qty at Risk</div><div className="text-lg font-bold text-slate-900">{batchesData.summary.total_quantity_at_risk}</div></div>
            <div className="bg-white border border-slate-200 rounded-xl p-3"><div className="text-[11px] text-slate-500">Value at Risk</div><div className="text-lg font-bold text-red-700">{fmtINR(batchesData.summary.estimated_value_at_risk)}</div></div>
          </div>

          <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200 text-xs font-bold text-slate-800">Quarantine &amp; Write-Off Actions</div>
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500">
                <tr>
                  <th className="text-left px-3 py-2">Batch #</th>
                  <th className="text-left px-3 py-2">Action</th>
                  <th className="text-right px-3 py-2">Qty</th>
                  <th className="text-left px-3 py-2">Reason</th>
                  <th className="text-left px-3 py-2">Status</th>
                  <th className="text-right px-3 py-2">Approval</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {expiryActions.length === 0 ? (
                  <tr><td colSpan={6} className="px-4 py-6 text-center text-slate-400">No quarantine/write-off actions recorded.</td></tr>
                ) : (
                  expiryActions.map((a: any) => (
                    <tr key={a.id}>
                      <td className="px-3 py-2 font-mono">{a.batch_number}</td>
                      <td className="px-3 py-2 capitalize">{a.action_type.replace("_", " ")}</td>
                      <td className="px-3 py-2 text-right">{a.quantity}</td>
                      <td className="px-3 py-2">{a.reason}</td>
                      <td className="px-3 py-2 capitalize">{a.approval_status}</td>
                      <td className="px-3 py-2 text-right">
                        {a.approval_status === "pending" && (role === "owner" || role === "admin") && (
                          <button
                            onClick={async () => { await api.approveExpiryAction(a.id, true); showToast("Expiry action approved", "success"); loadData(); }}
                            className="px-2 py-1 rounded bg-emerald-700 text-white text-[11px]"
                          >
                            Approve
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
      )}

      {/* 3. PRODUCTION PLANNING & CALENDAR */}
      {activeTab === "planning" && (
        <div className="space-y-4">
          <div className="flex justify-end">
            <button onClick={() => setShowNewPlan(true)} className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg bg-emerald-700 text-white">
              <Plus size={13} /> New Production Plan
            </button>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200 text-xs font-bold text-slate-800">Production Plans &amp; MRP Shortages</div>
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500">
                <tr>
                  <th className="text-left px-3 py-2">Plan #</th>
                  <th className="text-left px-3 py-2">Product</th>
                  <th className="text-right px-3 py-2">Target Qty</th>
                  <th className="text-left px-3 py-2">Target Date</th>
                  <th className="text-left px-3 py-2">Status</th>
                  <th className="text-right px-3 py-2">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {plans.map((p: any) => (
                  <tr key={p.id}>
                    <td className="px-3 py-2 font-mono font-semibold text-emerald-700">{p.plan_number}</td>
                    <td className="px-3 py-2">{p.product_name} {p.has_shortage && <span className="ml-1 text-[10px] text-red-600 font-bold">(Shortage)</span>}</td>
                    <td className="px-3 py-2 text-right">{p.target_quantity}</td>
                    <td className="px-3 py-2">{p.target_date.slice(0, 10)}</td>
                    <td className="px-3 py-2 capitalize">{p.status.replace("_", " ")}</td>
                    <td className="px-3 py-2 text-right space-x-1">
                      {p.status === "draft" && (role === "owner" || role === "admin") && (
                        <button onClick={async () => { await api.approveProductionPlan(p.id); showToast("Plan approved", "success"); loadData(); }} className="px-2 py-1 rounded bg-emerald-700 text-white text-[11px]">Approve</button>
                      )}
                      {p.status === "approved" && (
                        <>
                          <button onClick={async () => { await api.reservePlanMaterials(p.id); showToast("Materials reserved", "success"); loadData(); }} className="px-2 py-1 rounded border border-slate-200 text-[11px]">Reserve</button>
                          <button onClick={async () => { await api.convertPlanToWorkOrder(p.id); showToast("Converted to Work Order", "success"); loadData(); }} className="px-2 py-1 rounded bg-emerald-700 text-white text-[11px]">Convert to WO</button>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200 text-xs font-bold text-slate-800">Production Schedule Calendar</div>
            <div className="p-3 grid grid-cols-1 md:grid-cols-3 gap-2">
              {calendarEvents.map((ev: any, idx: number) => (
                <div key={idx} className="p-2.5 rounded-lg border border-slate-200 bg-slate-50 text-xs">
                  <div className="flex justify-between font-semibold"><span>{ev.reference}</span><span className="capitalize text-emerald-700">{ev.status}</span></div>
                  <div className="text-slate-600 mt-0.5">{ev.product_name} — {ev.target_quantity} pkts</div>
                  <div className="text-[10px] text-slate-400 mt-0.5">{ev.date.slice(0, 10)}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* 4. PURCHASE PLANNING & SUPPLIER PERFORMANCE */}
      {activeTab === "purchase_planning" && (
        <div className="space-y-4">
          <div className="flex justify-end">
            <button onClick={async () => { const r = await api.generatePurchaseSuggestions(); showToast(`Generated ${r.created_count} suggestions`, "success"); loadData(); }} className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg bg-emerald-700 text-white">
              <Play size={12} /> Generate MRP Purchase Suggestions
            </button>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200 text-xs font-bold text-slate-800">Purchase Suggestions</div>
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500">
                <tr>
                  <th className="text-left px-3 py-2">Suggestion #</th>
                  <th className="text-left px-3 py-2">Item</th>
                  <th className="text-right px-3 py-2">Eligible Stock</th>
                  <th className="text-right px-3 py-2">Recommended Qty</th>
                  <th className="text-left px-3 py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {suggestions.map((s: any) => (
                  <tr key={s.id}>
                    <td className="px-3 py-2 font-mono">{s.suggestion_number}</td>
                    <td className="px-3 py-2">{s.item_name}</td>
                    <td className="px-3 py-2 text-right">{s.available_eligible_stock} {s.unit}</td>
                    <td className="px-3 py-2 text-right font-semibold text-emerald-700">{s.recommended_quantity} {s.unit}</td>
                    <td className="px-3 py-2 capitalize">{s.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {supplierPerf && (
            <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
              <div className="px-4 py-3 border-b border-slate-200 flex justify-between items-center">
                <span className="text-xs font-bold text-slate-800 flex items-center gap-1.5"><Award size={14} className="text-emerald-700" /> Supplier Performance &amp; Scoring</span>
                <span className="text-[10px] text-slate-500">{supplierPerf.scoring_formula}</span>
              </div>
              <table className="w-full text-xs">
                <thead className="bg-slate-50 text-slate-500">
                  <tr>
                    <th className="text-left px-3 py-2">Supplier</th>
                    <th className="text-right px-3 py-2">POs</th>
                    <th className="text-right px-3 py-2">Total Value</th>
                    <th className="text-right px-3 py-2">Rejection %</th>
                    <th className="text-right px-3 py-2">Payable</th>
                    <th className="text-right px-3 py-2">Score</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {supplierPerf.suppliers.map((sp: any) => (
                    <tr key={sp.supplier_id}>
                      <td className="px-3 py-2 font-medium">{sp.name}</td>
                      <td className="px-3 py-2 text-right">{sp.total_purchase_orders}</td>
                      <td className="px-3 py-2 text-right">{fmtINR(sp.total_purchase_value)}</td>
                      <td className="px-3 py-2 text-right">{sp.quality_rejection_rate_pct}%</td>
                      <td className="px-3 py-2 text-right text-amber-700">{fmtINR(sp.outstanding_payable)}</td>
                      <td className="px-3 py-2 text-right font-bold text-emerald-700">{sp.score_display}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* 5. OPERATING EXPENSES & SUPPLIER AP */}
      {activeTab === "expenses_ap" && (
        <div className="space-y-4">
          <div className="flex justify-end">
            <button onClick={() => setShowNewExpense(true)} className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg bg-emerald-700 text-white">
              <Plus size={13} /> Record Expense
            </button>
          </div>

          <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200 text-xs font-bold text-slate-800">Operating Expenses</div>
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500">
                <tr>
                  <th className="text-left px-3 py-2">Expense #</th>
                  <th className="text-left px-3 py-2">Category</th>
                  <th className="text-left px-3 py-2">Payee</th>
                  <th className="text-right px-3 py-2">Total</th>
                  <th className="text-left px-3 py-2">Status</th>
                  <th className="text-right px-3 py-2">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {expenses.map((ex: any) => (
                  <tr key={ex.id}>
                    <td className="px-3 py-2 font-mono">{ex.expense_number}</td>
                    <td className="px-3 py-2 capitalize">{ex.category}</td>
                    <td className="px-3 py-2">{ex.payee_name}</td>
                    <td className="px-3 py-2 text-right font-semibold">{fmtINR(ex.total_amount)}</td>
                    <td className="px-3 py-2 capitalize">{ex.approval_status.replace("_", " ")}</td>
                    <td className="px-3 py-2 text-right space-x-1">
                      {ex.approval_status === "pending_approval" && (role === "owner" || role === "accountant") && (
                        <button onClick={async () => { await api.approveOperatingExpense(ex.id, true); showToast("Expense approved", "success"); loadData(); }} className="px-2 py-1 rounded bg-emerald-700 text-white text-[11px]">Approve</button>
                      )}
                      {ex.approval_status === "approved" && (role === "owner" || role === "accountant") && (
                        <button onClick={async () => { await api.markExpensePaid(ex.id); showToast("Expense marked paid", "success"); loadData(); }} className="px-2 py-1 rounded border border-slate-200 text-[11px]">Mark Paid</button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {apAgeing && (
            <div className="bg-white border border-slate-200 rounded-xl p-4">
              <div className="flex justify-between items-center mb-2">
                <span className="text-xs font-bold text-slate-800">Supplier Accounts Payable Ageing</span>
                <span className="text-xs font-bold text-amber-700">Total Payable: {fmtINR(apAgeing.total_outstanding)}</span>
              </div>
              <div className="grid grid-cols-5 gap-2 text-center text-xs">
                {Object.entries(apAgeing.summary).map(([k, v]: any) => (
                  <div key={k} className="p-2 rounded bg-slate-50 border border-slate-100">
                    <div className="text-[10px] uppercase text-slate-500">{k.replace(/_/g, " ")}</div>
                    <div className="font-bold text-slate-900 mt-0.5">{fmtINR(v)}</div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* 6. WORKFLOW AUTOMATION */}
      {activeTab === "automation" && (
        <div className="space-y-4">
          <div className="flex justify-end">
            <button onClick={async () => { const r = await api.evaluateWorkflows(); showToast(`Executed ${r.executed} workflow rules`, "success"); loadData(); }} className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg bg-emerald-700 text-white">
              <Play size={12} /> Evaluate Rules Now
            </button>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200 text-xs font-bold text-slate-800">Configured Automation Rules</div>
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500">
                <tr>
                  <th className="text-left px-3 py-2">Code</th>
                  <th className="text-left px-3 py-2">Rule Name</th>
                  <th className="text-left px-3 py-2">Category</th>
                  <th className="text-left px-3 py-2">Last Run</th>
                  <th className="text-right px-3 py-2">Enabled</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {rules.map((r: any) => (
                  <tr key={r.id}>
                    <td className="px-3 py-2 font-mono">{r.rule_code}</td>
                    <td className="px-3 py-2 font-medium">{r.name}</td>
                    <td className="px-3 py-2 capitalize">{r.category}</td>
                    <td className="px-3 py-2">{r.last_run_at ? r.last_run_at.slice(0, 19).replace("T", " ") : "Never"}</td>
                    <td className="px-3 py-2 text-right">
                      <button
                        disabled={role !== "owner"}
                        onClick={async () => { await api.toggleWorkflowRule(r.id, !r.is_enabled); loadData(); }}
                        className={`px-2 py-0.5 rounded text-[10px] font-bold ${r.is_enabled ? "bg-emerald-100 text-emerald-700" : "bg-slate-200 text-slate-600"}`}
                      >
                        {r.is_enabled ? "ENABLED" : "DISABLED"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200 text-xs font-bold text-slate-800">Recent Workflow Executions</div>
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500">
                <tr>
                  <th className="text-left px-3 py-2">Time</th>
                  <th className="text-left px-3 py-2">Rule</th>
                  <th className="text-left px-3 py-2">Status</th>
                  <th className="text-left px-3 py-2">Summary</th>
                  <th className="text-right px-3 py-2">Retry</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {executions.slice(0, 10).map((ex: any) => (
                  <tr key={ex.id}>
                    <td className="px-3 py-2">{ex.executed_at.slice(0, 19).replace("T", " ")}</td>
                    <td className="px-3 py-2 font-mono">{ex.rule_code}</td>
                    <td className="px-3 py-2 capitalize">{ex.status}</td>
                    <td className="px-3 py-2">{ex.summary}</td>
                    <td className="px-3 py-2 text-right">
                      {(role === "owner" || role === "admin") && (
                        <button onClick={async () => { await api.retryWorkflowExecution(ex.id); showToast("Retried rule", "success"); loadData(); }} className="inline-flex items-center gap-1 px-2 py-0.5 rounded border border-slate-200 text-[11px]">
                          <RotateCcw size={10} /> Retry
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Batch Genealogy Modal */}
      {genealogyModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl border border-slate-200 p-5 w-full max-w-2xl space-y-3 shadow-lg max-h-[85vh] overflow-y-auto">
            <div className="flex justify-between items-center">
              <h3 className="text-sm font-bold text-slate-900">Batch Genealogy: {genealogyModal.batch.batch_number}</h3>
              <button onClick={() => setGenealogyModal(null)} className="text-xs text-slate-500 hover:text-slate-800">Close</button>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 text-xs space-y-1">
              <div><strong>Item:</strong> {genealogyModal.batch.item_name} ({genealogyModal.batch.item_code})</div>
              <div><strong>Available:</strong> {genealogyModal.batch.available_quantity} / {genealogyModal.batch.initial_quantity} {genealogyModal.batch.unit}</div>
            </div>
            {genealogyModal.backward_traceability?.raw_batches_consumed?.length > 0 && (
              <div className="space-y-1">
                <div className="text-xs font-bold text-emerald-700">Backward Traceability (Raw Material Batches Consumed)</div>
                {genealogyModal.backward_traceability.raw_batches_consumed.map((r: any, idx: number) => (
                  <div key={idx} className="p-2 border border-slate-200 rounded text-xs flex justify-between">
                    <span>{r.raw_batch_number} — {r.item_name} ({r.supplier_name})</span>
                    <span className="font-semibold">{r.quantity_consumed}</span>
                  </div>
                ))}
              </div>
            )}
            {genealogyModal.forward_traceability?.length > 0 && (
              <div className="space-y-1">
                <div className="text-xs font-bold text-emerald-700">Forward Traceability (Finished Goods Manufactured)</div>
                {genealogyModal.forward_traceability.map((f: any, idx: number) => (
                  <div key={idx} className="p-2 border border-slate-200 rounded text-xs flex justify-between">
                    <span>{f.fg_batch_number} ({f.product_name}) via {f.work_order_number}</span>
                    <span className="font-semibold">Used: {f.quantity_consumed}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* New Batch Modal */}
      {showNewBatch && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4">
          <form onSubmit={handleCreateBatch} className="bg-white rounded-xl p-5 w-full max-w-md space-y-3">
            <h3 className="text-sm font-bold">Create Inventory Batch</h3>
            <input required placeholder="Batch Number (e.g. B-FLOUR-101)" value={newBatch.batch_number} onChange={(e) => setNewBatch({ ...newBatch, batch_number: e.target.value })} className="w-full text-xs border rounded-lg px-3 py-2" />
            <select value={newBatch.inventory_item_id} onChange={(e) => setNewBatch({ ...newBatch, inventory_item_id: Number(e.target.value) })} className="w-full text-xs border rounded-lg px-3 py-2">
              {inventory.map((it) => <option key={it.id} value={it.id}>{it.name} ({it.code})</option>)}
            </select>
            <input required type="number" step="0.001" placeholder="Initial Quantity" value={newBatch.initial_quantity} onChange={(e) => setNewBatch({ ...newBatch, initial_quantity: e.target.value })} className="w-full text-xs border rounded-lg px-3 py-2" />
            <input type="date" value={newBatch.expiry_date} onChange={(e) => setNewBatch({ ...newBatch, expiry_date: e.target.value })} className="w-full text-xs border rounded-lg px-3 py-2" />
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setShowNewBatch(false)} className="px-3 py-1.5 text-xs border rounded-lg">Cancel</button>
              <button type="submit" className="px-3 py-1.5 text-xs bg-emerald-700 text-white rounded-lg">Create</button>
            </div>
          </form>
        </div>
      )}

      {/* New Plan Modal */}
      {showNewPlan && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4">
          <form onSubmit={handleCreatePlan} className="bg-white rounded-xl p-5 w-full max-w-md space-y-3">
            <h3 className="text-sm font-bold">Create Production Plan</h3>
            <select value={newPlan.product_id} onChange={(e) => setNewPlan({ ...newPlan, product_id: Number(e.target.value) })} className="w-full text-xs border rounded-lg px-3 py-2">
              {products.map((p) => <option key={p.id} value={p.id}>{p.name} ({p.sku})</option>)}
            </select>
            <input required type="number" placeholder="Target Quantity" value={newPlan.target_quantity} onChange={(e) => setNewPlan({ ...newPlan, target_quantity: e.target.value })} className="w-full text-xs border rounded-lg px-3 py-2" />
            <input required type="date" value={newPlan.target_date} onChange={(e) => setNewPlan({ ...newPlan, target_date: e.target.value })} className="w-full text-xs border rounded-lg px-3 py-2" />
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setShowNewPlan(false)} className="px-3 py-1.5 text-xs border rounded-lg">Cancel</button>
              <button type="submit" className="px-3 py-1.5 text-xs bg-emerald-700 text-white rounded-lg">Create Plan</button>
            </div>
          </form>
        </div>
      )}

      {/* New Expense Modal */}
      {showNewExpense && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4">
          <form onSubmit={handleCreateExpense} className="bg-white rounded-xl p-5 w-full max-w-md space-y-3">
            <h3 className="text-sm font-bold">Record Operating Expense</h3>
            <select value={newExpense.category} onChange={(e) => setNewExpense({ ...newExpense, category: e.target.value })} className="w-full text-xs border rounded-lg px-3 py-2">
              {["labour", "electricity", "gas", "transportation", "maintenance", "packaging", "rent", "other"].map((c) => (
                <option key={c} value={c}>{c.toUpperCase()}</option>
              ))}
            </select>
            <input required placeholder="Payee Name" value={newExpense.payee_name} onChange={(e) => setNewExpense({ ...newExpense, payee_name: e.target.value })} className="w-full text-xs border rounded-lg px-3 py-2" />
            <input required type="number" step="0.01" placeholder="Amount (INR)" value={newExpense.amount} onChange={(e) => setNewExpense({ ...newExpense, amount: e.target.value })} className="w-full text-xs border rounded-lg px-3 py-2" />
            <input placeholder="Description" value={newExpense.description} onChange={(e) => setNewExpense({ ...newExpense, description: e.target.value })} className="w-full text-xs border rounded-lg px-3 py-2" />
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setShowNewExpense(false)} className="px-3 py-1.5 text-xs border rounded-lg">Cancel</button>
              <button type="submit" className="px-3 py-1.5 text-xs bg-emerald-700 text-white rounded-lg">Submit Expense</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
