import React, { useState, useEffect, useCallback, useMemo, Suspense, lazy } from "react";
import {
  LayoutDashboard,
  ShoppingCart,
  Factory,
  Package,
  FileBarChart,
  Users,
  Search,
  ArrowUpRight,
  Boxes,
  AlertTriangle,
  CheckCircle2,
  ShieldAlert,
  RefreshCw,
  LogOut,
  Tag,
  ShieldCheck,
  Check,
  X,
  Plus,
  Edit2,
  Trash2,
  History,
  TrendingDown,
  DollarSign,
  AlertCircle,
  Eye,
  Filter,
  Truck,
  ShoppingBag,
  Sliders,
  FileText,
  ChevronLeft,
  ChevronRight,
  Menu,
  Bell,
  ArrowUpDown,
  Home,
  CheckSquare,
  CreditCard,
  BarChart3,
  Download,
  Layers,
  Activity,
  Zap,
  Clock,
  Calendar,
  Receipt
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
const ProductionWorkspace = lazy(() => import("./ProductionWorkspace").then((m) => ({ default: m.ProductionWorkspace })));
const SalesWorkspace = lazy(() => import("./SalesWorkspace").then((m) => ({ default: m.SalesWorkspace })));
const PaymentsWorkspace = lazy(() => import("./PaymentsWorkspace").then((m) => ({ default: m.PaymentsWorkspace })));
const ReportsWorkspace = lazy(() => import("./ReportsWorkspace").then((m) => ({ default: m.ReportsWorkspace })));
const IntelligenceWorkspace = lazy(() => import("./IntelligenceWorkspace").then((m) => ({ default: m.IntelligenceWorkspace })));
const OperationsWorkspace = lazy(() => import("./OperationsWorkspace").then((m) => ({ default: m.OperationsWorkspace })));
import type { ReportViewKey } from "./ReportsWorkspace";
import type { OpsTabKey } from "./OperationsWorkspace";
import {
  UserProfile,
  ProductItem,
  CustomerItem,
  SupplierItem,
  PurchaseOrder,
  InventoryItemType,
  BOMItemType,
  StockLedgerEntry,
  StockBalanceEntry,
  AuditLogEntry,
  DashboardSummary,
  InventoryValuationSummaryType,
  LowStockItemType,
  UserRole
} from "./types";

const DEMO_USERS: { name: string; email: string; role: UserRole; title: string }[] = [
  { name: "Factory Owner", email: "owner@foodflow.local", role: "owner", title: "Business Owner" },
  { name: "Factory Admin", email: "admin@foodflow.local", role: "admin", title: "Factory Admin" },
  { name: "Salesman A", email: "salesman.a@foodflow.local", role: "salesman", title: "Field Sales Rep" },
  { name: "Salesman B", email: "salesman.b@foodflow.local", role: "salesman", title: "Field Sales Rep" },
  { name: "Production Supervisor", email: "production@foodflow.local", role: "production", title: "Floor Supervisor" },
  { name: "Senior Accountant", email: "accountant@foodflow.local", role: "accountant", title: "Internal Auditor" },
];

interface NavGroup {
  groupName: string;
  items: {
    label: string;
    icon: React.ComponentType<{ size?: number; className?: string }>;
    badge?: string;
  }[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    groupName: "Overview",
    items: [
      { label: "Dashboard", icon: LayoutDashboard },
      { label: "Business Intelligence", icon: Activity, badge: "Phase 7" },
      { label: "Business Alerts", icon: Bell },
    ],
  },
  {
    groupName: "Operations",
    items: [
      { label: "Sales & Orders", icon: ShoppingCart, badge: "Phase 4" },
      { label: "Payments & Ledger", icon: CreditCard, badge: "Phase 5" },
      { label: "Production", icon: Factory, badge: "Phase 3" },
      { label: "Purchases", icon: ShoppingBag, badge: "Phase 2" },
      { label: "Inventory", icon: Package },
      { label: "Adjustments", icon: Sliders, badge: "Phase 2" },
      { label: "Stock Ledger", icon: History },
    ],
  },
  {
    groupName: "Masters & Partners",
    items: [
      { label: "Suppliers", icon: Truck, badge: "Phase 2" },
      { label: "Products", icon: Tag },
      { label: "Customers", icon: Users },
      { label: "BOM Recipes", icon: Boxes },
    ],
  },
  {
    groupName: "Manufacturing & Automation",
    items: [
      { label: "Batches & Genealogy", icon: Boxes, badge: "Phase 8" },
      { label: "Expiry & FEFO", icon: Clock },
      { label: "Production Planning", icon: Calendar },
      { label: "Purchase Planning & Suppliers", icon: ShoppingBag },
      { label: "Expenses & Supplier AP", icon: Receipt },
      { label: "Workflow Automation", icon: Zap },
    ],
  },
  {
    groupName: "Reports & Analytics",
    items: [
      { label: "Reporting Dashboard", icon: BarChart3, badge: "Phase 6" },
      { label: "GST Reports", icon: Layers, badge: "Phase 6" },
      { label: "Sales Register", icon: ShoppingCart },
      { label: "Purchase Register", icon: ShoppingBag },
      { label: "Inventory Reports", icon: Package },
      { label: "Production Reports", icon: Factory },
      { label: "Receivables Reports", icon: CreditCard },
      { label: "Financial Summary", icon: DollarSign },
      { label: "Audit Reports", icon: ShieldAlert },
      { label: "Export Center", icon: Download, badge: "CSV/XLSX/PDF" },
    ],
  },
  {
    groupName: "Governance",
    items: [{ label: "Audit Trail", icon: FileBarChart }],
  },
];

export default function App() {
  const [activeTab, setActiveTab] = useState<string>("Dashboard");
  const [search, setSearch] = useState<string>("");
  const [sidebarCollapsed, setSidebarCollapsed] = useState<boolean>(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState<boolean>(false);
  const [notificationsOpen, setNotificationsOpen] = useState<boolean>(false);
  const [userDropdownOpen, setUserDropdownOpen] = useState<boolean>(false);

  const [currentUser, setCurrentUser] = useState<UserProfile | null>(null);
  const [token, setToken] = useState<string | null>(localStorage.getItem("foodflow_jwt"));
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [toast, setToast] = useState<{ msg: string; type: "success" | "error" } | null>(null);

  // Core Data
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [products, setProducts] = useState<ProductItem[]>([]);
  const [customers, setCustomers] = useState<CustomerItem[]>([]);
  const [suppliers, setSuppliers] = useState<SupplierItem[]>([]);
  const [purchases, setPurchases] = useState<PurchaseOrder[]>([]);
  const [inventory, setInventory] = useState<InventoryItemType[]>([]);
  const [valuationData, setValuationData] = useState<InventoryValuationSummaryType | null>(null);
  const [lowStockList, setLowStockList] = useState<LowStockItemType[]>([]);
  const [boms, setBoms] = useState<BOMItemType[]>([]);
  const [ledger, setLedger] = useState<StockLedgerEntry[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);
  const [accessDenied, setAccessDenied] = useState<boolean>(false);

  // Filters, Subtabs & Sorting
  const [invFilter, setInvFilter] = useState<string>("all");
  const [invSubTab, setInvSubTab] = useState<"balances" | "valuation" | "low_stock">("balances");
  const [purchaseFilter, setPurchaseFilter] = useState<string>("all");
  const [sortField, setSortField] = useState<string>("");
  const [sortAsc, setSortAsc] = useState<boolean>(true);
  const [currentPage, setCurrentPage] = useState<number>(1);
  const pageSize = 10;

  // Confirmation Dialog
  const [confirmDialog, setConfirmDialog] = useState<{
    isOpen: boolean;
    title: string;
    message: string;
    confirmText: string;
    onConfirm: () => void;
  } | null>(null);

  // Modals state
  const [showProductModal, setShowProductModal] = useState<boolean>(false);
  const [editingProduct, setEditingProduct] = useState<ProductItem | null>(null);
  const [productForm, setProductForm] = useState({
    sku: "",
    name: "",
    pack_size_g: 200,
    selling_price: "50.00",
    gst_rate: "5.00",
    hsn_code: "190590",
    category: "Traditional Snacks",
    unit: "Packet",
    description: "",
  });

  const [showCustomerModal, setShowCustomerModal] = useState<boolean>(false);
  const [editingCustomer, setEditingCustomer] = useState<CustomerItem | null>(null);
  const [customerForm, setCustomerForm] = useState({
    code: "",
    name: "",
    customer_type: "retailer",
    state: "Tamil Nadu",
    state_code: "33",
    gstin: "",
    address: "",
    contact_person: "",
    phone: "",
    email: "",
    city: "Chennai",
  });

  const [showSupplierModal, setShowSupplierModal] = useState<boolean>(false);
  const [editingSupplier, setEditingSupplier] = useState<SupplierItem | null>(null);
  const [supplierForm, setSupplierForm] = useState({
    code: "",
    name: "",
    contact_person: "",
    phone: "",
    email: "",
    address: "",
    city: "Coimbatore",
    state: "Tamil Nadu",
    gstin: "",
    payment_terms: "Net 30",
  });
  const [selectedSupplierForHistory, setSelectedSupplierForHistory] = useState<SupplierItem | null>(null);
  const [supplierHistoryList, setSupplierHistoryList] = useState<PurchaseOrder[]>([]);

  const [showPurchaseModal, setShowPurchaseModal] = useState<boolean>(false);
  const [purchaseForm, setPurchaseForm] = useState<{
    purchase_number: string;
    supplier_id: number;
    supplier_invoice_no: string;
    purchase_date: string;
    notes: string;
    items: {
      inventory_item_id: number;
      quantity: string;
      unit: string;
      unit_rate: string;
      tax_pct: string;
    }[];
  }>({
    purchase_number: `PO-${Date.now().toString().slice(-6)}`,
    supplier_id: 0,
    supplier_invoice_no: "",
    purchase_date: new Date().toISOString().slice(0, 10),
    notes: "",
    items: [{ inventory_item_id: 0, quantity: "60.000", unit: "kg", unit_rate: "45.00", tax_pct: "5.00" }],
  });
  const [selectedPurchaseDetails, setSelectedPurchaseDetails] = useState<PurchaseOrder | null>(null);

  const [showAdjustmentModal, setShowAdjustmentModal] = useState<boolean>(false);
  const [adjustmentForm, setAdjustmentForm] = useState({
    inventory_item_id: 0,
    adjustment_type: "positive",
    quantity: "1.000",
    unit: "kg",
    reason: "Stock audit discrepancy",
    notes: "",
  });

  const [showInventoryModal, setShowInventoryModal] = useState<boolean>(false);
  const [invForm, setInvForm] = useState({
    code: "",
    name: "",
    category: "raw_material",
    base_unit: "kg",
    reorder_level: "10.000",
    opening_quantity: "0.000",
    opening_unit_cost: "0.0000",
  });

  const [showBOMModal, setShowBOMModal] = useState<boolean>(false);
  const [bomForm, setBomForm] = useState<{
    product_id: number;
    version: number;
    batch_yield_packets: number;
    items: { inventory_item_id: number; quantity: string; unit: string }[];
  }>({
    product_id: 0,
    version: 1,
    batch_yield_packets: 200,
    items: [{ inventory_item_id: 0, quantity: "10.000", unit: "kg" }],
  });

  const showToast = (msg: string, type: "success" | "error" = "success") => {
    setToast({ msg, type });
    setTimeout(() => setToast(null), 3500);
  };

  const loginAs = async (email: string, password = "Foodflow@123") => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const data = await api.login(email, password);
      localStorage.setItem("foodflow_jwt", data.access_token);
      setToken(data.access_token);
      const profile = await api.getProfile();
      setCurrentUser(profile);
      setApiOnline(true);
      showToast(`Switched active session to ${profile.full_name} (${profile.role.toUpperCase()})`);
      setUserDropdownOpen(false);
    } catch (err: any) {
      console.error(err);
      setErrorMsg(err.response?.data?.detail || "Authentication failed");
      showToast("Login failed", "error");
    } finally {
      setLoading(false);
    }
  };

  const checkHealth = async () => {
    try {
      await api.checkHealth();
      setApiOnline(true);
    } catch {
      setApiOnline(false);
    }
  };

  const loadData = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setAccessDenied(false);
    setErrorMsg(null);

    try {
      const s = await api.getDashboardSummary().catch(() => null);
      if (s) setSummary(s);

      const [invList, suppList] = await Promise.all([
        api.getInventoryItems().catch(() => []),
        api.getSuppliers().catch(() => [])
      ]);
      setInventory(invList);
      setSuppliers(suppList);

      if (activeTab === "Dashboard") {
        const [p, c, b, a] = await Promise.all([
          api.getProducts().catch(() => []),
          api.getCustomers().catch(() => []),
          api.getBOMs().catch(() => []),
          api.getDashboardActivity(10).catch(() => []),
        ]);
        setProducts(p);
        setCustomers(c);
        setBoms(b);
        setAuditLogs(a);
      } else if (activeTab === "Production") {
        const [p, b, i] = await Promise.all([
          api.getProducts().catch(() => []),
          api.getBOMs().catch(() => []),
          api.getInventoryItems().catch(() => [])
        ]);
        setProducts(p);
        setBoms(b);
        setInventory(i);
      } else if (activeTab === "Purchases") {
        const res = await api.getPurchases(undefined, purchaseFilter === "all" ? "" : purchaseFilter, search);
        setPurchases(res);
      } else if (activeTab === "Suppliers") {
        const res = await api.getSuppliers(search);
        setSuppliers(res);
      } else if (activeTab === "Inventory") {
        const [items, val, low] = await Promise.all([
          api.getInventoryItems(search, invFilter === "all" ? "" : invFilter),
          api.getInventoryValuation().catch(() => null),
          api.getLowStockItems().catch(() => [])
        ]);
        setInventory(items);
        if (val) setValuationData(val);
        setLowStockList(low);
      } else if (activeTab === "Adjustments" || activeTab === "Stock Ledger") {
        const res = await api.getStockLedger();
        setLedger(res);
      } else if (activeTab === "Products") {
        const res = await api.getProducts(search);
        setProducts(res);
      } else if (activeTab === "Customers") {
        const res = await api.getCustomers(search);
        setCustomers(res);
      } else if (activeTab === "BOM Recipes") {
        const [b, p] = await Promise.all([
          api.getBOMs(),
          api.getProducts(),
        ]);
        setBoms(b);
        setProducts(p);
      } else if (activeTab === "Audit Trail") {
        const res = await api.getAuditLogs();
        setAuditLogs(res);
      }
    } catch (e: any) {
      if (e.response?.status === 403) {
        setAccessDenied(true);
      } else {
        console.error(e);
        setErrorMsg("Failed to communicate with API server");
      }
    } finally {
      setLoading(false);
    }
  }, [token, activeTab, search, invFilter, purchaseFilter]);

  useEffect(() => {
    checkHealth();
    if (token) {
      api.getProfile()
        .then((u) => {
          setCurrentUser(u);
          setApiOnline(true);
        })
        .catch(() => {
          loginAs("owner@foodflow.local");
        });
    } else {
      loginAs("owner@foodflow.local");
    }
  }, []);

  useEffect(() => {
    if (token) {
      loadData();
    }
    setCurrentPage(1);
  }, [token, activeTab, invFilter, purchaseFilter, loadData]);

  // Handle ESC key to close modals
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setShowProductModal(false);
        setShowCustomerModal(false);
        setShowSupplierModal(false);
        setShowPurchaseModal(false);
        setSelectedPurchaseDetails(null);
        setSelectedSupplierForHistory(null);
        setShowAdjustmentModal(false);
        setShowInventoryModal(false);
        setShowBOMModal(false);
        setConfirmDialog(null);
        setUserDropdownOpen(false);
        setNotificationsOpen(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  // Time-based personalized greeting
  const greeting = useMemo(() => {
    const hour = new Date().getHours();
    if (hour < 12) return "Good morning";
    if (hour < 17) return "Good afternoon";
    return "Good evening";
  }, []);

  // Action handlers
  const handleSaveSupplier = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    try {
      if (editingSupplier) {
        await api.updateSupplier(editingSupplier.id, supplierForm);
        showToast("Supplier updated successfully!");
      } else {
        await api.createSupplier(supplierForm);
        showToast("Supplier registered successfully!");
      }
      setShowSupplierModal(false);
      setEditingSupplier(null);
      loadData();
    } catch (err: any) {
      showToast(err.response?.data?.detail || "Failed to save supplier", "error");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleToggleSupplier = (s: SupplierItem) => {
    setConfirmDialog({
      isOpen: true,
      title: s.is_active ? "Deactivate Supplier?" : "Activate Supplier?",
      message: `Are you sure you want to ${s.is_active ? "deactivate" : "activate"} ${s.name}?`,
      confirmText: s.is_active ? "Deactivate" : "Activate",
      onConfirm: async () => {
        try {
          await api.toggleSupplierStatus(s.id, !s.is_active);
          showToast(`Supplier ${s.name} status updated!`);
          loadData();
        } catch (err: any) {
          showToast(err.response?.data?.detail || "Status toggle failed", "error");
        } finally {
          setConfirmDialog(null);
        }
      },
    });
  };

  const handleViewSupplierHistory = async (s: SupplierItem) => {
    setSelectedSupplierForHistory(s);
    try {
      const history = await api.getSupplierHistory(s.id);
      setSupplierHistoryList(history);
    } catch {
      showToast("Failed to fetch supplier history", "error");
    }
  };

  const handleSavePurchase = async (confirmImmediately = false) => {
    if (!purchaseForm.supplier_id || purchaseForm.items.length === 0) {
      showToast("Please select a supplier and add at least one line item", "error");
      return;
    }
    setIsSubmitting(true);
    try {
      const po = await api.createPurchase({
        purchase_number: purchaseForm.purchase_number,
        supplier_id: Number(purchaseForm.supplier_id),
        supplier_invoice_no: purchaseForm.supplier_invoice_no,
        purchase_date: new Date(purchaseForm.purchase_date).toISOString(),
        notes: purchaseForm.notes,
        items: purchaseForm.items.map((it) => ({
          inventory_item_id: Number(it.inventory_item_id),
          quantity: it.quantity,
          unit: it.unit,
          unit_rate: it.unit_rate,
          tax_pct: it.tax_pct,
        })),
      });

      if (confirmImmediately) {
        await api.confirmPurchase(po.id);
        showToast(`Purchase Order ${po.purchase_number} saved & confirmed! Stock posted!`);
      } else {
        showToast(`Purchase Order ${po.purchase_number} created as draft!`);
      }

      setShowPurchaseModal(false);
      loadData();
    } catch (err: any) {
      showToast(err.response?.data?.detail || "Failed to create purchase", "error");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleConfirmExistingPurchase = (poId: number, poNum: string) => {
    setConfirmDialog({
      isOpen: true,
      title: "Confirm Purchase Order & Post Stock?",
      message: `Confirming ${poNum} will permanently record stock receipts in the Stock Ledger and recalculate the Weighted Average Cost (WAC). This action cannot be reversed.`,
      confirmText: "Yes, Confirm & Post Stock",
      onConfirm: async () => {
        try {
          await api.confirmPurchase(poId);
          showToast(`Purchase Order ${poNum} confirmed! Stock updated!`);
          if (selectedPurchaseDetails && selectedPurchaseDetails.id === poId) {
            const refreshed = await api.getPurchase(poId);
            setSelectedPurchaseDetails(refreshed);
          }
          loadData();
        } catch (err: any) {
          showToast(err.response?.data?.detail || "Failed to confirm purchase", "error");
        } finally {
          setConfirmDialog(null);
        }
      },
    });
  };

  const handleSaveAdjustment = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    try {
      await api.createStockAdjustment({
        inventory_item_id: Number(adjustmentForm.inventory_item_id),
        adjustment_type: adjustmentForm.adjustment_type,
        quantity: adjustmentForm.quantity,
        unit: adjustmentForm.unit,
        reason: adjustmentForm.reason,
        notes: adjustmentForm.notes,
      });
      showToast("Stock adjustment posted and ledger movement recorded!");
      setShowAdjustmentModal(false);
      loadData();
    } catch (err: any) {
      showToast(err.response?.data?.detail || "Adjustment failed", "error");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleSaveProduct = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    try {
      if (editingProduct) {
        await api.updateProduct(editingProduct.id, productForm);
        showToast("Product updated successfully!");
      } else {
        await api.createProduct(productForm);
        showToast("Product created successfully!");
      }
      setShowProductModal(false);
      setEditingProduct(null);
      loadData();
    } catch (err: any) {
      showToast(err.response?.data?.detail || "Failed to save product", "error");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleToggleProduct = (p: ProductItem) => {
    setConfirmDialog({
      isOpen: true,
      title: p.is_active ? "Deactivate Product?" : "Activate Product?",
      message: `Are you sure you want to ${p.is_active ? "deactivate" : "activate"} ${p.name}?`,
      confirmText: p.is_active ? "Deactivate" : "Activate",
      onConfirm: async () => {
        try {
          await api.toggleProductStatus(p.id, !p.is_active);
          showToast(`Product ${p.name} status updated!`);
          loadData();
        } catch (err: any) {
          showToast(err.response?.data?.detail || "Status toggle failed", "error");
        } finally {
          setConfirmDialog(null);
        }
      },
    });
  };

  const handleSaveCustomer = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    try {
      if (editingCustomer) {
        await api.updateCustomer(editingCustomer.id, customerForm);
        showToast("Customer updated successfully!");
      } else {
        await api.createCustomer(customerForm);
        showToast("Customer registered successfully!");
      }
      setShowCustomerModal(false);
      setEditingCustomer(null);
      loadData();
    } catch (err: any) {
      showToast(err.response?.data?.detail || "Failed to save customer", "error");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleToggleCustomer = (c: CustomerItem) => {
    setConfirmDialog({
      isOpen: true,
      title: c.is_active ? "Deactivate Customer?" : "Activate Customer?",
      message: `Are you sure you want to ${c.is_active ? "deactivate" : "activate"} ${c.name}?`,
      confirmText: c.is_active ? "Deactivate" : "Activate",
      onConfirm: async () => {
        try {
          await api.toggleCustomerStatus(c.id, !c.is_active);
          showToast(`Customer ${c.name} status updated!`);
          loadData();
        } catch (err: any) {
          showToast(err.response?.data?.detail || "Status toggle failed", "error");
        } finally {
          setConfirmDialog(null);
        }
      },
    });
  };

  const handleSaveInventory = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    try {
      await api.createInventoryItem(invForm);
      showToast("Inventory Item & Opening Ledger entry created!");
      setShowInventoryModal(false);
      loadData();
    } catch (err: any) {
      showToast(err.response?.data?.detail || "Failed to create inventory item", "error");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleSaveBOM = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    try {
      await api.createBOM({
        product_id: Number(bomForm.product_id),
        version: Number(bomForm.version),
        batch_yield_packets: Number(bomForm.batch_yield_packets),
        items: bomForm.items.map((i) => ({
          inventory_item_id: Number(i.inventory_item_id),
          quantity: i.quantity,
          unit: i.unit,
        })),
      });
      showToast("BOM recipe registered successfully!");
      setShowBOMModal(false);
      loadData();
    } catch (err: any) {
      showToast(err.response?.data?.detail || "Failed to save BOM", "error");
    } finally {
      setIsSubmitting(false);
    }
  };

  const initials = currentUser
    ? currentUser.full_name
        .split(" ")
        .map((n) => n[0])
        .join("")
        .toUpperCase()
        .slice(0, 2)
    : "FF";

  const isPurchasingAdmin = currentUser?.role === "owner" || currentUser?.role === "admin";
  const isManager = currentUser?.role === "owner" || currentUser?.role === "admin";
  const isProductionStaff = currentUser?.role === "owner" || currentUser?.role === "admin" || currentUser?.role === "production";

  // Recharts Chart Data
  const chartData = inventory.slice(0, 6).map((item) => ({
    name: `${item.name} (${item.base_unit})`,
    qty: Number(item.quantity || 0),
  }));

  const pieData = [
    { name: "Raw Materials", value: summary?.raw_materials_count || 3, color: "#0f766e" },
    { name: "Packaging", value: summary?.packaging_count || 2, color: "#f59e0b" },
    { name: "Finished Goods", value: 1, color: "#10b981" },
  ];

  // Calculated totals for Purchase Form
  const calculatedSubtotal = purchaseForm.items.reduce((sum, line) => {
    const q = Number(line.quantity) || 0;
    const r = Number(line.unit_rate) || 0;
    return sum + q * r;
  }, 0);

  const calculatedTax = purchaseForm.items.reduce((sum, line) => {
    const q = Number(line.quantity) || 0;
    const r = Number(line.unit_rate) || 0;
    const t = Number(line.tax_pct) || 0;
    return sum + (q * r * t) / 100;
  }, 0);

  const calculatedTotal = calculatedSubtotal + calculatedTax;

  // Sorting helper
  const handleSort = (field: string) => {
    if (sortField === field) {
      setSortAsc(!sortAsc);
    } else {
      setSortField(field);
      setSortAsc(true);
    }
  };

  return (
    <div className="app">
      {/* Toast Notification Container */}
      {toast && (
        <div className="toast-container">
          <div className={`toast-item ${toast.type}`}>
            {toast.type === "success" ? <CheckCircle2 size={16} /> : <AlertTriangle size={16} />}
            <span>{toast.msg}</span>
          </div>
        </div>
      )}

      {/* Confirmation Modal Dialog */}
      {confirmDialog && confirmDialog.isOpen && (
        <div className="modal-overlay">
          <div className="confirm-box">
            <div className="confirm-icon">
              <AlertTriangle size={24} />
            </div>
            <h3 style={{ margin: "0 0 8px", fontSize: 17, color: "#0f172a" }}>{confirmDialog.title}</h3>
            <p style={{ margin: "0 0 20px", fontSize: 13, color: "#64748b", lineHeight: 1.5 }}>
              {confirmDialog.message}
            </p>
            <div style={{ display: "flex", justifyContent: "center", gap: 10 }}>
              <button className="btn-secondary" onClick={() => setConfirmDialog(null)}>
                Cancel
              </button>
              <button className="btn-primary" onClick={confirmDialog.onConfirm}>
                {confirmDialog.confirmText}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Mobile Drawer Overlay */}
      <div
        className={`sidebar-overlay ${mobileMenuOpen ? "active" : ""}`}
        onClick={() => setMobileMenuOpen(false)}
      />

      {/* SIDEBAR NAVIGATION */}
      <aside className={`sidebar ${sidebarCollapsed ? "collapsed" : ""} ${mobileMenuOpen ? "mobile-open" : ""}`}>
        <div className="sidebar-header">
          <div
            className="brand"
            onClick={() => {
              setActiveTab("Dashboard");
              setMobileMenuOpen(false);
            }}
          >
            <div className="brandmark">F</div>
            {!sidebarCollapsed && (
              <div className="brand-info">
                <b>FOODFLOW</b>
                <small>MANUFACTURING ERP</small>
              </div>
            )}
          </div>
          <button
            className="sidebar-toggle-btn"
            onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
            title={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {sidebarCollapsed ? <ChevronRight size={14} /> : <ChevronLeft size={14} />}
          </button>
        </div>

        <div className="workspace-badge">
          <span className="dot" />
          <span>Tiruchirappalli Snacks</span>
        </div>

        {/* Navigation Groups */}
        <div className="nav-section">
          {NAV_GROUPS.map((group) => (
            <div key={group.groupName}>
              <p className="nav-group-title">{group.groupName}</p>
              {group.items.map(({ label, icon: Icon, badge }) => (
                <button
                  key={label}
                  className={`navitem ${activeTab === label ? "selected" : ""}`}
                  onClick={() => {
                    setActiveTab(label);
                    setSearch("");
                    setMobileMenuOpen(false);
                  }}
                  title={label}
                >
                  <Icon size={17} />
                  <span>{label}</span>
                  {badge && <span className="count-tag">{badge}</span>}
                </button>
              ))}
            </div>
          ))}
        </div>

        {/* Demo Account Switcher inside Sidebar */}
        {!sidebarCollapsed && (
          <div style={{ padding: "0 12px" }}>
            <div className="role-switcher-card">
              <div className="role-switcher-title">
                <ShieldCheck size={13} /> DEMO ROLE SWITCHER
              </div>
              <div className="role-buttons">
                {DEMO_USERS.map((u) => (
                  <button
                    key={u.email}
                    className={`role-btn ${currentUser?.email === u.email ? "active" : ""}`}
                    onClick={() => loginAs(u.email)}
                    title={u.title}
                  >
                    <span style={{ fontSize: 11 }}>{u.name}</span>
                    <span className="role-btn-badge">{u.role}</span>
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}

        <div className="sidebar-footer">
          <div className="user-profile-widget">
            <div className="avatar">{initials}</div>
            <div className="userinfo-text">
              <b>{currentUser?.full_name || "Factory User"}</b>
              <small>{currentUser?.role?.toUpperCase() || "OPERATOR"}</small>
            </div>
            {!sidebarCollapsed && (
              <button
                className="btn-close-modal"
                title="Log out"
                onClick={() => {
                  localStorage.removeItem("foodflow_jwt");
                  setToken(null);
                  setCurrentUser(null);
                }}
              >
                <LogOut size={14} />
              </button>
            )}
          </div>
        </div>
      </aside>

      {/* MAIN CONTAINER */}
      <main className="main">
        {/* HEADER BAR */}
        <header>
          <div className="header-left">
            <button
              className="mobile-menu-btn"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open navigation menu"
            >
              <Menu size={18} />
            </button>

            <div className="breadcrumbs">
              <Home size={14} />
              <span className="sep">/</span>
              <span>Workspace</span>
              <span className="sep">/</span>
              <b>{activeTab}</b>
            </div>
          </div>

          <div className="header-right">
            <div className="search-input-wrap">
              <Search size={15} />
              <input
                placeholder={`Search ${activeTab.toLowerCase()}...`}
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
              <span className="kbd-shortcut">Ctrl K</span>
            </div>

            <div className={`connection-pill ${apiOnline ? "" : "offline"}`}>
              <span className="dot" />
              <span>{apiOnline ? "FastAPI Online" : "Connecting..."}</span>
            </div>

            {/* Notification Bell */}
            <button
              className="icon-action-btn"
              title="System Alerts"
              onClick={() => setNotificationsOpen(!notificationsOpen)}
            >
              <Bell size={16} />
              {lowStockList.length > 0 && <span className="notification-count">{lowStockList.length}</span>}
            </button>

            {/* Refresh Button */}
            <button
              className="icon-action-btn"
              title="Refresh Server Data"
              onClick={() => loadData()}
              disabled={loading}
            >
              <RefreshCw size={15} className={loading ? "spin" : ""} />
            </button>

            {/* User Dropdown Avatar */}
            <div style={{ position: "relative" }}>
              <div
                className="avatar"
                style={{ cursor: "pointer" }}
                onClick={() => setUserDropdownOpen(!userDropdownOpen)}
                title={`Active: ${currentUser?.full_name}`}
              >
                {initials}
              </div>

              {userDropdownOpen && (
                <div
                  style={{
                    position: "absolute",
                    right: 0,
                    top: "42px",
                    width: "220px",
                    background: "#ffffff",
                    border: "1px solid #e2e8f0",
                    borderRadius: "8px",
                    boxShadow: "0 10px 15px -3px rgba(0,0,0,0.1)",
                    zIndex: 60,
                    padding: "10px",
                  }}
                >
                  <div style={{ paddingBottom: 8, borderBottom: "1px solid #f1f5f9" }}>
                    <b style={{ fontSize: 13, display: "block" }}>{currentUser?.full_name}</b>
                    <small style={{ fontSize: 11, color: "#64748b" }}>{currentUser?.email}</small>
                    <div style={{ marginTop: 4 }}>
                      <span className="role-badge-pill">{currentUser?.role}</span>
                    </div>
                  </div>
                  <div style={{ paddingTop: 8 }}>
                    <button
                      className="btn-secondary"
                      style={{ width: "100%", justifyContent: "center", fontSize: 12, padding: "6px" }}
                      onClick={() => {
                        localStorage.removeItem("foodflow_jwt");
                        setToken(null);
                        setCurrentUser(null);
                        setUserDropdownOpen(false);
                      }}
                    >
                      <LogOut size={13} /> Sign Out
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </header>

        {/* CONTENT */}
        <section className="content">
          {/* PAGE BANNER */}
          <div className="page-header">
            <div className="page-header-text">
              <h1>
                {activeTab === "Dashboard"
                  ? `${greeting}, ${currentUser?.full_name || "Factory User"} 👋`
                  : activeTab}
              </h1>
              <p>
                Tiruchirappalli Snacks Facility • Packaged Foods Division
                <span className="role-badge-pill">{currentUser?.role || "guest"}</span>
              </p>
            </div>

            <div className="header-action-group">
              {activeTab === "Purchases" && isPurchasingAdmin && (
                <button
                  className="btn-primary"
                  onClick={() => {
                    setPurchaseForm({
                      purchase_number: `PO-${Date.now().toString().slice(-6)}`,
                      supplier_id: suppliers[0]?.id || 0,
                      supplier_invoice_no: "",
                      purchase_date: new Date().toISOString().slice(0, 10),
                      notes: "",
                      items: [{
                        inventory_item_id: inventory[0]?.id || 0,
                        quantity: "60.000",
                        unit: inventory[0]?.base_unit || "kg",
                        unit_rate: "45.00",
                        tax_pct: "5.00"
                      }],
                    });
                    setShowPurchaseModal(true);
                  }}
                >
                  <Plus size={15} /> Create Purchase Order
                </button>
              )}

              {activeTab === "Suppliers" && isPurchasingAdmin && (
                <button
                  className="btn-primary"
                  onClick={() => {
                    setEditingSupplier(null);
                    setSupplierForm({
                      code: "",
                      name: "",
                      contact_person: "",
                      phone: "",
                      email: "",
                      address: "",
                      city: "Coimbatore",
                      state: "Tamil Nadu",
                      gstin: "",
                      payment_terms: "Net 30",
                    });
                    setShowSupplierModal(true);
                  }}
                >
                  <Plus size={15} /> Add Supplier
                </button>
              )}

              {activeTab === "Adjustments" && isPurchasingAdmin && (
                <button
                  className="btn-primary"
                  onClick={() => {
                    setAdjustmentForm({
                      inventory_item_id: inventory[0]?.id || 0,
                      adjustment_type: "positive",
                      quantity: "1.000",
                      unit: inventory[0]?.base_unit || "kg",
                      reason: "Physical inventory count variance",
                      notes: "",
                    });
                    setShowAdjustmentModal(true);
                  }}
                >
                  <Sliders size={15} /> New Stock Adjustment
                </button>
              )}

              {activeTab === "Inventory" && isManager && (
                <button
                  className="btn-primary"
                  onClick={() => setShowInventoryModal(true)}
                >
                  <Plus size={15} /> Add Item & Opening Stock
                </button>
              )}

              {activeTab === "Products" && isManager && (
                <button
                  className="btn-primary"
                  onClick={() => {
                    setEditingProduct(null);
                    setProductForm({
                      sku: "",
                      name: "",
                      pack_size_g: 200,
                      selling_price: "50.00",
                      gst_rate: "5.00",
                      hsn_code: "190590",
                      category: "Traditional Snacks",
                      unit: "Packet",
                      description: "",
                    });
                    setShowProductModal(true);
                  }}
                >
                  <Plus size={15} /> Add Finished Product
                </button>
              )}

              {activeTab === "Customers" && isManager && (
                <button
                  className="btn-primary"
                  onClick={() => {
                    setEditingCustomer(null);
                    setCustomerForm({
                      code: "",
                      name: "",
                      customer_type: "retailer",
                      state: "Tamil Nadu",
                      state_code: "33",
                      gstin: "",
                      address: "",
                      contact_person: "",
                      phone: "",
                      email: "",
                      city: "Chennai",
                    });
                    setShowCustomerModal(true);
                  }}
                >
                  <Plus size={15} /> Register Customer
                </button>
              )}

              {activeTab === "BOM Recipes" && isManager && (
                <button
                  className="btn-primary"
                  onClick={() => {
                    if (products.length > 0) {
                      setBomForm({
                        product_id: products[0].id,
                        version: 1,
                        batch_yield_packets: 200,
                        items: [{ inventory_item_id: inventory[0]?.id || 1, quantity: "10.000", unit: "kg" }],
                      });
                    }
                    setShowBOMModal(true);
                  }}
                >
                  <Plus size={15} /> Create BOM Formula
                </button>
              )}

              <button className="btn-secondary" onClick={() => loadData()}>
                <RefreshCw size={14} className={loading ? "spin" : ""} /> Refresh
              </button>
            </div>
          </div>

          {/* 403 FORBIDDEN STATE */}
          {accessDenied ? (
            <div className="table-panel">
              <div className="empty-state-box">
                <div className="empty-state-icon" style={{ background: "#fef2f2", color: "#ef4444" }}>
                  <ShieldAlert size={28} />
                </div>
                <h4>Access Restricted (403 Forbidden)</h4>
                <p>
                  Your current role <strong>{currentUser?.role?.toUpperCase()}</strong> does not possess authorization to view or mutate this module.
                </p>
                <div style={{ display: "flex", gap: 8 }}>
                  <button className="btn-secondary" onClick={() => loginAs("admin@foodflow.local")}>
                    Switch to Admin
                  </button>
                  <button className="btn-secondary" onClick={() => loginAs("owner@foodflow.local")}>
                    Switch to Owner
                  </button>
                </div>
              </div>
            </div>
          ) : (
            <>
              {/* ============================================================ */}
              {/* 1. ADVANCED DASHBOARD 3.0 */}
              {/* ============================================================ */}
              {activeTab === "Dashboard" && (
                <>
                  {/* KPI Cards Grid */}
                  <div className="kpi-grid">
                    <div className="kpi-card">
                      <div className="kpi-top">
                        <span className="kpi-label">Purchase Orders</span>
                        <div className="kpi-icon-wrap emerald"><ShoppingBag size={18} /></div>
                      </div>
                      <div className="kpi-value">{summary?.total_purchases || purchases.length}</div>
                      <div className="kpi-footer">
                        <span>Status: <strong>Procurement active</strong></span>
                      </div>
                    </div>

                    <div className="kpi-card">
                      <div className="kpi-top">
                        <span className="kpi-label">Active Suppliers</span>
                        <div className="kpi-icon-wrap blue"><Truck size={18} /></div>
                      </div>
                      <div className="kpi-value">{summary?.total_suppliers || suppliers.length}</div>
                      <div className="kpi-footer">
                        <span>Partners: <strong>Raw materials & packaging</strong></span>
                      </div>
                    </div>

                    <div className="kpi-card">
                      <div className="kpi-top">
                        <span className="kpi-label">Warehouse Stock Value</span>
                        <div className="kpi-icon-wrap purple"><DollarSign size={18} /></div>
                      </div>
                      <div className="kpi-value">₹{Number(summary?.total_stock_value || 0).toLocaleString()}</div>
                      <div className="kpi-footer">
                        <span>Valuation: <strong>Weighted Average Cost</strong></span>
                      </div>
                    </div>

                    <div className="kpi-card">
                      <div className="kpi-top">
                        <span className="kpi-label">Inventory Items</span>
                        <div className="kpi-icon-wrap amber"><Boxes size={18} /></div>
                      </div>
                      <div className="kpi-value">{summary?.total_inventory_items || inventory.length}</div>
                      <div className="kpi-footer">
                        <span>Ledger: <strong>100% reconciled</strong></span>
                      </div>
                    </div>
                  </div>

                  {/* Operational Quick Actions Bar */}
                  <div className="quick-actions-bar">
                    <div className="quick-actions-title">
                      <CheckSquare size={16} /> Quick Workflow Actions:
                    </div>
                    <div className="quick-actions-pills">
                      {isProductionStaff && (
                        <button
                          className="quick-action-chip"
                          onClick={() => {
                            setActiveTab("Production");
                          }}
                        >
                          <Factory size={13} /> Production Run
                        </button>
                      )}
                      {isPurchasingAdmin && (
                        <button
                          className="quick-action-chip"
                          onClick={() => {
                            setActiveTab("Purchases");
                            setShowPurchaseModal(true);
                          }}
                        >
                          <Plus size={13} /> New Purchase Order
                        </button>
                      )}
                      {isPurchasingAdmin && (
                        <button
                          className="quick-action-chip"
                          onClick={() => {
                            setActiveTab("Adjustments");
                            setShowAdjustmentModal(true);
                          }}
                        >
                          <Sliders size={13} /> Stock Adjustment
                        </button>
                      )}
                      {isManager && (
                        <button
                          className="quick-action-chip"
                          onClick={() => {
                            setActiveTab("Products");
                            setShowProductModal(true);
                          }}
                        >
                          <Tag size={13} /> Add Product SKU
                        </button>
                      )}
                      {isManager && (
                        <button
                          className="quick-action-chip"
                          onClick={() => {
                            setActiveTab("Suppliers");
                            setShowSupplierModal(true);
                          }}
                        >
                          <Truck size={13} /> Add Supplier
                        </button>
                      )}
                    </div>
                  </div>

                  {/* Visualizations Grid */}
                  <div className="dashboard-grid">
                    <div className="panel-card">
                      <div className="panel-card-head">
                        <div>
                          <h3>Warehouse Inventory Stock Balances</h3>
                          <p>Current balances reconciled against Stock Ledger movements</p>
                        </div>
                        <button className="btn-link-action" onClick={() => setActiveTab("Inventory")}>
                          Full inventory <ArrowUpRight size={13} />
                        </button>
                      </div>
                      <div style={{ width: "100%", height: 260 }}>
                        <ResponsiveContainer>
                          <BarChart data={chartData} margin={{ top: 10, right: 10, left: -20, bottom: 20 }}>
                            <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                            <YAxis tick={{ fontSize: 11 }} />
                            <Tooltip
                              contentStyle={{ background: "#0f172a", border: 0, borderRadius: 8, color: "#fff", fontSize: 12 }}
                            />
                            <Bar dataKey="qty" fill="#0f766e" radius={[4, 4, 0, 0]} />
                          </BarChart>
                        </ResponsiveContainer>
                      </div>
                    </div>

                    <div className="panel-card">
                      <div className="panel-card-head">
                        <div>
                          <h3>Material Classification</h3>
                          <p>Breakdown across RM, Packaging & FG</p>
                        </div>
                      </div>
                      <div style={{ display: "flex", alignItems: "center", gap: 16, height: 260 }}>
                        <div style={{ width: "55%", height: "100%" }}>
                          <ResponsiveContainer>
                            <PieChart>
                              <Pie
                                data={pieData}
                                dataKey="value"
                                nameKey="name"
                                cx="50%"
                                cy="50%"
                                outerRadius={80}
                                innerRadius={45}
                              >
                                {pieData.map((entry, index) => (
                                  <Cell key={`cell-${index}`} fill={entry.color} />
                                ))}
                              </Pie>
                              <Tooltip
                                contentStyle={{ background: "#0f172a", border: 0, borderRadius: 8, color: "#fff", fontSize: 12 }}
                              />
                            </PieChart>
                          </ResponsiveContainer>
                        </div>
                        <div style={{ width: "45%" }}>
                          {pieData.map((item) => (
                            <div key={item.name} style={{ marginBottom: 12 }}>
                              <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 12, fontWeight: 600 }}>
                                <span style={{ width: 10, height: 10, borderRadius: 3, backgroundColor: item.color }} />
                                {item.name}
                              </div>
                              <span style={{ fontSize: 11, color: "#64748b", marginLeft: 18 }}>
                                {item.value} Item Types
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>
                    </div>

                    {/* Recent Audit Timeline */}
                    <div className="panel-card full-width">
                      <div className="panel-card-head">
                        <div>
                          <h3>Recent Operational Activity & Audit Trail</h3>
                          <p>Real-time security and master-data operational actions</p>
                        </div>
                        <button className="btn-link-action" onClick={() => setActiveTab("Audit Trail")}>
                          View full audit <ArrowUpRight size={13} />
                        </button>
                      </div>
                      <div className="table-responsive-container">
                        <table className="modern-table">
                          <thead>
                            <tr>
                              <th>Time</th>
                              <th>User</th>
                              <th>Action</th>
                              <th>Entity</th>
                              <th>Target ID</th>
                              <th>Details</th>
                            </tr>
                          </thead>
                          <tbody>
                            {auditLogs.slice(0, 5).map((log) => (
                              <tr key={log.id}>
                                <td><small>{new Date(log.created_at).toLocaleString()}</small></td>
                                <td><b>{log.user_name}</b></td>
                                <td><span className="badge-status healthy">{log.action}</span></td>
                                <td><code>{log.entity_type}</code></td>
                                <td>#{log.entity_id}</td>
                                <td><small className="details-text">{log.details}</small></td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  </div>
                </>
              )}

              <Suspense fallback={<div className="bg-white border border-slate-200 rounded-xl p-10 text-center text-xs text-slate-500">Loading workspace...</div>}>
              {/* ============================================================ */}
              {/* PHASE 4: SALES ORDERS, GST INVOICING & DISPATCH ENGINE */}
              {/* ============================================================ */}
              {activeTab === "Sales & Orders" && (
                <SalesWorkspace
                  currentUser={currentUser}
                  customers={customers}
                  products={products}
                  showToast={showToast}
                  setConfirmDialog={setConfirmDialog}
                  onStockUpdated={() => loadData()}
                />
              )}

              {/* ============================================================ */}
              {/* PHASE 8: ADVANCED MANUFACTURING OPERATIONS & AUTOMATION */}
              {/* ============================================================ */}
              {currentUser && ({
                "Batches & Genealogy": "batches",
                "Expiry & FEFO": "expiry",
                "Production Planning": "planning",
                "Purchase Planning & Suppliers": "purchase_planning",
                "Expenses & Supplier AP": "expenses_ap",
                "Workflow Automation": "automation",
              } as Record<string, OpsTabKey>)[activeTab] && (
                <OperationsWorkspace
                  currentUser={currentUser}
                  initialTab={({
                    "Batches & Genealogy": "batches",
                    "Expiry & FEFO": "expiry",
                    "Production Planning": "planning",
                    "Purchase Planning & Suppliers": "purchase_planning",
                    "Expenses & Supplier AP": "expenses_ap",
                    "Workflow Automation": "automation",
                  } as Record<string, OpsTabKey>)[activeTab]}
                  inventory={inventory}
                  products={products}
                  suppliers={suppliers}
                  showToast={showToast}
                />
              )}

              {/* ============================================================ */}
              {/* PHASE 7: OWNER INTELLIGENCE & SMART ALERTS */}
              {/* ============================================================ */}
              {currentUser && (activeTab === "Business Intelligence" || activeTab === "Business Alerts") && (
                <IntelligenceWorkspace
                  currentUser={currentUser}
                  initialTab={activeTab === "Business Alerts" ? "alerts" : "overview"}
                  showToast={showToast}
                  onNavigateModule={(tabName) => setActiveTab(tabName)}
                />
              )}

              {/* ============================================================ */}
              {/* PHASE 5: PAYMENTS, RECEIVABLES & OUTSTANDING MANAGEMENT */}
              {/* ============================================================ */}
              {activeTab === "Payments & Ledger" && (
                <PaymentsWorkspace
                  currentUser={currentUser}
                  customers={customers}
                  showToast={showToast}
                  setConfirmDialog={setConfirmDialog}
                />
              )}

              {/* ============================================================ */}
              {/* PHASE 6: GST, FINANCIAL & BUSINESS REPORTING ENGINE */}
              {/* ============================================================ */}
              {currentUser && ({
                "Reporting Dashboard": "dashboard",
                "GST Reports": "gst_reports",
                "Sales Register": "sales_register",
                "Purchase Register": "purchase_register",
                "Inventory Reports": "stock_summary",
                "Production Reports": "production_reports",
                "Receivables Reports": "receivables_reports",
                "Financial Summary": "financial_summary",
                "Audit Reports": "audit_reports",
                "Export Center": "export_center",
              } as Record<string, ReportViewKey>)[activeTab] && (
                <ReportsWorkspace
                  currentUser={currentUser}
                  initialView={({
                    "Reporting Dashboard": "dashboard",
                    "GST Reports": "gst_reports",
                    "Sales Register": "sales_register",
                    "Purchase Register": "purchase_register",
                    "Inventory Reports": "stock_summary",
                    "Production Reports": "production_reports",
                    "Receivables Reports": "receivables_reports",
                    "Financial Summary": "financial_summary",
                    "Audit Reports": "audit_reports",
                    "Export Center": "export_center",
                  } as Record<string, ReportViewKey>)[activeTab]}
                  showToast={showToast}
                />
              )}

              {/* ============================================================ */}
              {/* PHASE 3: PRODUCTION MANAGEMENT & MANUFACTURING ENGINE */}
              {/* ============================================================ */}
              {activeTab === "Production" && (
                <ProductionWorkspace
                  currentUser={currentUser}
                  products={products}
                  boms={boms}
                  inventory={inventory}
                  showToast={showToast}
                  setConfirmDialog={setConfirmDialog}
                  onStockUpdated={() => loadData()}
                />
              )}
              </Suspense>

              {/* ============================================================ */}
              {/* 2. PURCHASES DESK */}
              {/* ============================================================ */}
              {activeTab === "Purchases" && (
                <div className="table-panel">
                  <div className="table-toolbar">
                    <div className="table-toolbar-left">
                      <div className="table-search-input">
                        <Search size={14} />
                        <input
                          placeholder="Search PO number or supplier..."
                          value={search}
                          onChange={(e) => setSearch(e.target.value)}
                        />
                      </div>
                      <div className="filter-pills">
                        {["all", "draft", "confirmed"].map((st) => (
                          <button
                            key={st}
                            className={`filter-pill-btn ${purchaseFilter === st ? "active" : ""}`}
                            onClick={() => setPurchaseFilter(st)}
                          >
                            {st.toUpperCase()}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>

                  <div className="table-responsive-container">
                    <table className="modern-table">
                      <thead>
                        <tr>
                          <th className="sortable" onClick={() => handleSort("purchase_number")}>
                            PO Number <ArrowUpDown size={12} />
                          </th>
                          <th className="sortable" onClick={() => handleSort("supplier_name")}>
                            Supplier <ArrowUpDown size={12} />
                          </th>
                          <th>Purchase Date</th>
                          <th>Supplier Invoice</th>
                          <th className="align-right">Subtotal</th>
                          <th className="align-right">Tax</th>
                          <th className="align-right">Grand Total</th>
                          <th className="align-center">Status</th>
                          <th className="align-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody>
                        {purchases.map((p) => (
                          <tr key={p.id}>
                            <td><span className="code-badge emerald">{p.purchase_number}</span></td>
                            <td>
                              <b>{p.supplier_name}</b>
                              <span style={{ display: "block", fontSize: 11, color: "#64748b" }}>{p.supplier_code}</span>
                            </td>
                            <td>{new Date(p.purchase_date).toLocaleDateString()}</td>
                            <td><code>{p.supplier_invoice_no || "—"}</code></td>
                            <td className="align-right">₹{Number(p.subtotal).toFixed(2)}</td>
                            <td className="align-right">₹{Number(p.tax_amount).toFixed(2)}</td>
                            <td className="align-right"><strong>₹{Number(p.total_amount).toFixed(2)}</strong></td>
                            <td className="align-center">
                              <span className={`badge-status ${p.status}`}>
                                {p.status.toUpperCase()}
                              </span>
                            </td>
                            <td className="align-right">
                              <div style={{ display: "inline-flex", gap: 6 }}>
                                <button
                                  className="icon-action-btn"
                                  title="View Details"
                                  onClick={() => setSelectedPurchaseDetails(p)}
                                >
                                  <Eye size={13} />
                                </button>
                                {p.status === "draft" && isPurchasingAdmin && (
                                  <button
                                    className="btn-primary"
                                    style={{ padding: "4px 10px", fontSize: 11 }}
                                    onClick={() => handleConfirmExistingPurchase(p.id, p.purchase_number)}
                                  >
                                    <Check size={12} /> Confirm
                                  </button>
                                )}
                              </div>
                            </td>
                          </tr>
                        ))}
                        {purchases.length === 0 && (
                          <tr>
                            <td colSpan={9}>
                              <div className="empty-state-box">
                                <div className="empty-state-icon"><ShoppingBag size={24} /></div>
                                <h4>No Purchase Orders Found</h4>
                                <p>Create a draft purchase order to start recording raw material receipts.</p>
                                {isPurchasingAdmin && (
                                  <button className="btn-primary" onClick={() => setShowPurchaseModal(true)}>
                                    <Plus size={14} /> Create Purchase Order
                                  </button>
                                )}
                              </div>
                            </td>
                          </tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {/* ============================================================ */}
              {/* 3. SUPPLIERS MASTER */}
              {/* ============================================================ */}
              {activeTab === "Suppliers" && (
                <div className="table-panel">
                  <div className="table-toolbar">
                    <div className="table-toolbar-left">
                      <div className="table-search-input">
                        <Search size={14} />
                        <input
                          placeholder="Search supplier by name, code or city..."
                          value={search}
                          onChange={(e) => setSearch(e.target.value)}
                        />
                      </div>
                    </div>
                  </div>

                  <div className="table-responsive-container">
                    <table className="modern-table">
                      <thead>
                        <tr>
                          <th>Code</th>
                          <th>Supplier Name</th>
                          <th>Contact Person</th>
                          <th>Phone & Email</th>
                          <th>Location</th>
                          <th>GSTIN</th>
                          <th>Payment Terms</th>
                          <th>Status</th>
                          <th className="align-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody>
                        {suppliers.map((s) => (
                          <tr key={s.id}>
                            <td><span className="code-badge">{s.code}</span></td>
                            <td>
                              <b>{s.name}</b>
                              <span style={{ display: "block", fontSize: 11, color: "#64748b" }}>{s.address}</span>
                            </td>
                            <td>{s.contact_person || "—"}</td>
                            <td>
                              <div>{s.phone || "—"}</div>
                              <small style={{ color: "#64748b" }}>{s.email}</small>
                            </td>
                            <td>{s.city}, {s.state}</td>
                            <td><code>{s.gstin || "Unregistered"}</code></td>
                            <td><span className="badge-status healthy">{s.payment_terms}</span></td>
                            <td>
                              <span className={`badge-status ${s.is_active ? "healthy" : "danger"}`}>
                                {s.is_active ? "Active" : "Inactive"}
                              </span>
                            </td>
                            <td className="align-right">
                              <div style={{ display: "inline-flex", gap: 6 }}>
                                <button
                                  className="icon-action-btn"
                                  title="Purchase History"
                                  onClick={() => handleViewSupplierHistory(s)}
                                >
                                  <FileText size={13} />
                                </button>
                                {isPurchasingAdmin && (
                                  <>
                                    <button
                                      className="icon-action-btn"
                                      title="Edit Supplier"
                                      onClick={() => {
                                        setEditingSupplier(s);
                                        setSupplierForm({
                                          code: s.code,
                                          name: s.name,
                                          contact_person: s.contact_person,
                                          phone: s.phone,
                                          email: s.email,
                                          address: s.address,
                                          city: s.city,
                                          state: s.state,
                                          gstin: s.gstin || "",
                                          payment_terms: s.payment_terms,
                                        });
                                        setShowSupplierModal(true);
                                      }}
                                    >
                                      <Edit2 size={13} />
                                    </button>
                                    <button
                                      className="icon-action-btn"
                                      title={s.is_active ? "Deactivate" : "Activate"}
                                      onClick={() => handleToggleSupplier(s)}
                                    >
                                      {s.is_active ? <X size={13} /> : <Check size={13} />}
                                    </button>
                                  </>
                                )}
                              </div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {/* ============================================================ */}
              {/* 4. INVENTORY & VALUATION */}
              {/* ============================================================ */}
              {activeTab === "Inventory" && (
                <div className="table-panel">
                  <div className="table-toolbar">
                    <div className="table-toolbar-left">
                      <div className="filter-pills">
                        <button
                          className={`filter-pill-btn ${invSubTab === "balances" ? "active" : ""}`}
                          onClick={() => setInvSubTab("balances")}
                        >
                          <Boxes size={12} /> Items & Balances
                        </button>
                        <button
                          className={`filter-pill-btn ${invSubTab === "valuation" ? "active" : ""}`}
                          onClick={() => setInvSubTab("valuation")}
                        >
                          <DollarSign size={12} /> Valuation Breakdown
                        </button>
                        <button
                          className={`filter-pill-btn ${invSubTab === "low_stock" ? "active" : ""}`}
                          onClick={() => setInvSubTab("low_stock")}
                        >
                          <AlertTriangle size={12} /> Low Stock ({lowStockList.length})
                        </button>
                      </div>
                    </div>
                  </div>

                  {invSubTab === "valuation" && valuationData && (
                    <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 14, padding: "18px 20px" }}>
                      <div className="kpi-card">
                        <span className="kpi-label">Total Warehouse Valuation</span>
                        <div className="kpi-value" style={{ color: "#0f766e" }}>
                          ₹{Number(valuationData.total_valuation).toLocaleString()}
                        </div>
                      </div>
                      <div className="kpi-card">
                        <span className="kpi-label">Raw Materials Value</span>
                        <div className="kpi-value">₹{Number(valuationData.raw_materials_valuation).toLocaleString()}</div>
                      </div>
                      <div className="kpi-card">
                        <span className="kpi-label">Packaging Materials Value</span>
                        <div className="kpi-value">₹{Number(valuationData.packaging_valuation).toLocaleString()}</div>
                      </div>
                      <div className="kpi-card">
                        <span className="kpi-label">Finished Goods Value</span>
                        <div className="kpi-value">₹{Number(valuationData.finished_goods_valuation).toLocaleString()}</div>
                      </div>
                    </div>
                  )}

                  <div className="table-responsive-container">
                    <table className="modern-table">
                      <thead>
                        <tr>
                          <th>Item Code</th>
                          <th>Item Name</th>
                          <th>Category</th>
                          <th>Base Unit</th>
                          <th className="align-right">Available Stock</th>
                          <th className="align-right">Avg Cost (WAC)</th>
                          <th className="align-right">Total Valuation</th>
                          <th className="align-right">Reorder Threshold</th>
                          <th className="align-center">Health</th>
                        </tr>
                      </thead>
                      <tbody>
                        {inventory.map((item) => {
                          const qty = Number(item.quantity || 0);
                          const reorder = Number(item.reorder_level || 0);
                          const cost = Number(item.opening_unit_cost || 0);
                          const isLow = qty <= reorder && qty > 0;
                          return (
                            <tr key={item.id}>
                              <td><span className="code-badge">{item.code}</span></td>
                              <td><b>{item.name}</b></td>
                              <td><span className="badge-status draft">{item.category}</span></td>
                              <td>{item.base_unit}</td>
                              <td className="align-right">
                                <strong style={{ color: "#0f766e" }}>{qty.toLocaleString()} {item.base_unit}</strong>
                              </td>
                              <td className="align-right">₹{cost.toFixed(4)}</td>
                              <td className="align-right">₹{(qty * cost).toFixed(2)}</td>
                              <td className="align-right">{reorder} {item.base_unit}</td>
                              <td className="align-center">
                                <span className={`badge-status ${isLow ? "warning" : "healthy"}`}>
                                  {isLow ? "Low Stock" : "Healthy"}
                                </span>
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {/* ============================================================ */}
              {/* 5. ADJUSTMENTS DESK */}
              {/* ============================================================ */}
              {activeTab === "Adjustments" && (
                <div className="table-panel">
                  <div className="table-responsive-container">
                    <table className="modern-table">
                      <thead>
                        <tr>
                          <th>Timestamp</th>
                          <th>Item</th>
                          <th>Movement Type</th>
                          <th className="align-right">Quantity Delta</th>
                          <th>Reference Code</th>
                          <th>Audit Notes & Reason</th>
                          <th>Recorded By</th>
                        </tr>
                      </thead>
                      <tbody>
                        {ledger
                          .filter((e) => e.source_type === "adjustment" || e.movement_type.startsWith("adjustment") || e.movement_type === "damage" || e.movement_type === "wastage")
                          .map((entry) => (
                            <tr key={entry.id}>
                              <td><small>{new Date(entry.created_at).toLocaleString()}</small></td>
                              <td>
                                <b>{entry.inventory_item_name}</b>
                                <span style={{ display: "block", fontSize: 11, color: "#64748b" }}>{entry.inventory_item_code}</span>
                              </td>
                              <td><span className="badge-status warning">{entry.movement_type}</span></td>
                              <td className="align-right">
                                <strong>{Number(entry.quantity_delta) >= 0 ? `+${entry.quantity_delta}` : entry.quantity_delta}</strong>
                              </td>
                              <td><code>{entry.source_id}</code></td>
                              <td>{entry.notes}</td>
                              <td><b>{entry.created_by_name}</b></td>
                            </tr>
                          ))}
                        {ledger.filter((e) => e.source_type === "adjustment" || e.movement_type.startsWith("adjustment") || e.movement_type === "damage" || e.movement_type === "wastage").length === 0 && (
                          <tr>
                            <td colSpan={7}>
                              <div className="empty-state-box">
                                <div className="empty-state-icon"><Sliders size={24} /></div>
                                <h4>No Stock Adjustments Recorded</h4>
                                <p>Post stock count adjustments, damage write-offs, or opening reconciliations.</p>
                              </div>
                            </td>
                          </tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {/* ============================================================ */}
              {/* 6. STOCK LEDGER */}
              {/* ============================================================ */}
              {activeTab === "Stock Ledger" && (
                <div className="table-panel">
                  <div className="table-responsive-container">
                    <table className="modern-table">
                      <thead>
                        <tr>
                          <th>Timestamp</th>
                          <th>Item</th>
                          <th>Movement</th>
                          <th className="align-right">Quantity Delta</th>
                          <th className="align-right">Unit Rate</th>
                          <th>Source Document</th>
                          <th>Notes</th>
                          <th>Author</th>
                        </tr>
                      </thead>
                      <tbody>
                        {ledger.map((entry) => (
                          <tr key={entry.id}>
                            <td><small>{new Date(entry.created_at).toLocaleString()}</small></td>
                            <td>
                              <b>{entry.inventory_item_name}</b>
                              <span style={{ display: "block", fontSize: 11, color: "#64748b" }}>{entry.inventory_item_code}</span>
                            </td>
                            <td>
                              <span className={`badge-status ${entry.movement_type === "receipt" ? "healthy" : "draft"}`}>
                                {entry.movement_type}
                              </span>
                            </td>
                            <td className="align-right">
                              <strong>{Number(entry.quantity_delta) >= 0 ? `+${entry.quantity_delta}` : entry.quantity_delta}</strong>
                            </td>
                            <td className="align-right">{entry.unit_cost ? `₹${Number(entry.unit_cost).toFixed(2)}` : "—"}</td>
                            <td><code>{entry.source_id}</code></td>
                            <td>{entry.notes}</td>
                            <td><b>{entry.created_by_name}</b></td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {/* ============================================================ */}
              {/* 7. PRODUCTS CATALOGUE */}
              {/* ============================================================ */}
              {activeTab === "Products" && (
                <div className="table-panel">
                  <div className="table-responsive-container">
                    <table className="modern-table">
                      <thead>
                        <tr>
                          <th>SKU Code</th>
                          <th>Product Name</th>
                          <th>Pack Size</th>
                          <th className="align-right">Selling Price</th>
                          <th className="align-right">GST Rate</th>
                          <th>HSN Code</th>
                          <th>Category</th>
                          <th>Status</th>
                          {isManager && <th className="align-right">Actions</th>}
                        </tr>
                      </thead>
                      <tbody>
                        {products.map((p) => (
                          <tr key={p.id}>
                            <td><span className="code-badge emerald">{p.sku}</span></td>
                            <td>
                              <b>{p.name}</b>
                              <span style={{ display: "block", fontSize: 11, color: "#64748b" }}>{p.description}</span>
                            </td>
                            <td>{p.pack_size_g} g</td>
                            <td className="align-right"><strong>₹{Number(p.selling_price).toFixed(2)}</strong></td>
                            <td className="align-right">{p.gst_rate}%</td>
                            <td><code>{p.hsn_code}</code></td>
                            <td><span className="badge-status healthy">{p.category}</span></td>
                            <td>
                              <span className={`badge-status ${p.is_active ? "healthy" : "danger"}`}>
                                {p.is_active ? "Active" : "Inactive"}
                              </span>
                            </td>
                            {isManager && (
                              <td className="align-right">
                                <div style={{ display: "inline-flex", gap: 6 }}>
                                  <button
                                    className="icon-action-btn"
                                    title="Edit Product"
                                    onClick={() => {
                                      setEditingProduct(p);
                                      setProductForm({
                                        sku: p.sku,
                                        name: p.name,
                                        pack_size_g: p.pack_size_g,
                                        selling_price: String(p.selling_price),
                                        gst_rate: String(p.gst_rate),
                                        hsn_code: p.hsn_code,
                                        category: p.category || "Traditional Snacks",
                                        unit: p.unit || "Packet",
                                        description: p.description || "",
                                      });
                                      setShowProductModal(true);
                                    }}
                                  >
                                    <Edit2 size={13} />
                                  </button>
                                  <button
                                    className="icon-action-btn"
                                    title={p.is_active ? "Deactivate" : "Activate"}
                                    onClick={() => handleToggleProduct(p)}
                                  >
                                    {p.is_active ? <X size={13} /> : <Check size={13} />}
                                  </button>
                                </div>
                              </td>
                            )}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {/* ============================================================ */}
              {/* 8. CUSTOMERS MASTER */}
              {/* ============================================================ */}
              {activeTab === "Customers" && (
                <div className="table-panel">
                  <div className="table-responsive-container">
                    <table className="modern-table">
                      <thead>
                        <tr>
                          <th>Code</th>
                          <th>Business Name</th>
                          <th>Type</th>
                          <th>Contact Person</th>
                          <th>Phone & Email</th>
                          <th>State (Code)</th>
                          <th>GSTIN</th>
                          <th>Status</th>
                          {isManager && <th className="align-right">Actions</th>}
                        </tr>
                      </thead>
                      <tbody>
                        {customers.map((c) => (
                          <tr key={c.id}>
                            <td><span className="code-badge">{c.code}</span></td>
                            <td>
                              <b>{c.name}</b>
                              <span style={{ display: "block", fontSize: 11, color: "#64748b" }}>{c.address}</span>
                            </td>
                            <td><span className="badge-status healthy">{c.customer_type}</span></td>
                            <td>{c.contact_person || "—"}</td>
                            <td>
                              <div>{c.phone || "—"}</div>
                              <small style={{ color: "#64748b" }}>{c.email}</small>
                            </td>
                            <td>{c.state} ({c.state_code})</td>
                            <td><code>{c.gstin || "Unregistered"}</code></td>
                            <td>
                              <span className={`badge-status ${c.is_active ? "healthy" : "danger"}`}>
                                {c.is_active ? "Active" : "Inactive"}
                              </span>
                            </td>
                            {isManager && (
                              <td className="align-right">
                                <div style={{ display: "inline-flex", gap: 6 }}>
                                  <button
                                    className="icon-action-btn"
                                    title="Edit Customer"
                                    onClick={() => {
                                      setEditingCustomer(c);
                                      setCustomerForm({
                                        code: c.code,
                                        name: c.name,
                                        customer_type: c.customer_type,
                                        state: c.state,
                                        state_code: c.state_code,
                                        gstin: c.gstin || "",
                                        address: c.address || "",
                                        contact_person: c.contact_person || "",
                                        phone: c.phone || "",
                                        email: c.email || "",
                                        city: c.city || "",
                                      });
                                      setShowCustomerModal(true);
                                    }}
                                  >
                                    <Edit2 size={13} />
                                  </button>
                                  <button
                                    className="icon-action-btn"
                                    title={c.is_active ? "Deactivate" : "Activate"}
                                    onClick={() => handleToggleCustomer(c)}
                                  >
                                    {c.is_active ? <X size={13} /> : <Check size={13} />}
                                  </button>
                                </div>
                              </td>
                            )}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {/* ============================================================ */}
              {/* 9. BOM RECIPES */}
              {/* ============================================================ */}
              {activeTab === "BOM Recipes" && (
                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(460px, 1fr))", gap: 20 }}>
                  {boms.map((bom) => (
                    <div key={bom.id} className="panel-card">
                      <div className="panel-card-head">
                        <div>
                          <h3>{bom.product_name}</h3>
                          <span className="code-badge emerald">{bom.product_sku}</span>
                          <span style={{ marginLeft: 8, fontSize: 11, color: "#64748b" }}>Version {bom.version}</span>
                        </div>
                        <div style={{ textAlign: "right" }}>
                          <span style={{ fontSize: 20, fontWeight: 800, color: "#0f766e" }}>{bom.batch_yield_packets}</span>
                          <small style={{ display: "block", fontSize: 10, color: "#64748b" }}>Packets / Batch</small>
                        </div>
                      </div>

                      <div className="table-responsive-container">
                        <table className="modern-table">
                          <thead>
                            <tr>
                              <th>Component</th>
                              <th>Code</th>
                              <th className="align-right">Qty</th>
                              <th>Unit</th>
                            </tr>
                          </thead>
                          <tbody>
                            {bom.items.map((it, idx) => (
                              <tr key={idx}>
                                <td><b>{it.inventory_item_name}</b></td>
                                <td><code>{it.inventory_item_code}</code></td>
                                <td className="align-right"><strong>{Number(it.quantity).toString()}</strong></td>
                                <td>{it.unit}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {/* ============================================================ */}
              {/* 10. AUDIT TRAIL */}
              {/* ============================================================ */}
              {activeTab === "Audit Trail" && (
                <div className="table-panel">
                  <div className="table-responsive-container">
                    <table className="modern-table">
                      <thead>
                        <tr>
                          <th>Timestamp</th>
                          <th>Operator</th>
                          <th>Action</th>
                          <th>Entity</th>
                          <th>Target ID</th>
                          <th>Change Details</th>
                        </tr>
                      </thead>
                      <tbody>
                        {auditLogs.map((log) => (
                          <tr key={log.id}>
                            <td><small>{new Date(log.created_at).toLocaleString()}</small></td>
                            <td><b>{log.user_name}</b></td>
                            <td><span className="badge-status healthy">{log.action}</span></td>
                            <td><code>{log.entity_type}</code></td>
                            <td>#{log.entity_id}</td>
                            <td><small className="details-text">{log.details}</small></td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </>
          )}
        </section>
      </main>

      {/* ============================================================ */}
      {/* PURCHASE ORDER ENTRY MODAL */}
      {/* ============================================================ */}
      {showPurchaseModal && (
        <div className="modal-overlay">
          <div className="modal-dialog wide">
            <div className="modal-header">
              <div>
                <h3>Create Purchase Order</h3>
                <p>Register procurement document for materials with live tax and valuation calculation</p>
              </div>
              <button className="btn-close-modal" onClick={() => setShowPurchaseModal(false)}><X size={18} /></button>
            </div>
            <div>
              <div className="form-grid">
                <div className="form-group">
                  <label>PO Number *</label>
                  <input
                    required
                    value={purchaseForm.purchase_number}
                    onChange={(e) => setPurchaseForm({ ...purchaseForm, purchase_number: e.target.value.toUpperCase() })}
                  />
                </div>
                <div className="form-group">
                  <label>Supplier *</label>
                  <select
                    value={purchaseForm.supplier_id}
                    onChange={(e) => setPurchaseForm({ ...purchaseForm, supplier_id: Number(e.target.value) })}
                  >
                    {suppliers.map((s) => (
                      <option key={s.id} value={s.id}>{s.name} ({s.code})</option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label>Purchase Date *</label>
                  <input
                    type="date"
                    required
                    value={purchaseForm.purchase_date}
                    onChange={(e) => setPurchaseForm({ ...purchaseForm, purchase_date: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>Supplier Invoice Ref</label>
                  <input
                    value={purchaseForm.supplier_invoice_no}
                    onChange={(e) => setPurchaseForm({ ...purchaseForm, supplier_invoice_no: e.target.value })}
                    placeholder="e.g. INV-9872"
                  />
                </div>
              </div>

              <div style={{ marginTop: 18 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
                  <h4 style={{ margin: 0, fontSize: 13, textTransform: "uppercase", color: "#475569" }}>
                    Procurement Line Items
                  </h4>
                  <button
                    type="button"
                    className="btn-secondary"
                    style={{ padding: "4px 10px", fontSize: 11 }}
                    onClick={() => {
                      setPurchaseForm({
                        ...purchaseForm,
                        items: [
                          ...purchaseForm.items,
                          {
                            inventory_item_id: inventory[0]?.id || 0,
                            quantity: "10.000",
                            unit: inventory[0]?.base_unit || "kg",
                            unit_rate: "45.00",
                            tax_pct: "5.00"
                          }
                        ]
                      });
                    }}
                  >
                    <Plus size={12} /> Add Item Line
                  </button>
                </div>

                {purchaseForm.items.map((row, index) => {
                  const lineSub = (Number(row.quantity) || 0) * (Number(row.unit_rate) || 0);
                  const lineTax = (lineSub * (Number(row.tax_pct) || 0)) / 100;
                  const lineTot = lineSub + lineTax;
                  return (
                    <div
                      key={index}
                      style={{
                        display: "grid",
                        gridTemplateColumns: "2fr 1fr 1fr 1fr 1fr 1.2fr auto",
                        gap: 8,
                        marginBottom: 8,
                        alignItems: "center",
                      }}
                    >
                      <select
                        value={row.inventory_item_id}
                        onChange={(e) => {
                          const newItems = [...purchaseForm.items];
                          const selectedId = Number(e.target.value);
                          newItems[index].inventory_item_id = selectedId;
                          const found = inventory.find(i => i.id === selectedId);
                          if (found) newItems[index].unit = found.base_unit;
                          setPurchaseForm({ ...purchaseForm, items: newItems });
                        }}
                      >
                        {inventory.map((inv) => (
                          <option key={inv.id} value={inv.id}>
                            {inv.name} ({inv.code})
                          </option>
                        ))}
                      </select>

                      <input
                        placeholder="Qty"
                        value={row.quantity}
                        onChange={(e) => {
                          const newItems = [...purchaseForm.items];
                          newItems[index].quantity = e.target.value;
                          setPurchaseForm({ ...purchaseForm, items: newItems });
                        }}
                      />

                      <input
                        placeholder="Unit"
                        value={row.unit}
                        onChange={(e) => {
                          const newItems = [...purchaseForm.items];
                          newItems[index].unit = e.target.value;
                          setPurchaseForm({ ...purchaseForm, items: newItems });
                        }}
                      />

                      <input
                        placeholder="Rate ₹"
                        value={row.unit_rate}
                        onChange={(e) => {
                          const newItems = [...purchaseForm.items];
                          newItems[index].unit_rate = e.target.value;
                          setPurchaseForm({ ...purchaseForm, items: newItems });
                        }}
                      />

                      <input
                        placeholder="Tax %"
                        value={row.tax_pct}
                        onChange={(e) => {
                          const newItems = [...purchaseForm.items];
                          newItems[index].tax_pct = e.target.value;
                          setPurchaseForm({ ...purchaseForm, items: newItems });
                        }}
                      />

                      <span style={{ fontSize: 12, fontWeight: 700, color: "#0f766e" }}>
                        ₹{lineTot.toFixed(2)}
                      </span>

                      {purchaseForm.items.length > 1 && (
                        <button
                          type="button"
                          className="icon-action-btn"
                          onClick={() => {
                            const newItems = purchaseForm.items.filter((_, idx) => idx !== index);
                            setPurchaseForm({ ...purchaseForm, items: newItems });
                          }}
                        >
                          <Trash2 size={13} />
                        </button>
                      )}
                    </div>
                  );
                })}
              </div>

              <div
                style={{
                  background: "#f8fafc",
                  border: "1px solid #e2e8f0",
                  borderRadius: 8,
                  padding: "14px 18px",
                  marginTop: 16,
                  display: "flex",
                  justifyContent: "flex-end",
                  gap: 24,
                }}
              >
                <div style={{ textAlign: "right" }}>
                  <span style={{ fontSize: 11, color: "#64748b", textTransform: "uppercase" }}>Subtotal</span>
                  <div style={{ font: "700 16px Manrope", color: "#0f172a" }}>₹{calculatedSubtotal.toFixed(2)}</div>
                </div>
                <div style={{ textAlign: "right" }}>
                  <span style={{ fontSize: 11, color: "#64748b", textTransform: "uppercase" }}>Applicable Tax</span>
                  <div style={{ font: "700 16px Manrope", color: "#0f172a" }}>₹{calculatedTax.toFixed(2)}</div>
                </div>
                <div style={{ textAlign: "right" }}>
                  <span style={{ fontSize: 11, color: "#64748b", textTransform: "uppercase" }}>Grand Total</span>
                  <div style={{ font: "800 18px Manrope", color: "#0f766e" }}>₹{calculatedTotal.toFixed(2)}</div>
                </div>
              </div>

              <div className="form-group full" style={{ marginTop: 14 }}>
                <label>Notes & Instructions</label>
                <textarea
                  rows={2}
                  value={purchaseForm.notes}
                  onChange={(e) => setPurchaseForm({ ...purchaseForm, notes: e.target.value })}
                  placeholder="Delivery terms, storage location, vendor terms..."
                />
              </div>

              <div className="modal-footer">
                <button type="button" className="btn-secondary" onClick={() => setShowPurchaseModal(false)}>
                  Cancel
                </button>
                <button
                  type="button"
                  className="btn-secondary"
                  disabled={isSubmitting}
                  onClick={() => handleSavePurchase(false)}
                >
                  Save as Draft
                </button>
                <button
                  type="button"
                  className="btn-primary"
                  disabled={isSubmitting}
                  onClick={() => handleSavePurchase(true)}
                >
                  {isSubmitting ? "Posting..." : "Confirm & Post Stock"}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* PURCHASE DETAILS MODAL */}
      {/* ============================================================ */}
      {selectedPurchaseDetails && (
        <div className="modal-overlay">
          <div className="modal-dialog wide">
            <div className="modal-header">
              <div>
                <h3>Purchase Order: {selectedPurchaseDetails.purchase_number}</h3>
                <p>Status: <span className={`badge-status ${selectedPurchaseDetails.status}`}>{selectedPurchaseDetails.status.toUpperCase()}</span></p>
              </div>
              <button className="btn-close-modal" onClick={() => setSelectedPurchaseDetails(null)}><X size={18} /></button>
            </div>
            <div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 14, background: "#f8fafc", padding: 14, borderRadius: 8, marginBottom: 16 }}>
                <div>
                  <small style={{ fontSize: 11, color: "#64748b" }}>Supplier</small>
                  <div style={{ fontWeight: 600 }}>{selectedPurchaseDetails.supplier_name} ({selectedPurchaseDetails.supplier_code})</div>
                </div>
                <div>
                  <small style={{ fontSize: 11, color: "#64748b" }}>Purchase Date</small>
                  <div style={{ fontWeight: 600 }}>{new Date(selectedPurchaseDetails.purchase_date).toLocaleDateString()}</div>
                </div>
                <div>
                  <small style={{ fontSize: 11, color: "#64748b" }}>Supplier Invoice</small>
                  <div style={{ fontWeight: 600 }}>{selectedPurchaseDetails.supplier_invoice_no || "N/A"}</div>
                </div>
              </div>

              <h4>Line Items</h4>
              <div className="table-responsive-container">
                <table className="modern-table">
                  <thead>
                    <tr>
                      <th>Item</th>
                      <th className="align-right">Quantity</th>
                      <th className="align-right">Rate</th>
                      <th className="align-right">Tax %</th>
                      <th className="align-right">Subtotal</th>
                      <th className="align-right">Total</th>
                    </tr>
                  </thead>
                  <tbody>
                    {selectedPurchaseDetails.items.map((it) => (
                      <tr key={it.id}>
                        <td><b>{it.inventory_item_name}</b> ({it.inventory_item_code})</td>
                        <td className="align-right">{it.quantity} {it.unit}</td>
                        <td className="align-right">₹{Number(it.unit_rate).toFixed(2)}</td>
                        <td className="align-right">{it.tax_pct}%</td>
                        <td className="align-right">₹{Number(it.line_subtotal).toFixed(2)}</td>
                        <td className="align-right"><strong>₹{Number(it.line_total).toFixed(2)}</strong></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div style={{ textAlign: "right", marginTop: 14 }}>
                <span style={{ fontSize: 12, color: "#64748b" }}>Grand Total: </span>
                <strong style={{ fontSize: 18, color: "#0f766e" }}>₹{Number(selectedPurchaseDetails.total_amount).toFixed(2)}</strong>
              </div>

              <div className="modal-footer">
                <button className="btn-secondary" onClick={() => setSelectedPurchaseDetails(null)}>Close</button>
                {selectedPurchaseDetails.status === "draft" && isPurchasingAdmin && (
                  <button
                    className="btn-primary"
                    onClick={() => handleConfirmExistingPurchase(selectedPurchaseDetails.id, selectedPurchaseDetails.purchase_number)}
                  >
                    Confirm & Post Stock
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* SUPPLIER MODAL */}
      {/* ============================================================ */}
      {showSupplierModal && (
        <div className="modal-overlay">
          <div className="modal-dialog">
            <div className="modal-header">
              <div>
                <h3>{editingSupplier ? "Edit Supplier Record" : "Add Approved Supplier"}</h3>
                <p>Maintain vendor masters for ingredients, packaging, and logistics</p>
              </div>
              <button className="btn-close-modal" onClick={() => setShowSupplierModal(false)}><X size={18} /></button>
            </div>
            <form onSubmit={handleSaveSupplier}>
              <div className="form-grid">
                <div className="form-group">
                  <label>Supplier Code *</label>
                  <input
                    required
                    disabled={!!editingSupplier}
                    value={supplierForm.code}
                    onChange={(e) => setSupplierForm({ ...supplierForm, code: e.target.value.toUpperCase() })}
                    placeholder="e.g. SUP-FLOUR"
                  />
                </div>
                <div className="form-group">
                  <label>Supplier Name *</label>
                  <input
                    required
                    value={supplierForm.name}
                    onChange={(e) => setSupplierForm({ ...supplierForm, name: e.target.value })}
                    placeholder="e.g. Sri Annapoorna Agro Mills"
                  />
                </div>
                <div className="form-group">
                  <label>Contact Person</label>
                  <input
                    value={supplierForm.contact_person}
                    onChange={(e) => setSupplierForm({ ...supplierForm, contact_person: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>Phone Number</label>
                  <input
                    value={supplierForm.phone}
                    onChange={(e) => setSupplierForm({ ...supplierForm, phone: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>Email Address</label>
                  <input
                    type="email"
                    value={supplierForm.email}
                    onChange={(e) => setSupplierForm({ ...supplierForm, email: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>City</label>
                  <input
                    value={supplierForm.city}
                    onChange={(e) => setSupplierForm({ ...supplierForm, city: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>State</label>
                  <input
                    value={supplierForm.state}
                    onChange={(e) => setSupplierForm({ ...supplierForm, state: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>GSTIN</label>
                  <input
                    value={supplierForm.gstin}
                    onChange={(e) => setSupplierForm({ ...supplierForm, gstin: e.target.value.toUpperCase() })}
                  />
                </div>
                <div className="form-group full">
                  <label>Payment Terms</label>
                  <input
                    value={supplierForm.payment_terms}
                    onChange={(e) => setSupplierForm({ ...supplierForm, payment_terms: e.target.value })}
                    placeholder="Net 30"
                  />
                </div>
                <div className="form-group full">
                  <label>Postal Address</label>
                  <textarea
                    rows={2}
                    value={supplierForm.address}
                    onChange={(e) => setSupplierForm({ ...supplierForm, address: e.target.value })}
                  />
                </div>
              </div>

              <div className="modal-footer">
                <button type="button" className="btn-secondary" onClick={() => setShowSupplierModal(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn-primary" disabled={isSubmitting}>
                  {isSubmitting ? "Saving..." : (editingSupplier ? "Save Changes" : "Register Supplier")}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* SUPPLIER HISTORY MODAL */}
      {/* ============================================================ */}
      {selectedSupplierForHistory && (
        <div className="modal-overlay">
          <div className="modal-dialog wide">
            <div className="modal-header">
              <div>
                <h3>Purchase History: {selectedSupplierForHistory.name}</h3>
                <p>Complete procurement record from this approved supplier</p>
              </div>
              <button className="btn-close-modal" onClick={() => setSelectedSupplierForHistory(null)}><X size={18} /></button>
            </div>
            <div className="table-responsive-container">
              <table className="modern-table">
                <thead>
                  <tr>
                    <th>PO Number</th>
                    <th>Date</th>
                    <th>Invoice No</th>
                    <th className="align-right">Subtotal</th>
                    <th className="align-right">Tax</th>
                    <th className="align-right">Total Amount</th>
                    <th className="align-center">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {supplierHistoryList.map((po) => (
                    <tr key={po.id}>
                      <td><span className="code-badge emerald">{po.purchase_number}</span></td>
                      <td>{new Date(po.purchase_date).toLocaleDateString()}</td>
                      <td><code>{po.supplier_invoice_no || "—"}</code></td>
                      <td className="align-right">₹{Number(po.subtotal).toFixed(2)}</td>
                      <td className="align-right">₹{Number(po.tax_amount).toFixed(2)}</td>
                      <td className="align-right"><strong>₹{Number(po.total_amount).toFixed(2)}</strong></td>
                      <td className="align-center">
                        <span className={`badge-status ${po.status}`}>{po.status.toUpperCase()}</span>
                      </td>
                    </tr>
                  ))}
                  {supplierHistoryList.length === 0 && (
                    <tr>
                      <td colSpan={7}>
                        <div className="empty-state-box">
                          <p>No purchase orders found for this supplier yet.</p>
                        </div>
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
            <div className="modal-footer">
              <button className="btn-secondary" onClick={() => setSelectedSupplierForHistory(null)}>Close</button>
            </div>
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* STOCK ADJUSTMENT MODAL */}
      {/* ============================================================ */}
      {showAdjustmentModal && (
        <div className="modal-overlay">
          <div className="modal-dialog">
            <div className="modal-header">
              <div>
                <h3>Authorized Stock Adjustment</h3>
                <p>Post traceable variance corrections to the append-only stock ledger</p>
              </div>
              <button className="btn-close-modal" onClick={() => setShowAdjustmentModal(false)}><X size={18} /></button>
            </div>
            <form onSubmit={handleSaveAdjustment}>
              <div className="form-grid">
                <div className="form-group full">
                  <label>Target Inventory Item *</label>
                  <select
                    value={adjustmentForm.inventory_item_id}
                    onChange={(e) => {
                      const id = Number(e.target.value);
                      const it = inventory.find(i => i.id === id);
                      setAdjustmentForm({
                        ...adjustmentForm,
                        inventory_item_id: id,
                        unit: it?.base_unit || "kg"
                      });
                    }}
                  >
                    {inventory.map((i) => (
                      <option key={i.id} value={i.id}>{i.name} ({i.code} - {i.category})</option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label>Adjustment Type *</label>
                  <select
                    value={adjustmentForm.adjustment_type}
                    onChange={(e) => setAdjustmentForm({ ...adjustmentForm, adjustment_type: e.target.value })}
                  >
                    <option value="positive">Positive Count (+)</option>
                    <option value="negative">Negative Count (-)</option>
                    <option value="damage">Damage Discard (-)</option>
                    <option value="wastage">Factory Wastage (-)</option>
                    <option value="opening_correction">Opening Correction</option>
                  </select>
                </div>
                <div className="form-group">
                  <label>Quantity *</label>
                  <input
                    required
                    value={adjustmentForm.quantity}
                    onChange={(e) => setAdjustmentForm({ ...adjustmentForm, quantity: e.target.value })}
                  />
                </div>
                <div className="form-group full">
                  <label>Reason *</label>
                  <input
                    required
                    value={adjustmentForm.reason}
                    onChange={(e) => setAdjustmentForm({ ...adjustmentForm, reason: e.target.value })}
                    placeholder="e.g. Physical inventory recount variance"
                  />
                </div>
                <div className="form-group full">
                  <label>Supporting Notes</label>
                  <textarea
                    rows={2}
                    value={adjustmentForm.notes}
                    onChange={(e) => setAdjustmentForm({ ...adjustmentForm, notes: e.target.value })}
                    placeholder="Bay location, audit reference number..."
                  />
                </div>
              </div>

              <div className="modal-footer">
                <button type="button" className="btn-secondary" onClick={() => setShowAdjustmentModal(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn-primary" disabled={isSubmitting}>
                  {isSubmitting ? "Posting..." : "Post Adjustment"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* PRODUCT MODAL */}
      {/* ============================================================ */}
      {showProductModal && (
        <div className="modal-overlay">
          <div className="modal-dialog">
            <div className="modal-header">
              <div>
                <h3>{editingProduct ? "Edit Product Master" : "Add Finished Product SKU"}</h3>
                <p>Packaged food goods, pack sizes, selling rates, and GST classifications</p>
              </div>
              <button className="btn-close-modal" onClick={() => setShowProductModal(false)}><X size={18} /></button>
            </div>
            <form onSubmit={handleSaveProduct}>
              <div className="form-grid">
                <div className="form-group">
                  <label>SKU Code *</label>
                  <input
                    required
                    disabled={!!editingProduct}
                    value={productForm.sku}
                    onChange={(e) => setProductForm({ ...productForm, sku: e.target.value.toUpperCase() })}
                    placeholder="e.g. MUR-200"
                  />
                </div>
                <div className="form-group">
                  <label>Product Name *</label>
                  <input
                    required
                    value={productForm.name}
                    onChange={(e) => setProductForm({ ...productForm, name: e.target.value })}
                    placeholder="e.g. Murukku 200 g"
                  />
                </div>
                <div className="form-group">
                  <label>Pack Size (grams) *</label>
                  <input
                    type="number"
                    required
                    value={productForm.pack_size_g}
                    onChange={(e) => setProductForm({ ...productForm, pack_size_g: Number(e.target.value) })}
                  />
                </div>
                <div className="form-group">
                  <label>Selling Price (₹) *</label>
                  <input
                    required
                    value={productForm.selling_price}
                    onChange={(e) => setProductForm({ ...productForm, selling_price: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>GST Rate (%) *</label>
                  <input
                    required
                    value={productForm.gst_rate}
                    onChange={(e) => setProductForm({ ...productForm, gst_rate: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>HSN Code *</label>
                  <input
                    required
                    value={productForm.hsn_code}
                    onChange={(e) => setProductForm({ ...productForm, hsn_code: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>Category</label>
                  <input
                    value={productForm.category}
                    onChange={(e) => setProductForm({ ...productForm, category: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>Unit</label>
                  <input
                    value={productForm.unit}
                    onChange={(e) => setProductForm({ ...productForm, unit: e.target.value })}
                  />
                </div>
                <div className="form-group full">
                  <label>Description</label>
                  <textarea
                    rows={2}
                    value={productForm.description}
                    onChange={(e) => setProductForm({ ...productForm, description: e.target.value })}
                  />
                </div>
              </div>

              <div className="modal-footer">
                <button type="button" className="btn-secondary" onClick={() => setShowProductModal(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn-primary" disabled={isSubmitting}>
                  {isSubmitting ? "Saving..." : (editingProduct ? "Save Changes" : "Create Product")}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* CUSTOMER MODAL */}
      {/* ============================================================ */}
      {showCustomerModal && (
        <div className="modal-overlay">
          <div className="modal-dialog">
            <div className="modal-header">
              <div>
                <h3>{editingCustomer ? "Edit Customer Record" : "Register Trade Customer"}</h3>
                <p>Retailer and distributor profile with interstate state code and GSTIN</p>
              </div>
              <button className="btn-close-modal" onClick={() => setShowCustomerModal(false)}><X size={18} /></button>
            </div>
            <form onSubmit={handleSaveCustomer}>
              <div className="form-grid">
                <div className="form-group">
                  <label>Customer Code *</label>
                  <input
                    required
                    disabled={!!editingCustomer}
                    value={customerForm.code}
                    onChange={(e) => setCustomerForm({ ...customerForm, code: e.target.value.toUpperCase() })}
                    placeholder="e.g. RET-C"
                  />
                </div>
                <div className="form-group">
                  <label>Business Name *</label>
                  <input
                    required
                    value={customerForm.name}
                    onChange={(e) => setCustomerForm({ ...customerForm, name: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>Type *</label>
                  <select
                    value={customerForm.customer_type}
                    onChange={(e) => setCustomerForm({ ...customerForm, customer_type: e.target.value })}
                  >
                    <option value="retailer">Retailer</option>
                    <option value="distributor">Distributor</option>
                    <option value="wholesaler">Wholesaler</option>
                  </select>
                </div>
                <div className="form-group">
                  <label>State *</label>
                  <input
                    required
                    value={customerForm.state}
                    onChange={(e) => setCustomerForm({ ...customerForm, state: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>State Code (2-digit) *</label>
                  <input
                    required
                    maxLength={2}
                    value={customerForm.state_code}
                    onChange={(e) => setCustomerForm({ ...customerForm, state_code: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>GSTIN</label>
                  <input
                    value={customerForm.gstin}
                    onChange={(e) => setCustomerForm({ ...customerForm, gstin: e.target.value.toUpperCase() })}
                  />
                </div>
                <div className="form-group">
                  <label>Contact Person</label>
                  <input
                    value={customerForm.contact_person}
                    onChange={(e) => setCustomerForm({ ...customerForm, contact_person: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>Phone Number</label>
                  <input
                    value={customerForm.phone}
                    onChange={(e) => setCustomerForm({ ...customerForm, phone: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>City</label>
                  <input
                    value={customerForm.city}
                    onChange={(e) => setCustomerForm({ ...customerForm, city: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>Email</label>
                  <input
                    type="email"
                    value={customerForm.email}
                    onChange={(e) => setCustomerForm({ ...customerForm, email: e.target.value })}
                  />
                </div>
                <div className="form-group full">
                  <label>Address</label>
                  <textarea
                    rows={2}
                    value={customerForm.address}
                    onChange={(e) => setCustomerForm({ ...customerForm, address: e.target.value })}
                  />
                </div>
              </div>

              <div className="modal-footer">
                <button type="button" className="btn-secondary" onClick={() => setShowCustomerModal(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn-primary" disabled={isSubmitting}>
                  {isSubmitting ? "Saving..." : (editingCustomer ? "Save Changes" : "Register Customer")}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* INVENTORY ITEM MODAL */}
      {/* ============================================================ */}
      {showInventoryModal && (
        <div className="modal-overlay">
          <div className="modal-dialog">
            <div className="modal-header">
              <div>
                <h3>Create Inventory Item</h3>
                <p>Register raw material, packaging, or finished good with opening stock receipt</p>
              </div>
              <button className="btn-close-modal" onClick={() => setShowInventoryModal(false)}><X size={18} /></button>
            </div>
            <form onSubmit={handleSaveInventory}>
              <div className="form-grid">
                <div className="form-group">
                  <label>Item Code *</label>
                  <input
                    required
                    value={invForm.code}
                    onChange={(e) => setInvForm({ ...invForm, code: e.target.value.toUpperCase() })}
                    placeholder="e.g. JEERA"
                  />
                </div>
                <div className="form-group">
                  <label>Item Name *</label>
                  <input
                    required
                    value={invForm.name}
                    onChange={(e) => setInvForm({ ...invForm, name: e.target.value })}
                    placeholder="e.g. Cumin Seeds"
                  />
                </div>
                <div className="form-group">
                  <label>Category *</label>
                  <select
                    value={invForm.category}
                    onChange={(e) => setInvForm({ ...invForm, category: e.target.value })}
                  >
                    <option value="raw_material">Raw Material</option>
                    <option value="packaging">Packaging Material</option>
                    <option value="finished_goods">Finished Goods</option>
                  </select>
                </div>
                <div className="form-group">
                  <label>Base Unit *</label>
                  <select
                    value={invForm.base_unit}
                    onChange={(e) => setInvForm({ ...invForm, base_unit: e.target.value })}
                  >
                    <option value="kg">Kilogram (kg)</option>
                    <option value="litre">Litre (litre)</option>
                    <option value="piece">Piece (piece)</option>
                    <option value="packet">Packet (packet)</option>
                  </select>
                </div>
                <div className="form-group">
                  <label>Reorder Alert Level *</label>
                  <input
                    required
                    value={invForm.reorder_level}
                    onChange={(e) => setInvForm({ ...invForm, reorder_level: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>Opening Quantity *</label>
                  <input
                    required
                    value={invForm.opening_quantity}
                    onChange={(e) => setInvForm({ ...invForm, opening_quantity: e.target.value })}
                  />
                </div>
                <div className="form-group full">
                  <label>Opening Unit Cost (₹) *</label>
                  <input
                    required
                    value={invForm.opening_unit_cost}
                    onChange={(e) => setInvForm({ ...invForm, opening_unit_cost: e.target.value })}
                  />
                </div>
              </div>

              <div className="modal-footer">
                <button type="button" className="btn-secondary" onClick={() => setShowInventoryModal(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn-primary" disabled={isSubmitting}>
                  {isSubmitting ? "Creating..." : "Create Item & Ledger Entry"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* BOM RECIPE MODAL */}
      {/* ============================================================ */}
      {showBOMModal && (
        <div className="modal-overlay">
          <div className="modal-dialog wide">
            <div className="modal-header">
              <div>
                <h3>Create Bill of Materials (BOM Formula)</h3>
                <p>Standard manufacturing batch formula with recipe components</p>
              </div>
              <button className="btn-close-modal" onClick={() => setShowBOMModal(false)}><X size={18} /></button>
            </div>
            <form onSubmit={handleSaveBOM}>
              <div className="form-grid">
                <div className="form-group">
                  <label>Target Finished Product *</label>
                  <select
                    value={bomForm.product_id}
                    onChange={(e) => setBomForm({ ...bomForm, product_id: Number(e.target.value) })}
                  >
                    {products.map((p) => (
                      <option key={p.id} value={p.id}>{p.name} ({p.sku})</option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label>Recipe Version *</label>
                  <input
                    type="number"
                    value={bomForm.version}
                    onChange={(e) => setBomForm({ ...bomForm, version: Number(e.target.value) })}
                  />
                </div>
                <div className="form-group full">
                  <label>Batch Yield (Packets) *</label>
                  <input
                    type="number"
                    value={bomForm.batch_yield_packets}
                    onChange={(e) => setBomForm({ ...bomForm, batch_yield_packets: Number(e.target.value) })}
                  />
                </div>
              </div>

              <div style={{ marginTop: 16 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
                  <h4 style={{ margin: 0, fontSize: 13, textTransform: "uppercase", color: "#475569" }}>
                    Components per Batch
                  </h4>
                  <button
                    type="button"
                    className="btn-secondary"
                    style={{ padding: "4px 10px", fontSize: 11 }}
                    onClick={() => {
                      setBomForm({
                        ...bomForm,
                        items: [
                          ...bomForm.items,
                          { inventory_item_id: inventory[0]?.id || 1, quantity: "1.000", unit: "kg" },
                        ],
                      });
                    }}
                  >
                    <Plus size={12} /> Add Component
                  </button>
                </div>

                {bomForm.items.map((row, index) => (
                  <div
                    key={index}
                    style={{
                      display: "grid",
                      gridTemplateColumns: "2fr 1fr 1fr auto",
                      gap: 8,
                      marginBottom: 8,
                      alignItems: "center",
                    }}
                  >
                    <select
                      value={row.inventory_item_id}
                      onChange={(e) => {
                        const newItems = [...bomForm.items];
                        newItems[index].inventory_item_id = Number(e.target.value);
                        setBomForm({ ...bomForm, items: newItems });
                      }}
                    >
                      {inventory.map((inv) => (
                        <option key={inv.id} value={inv.id}>
                          {inv.name} ({inv.code} - {inv.category})
                        </option>
                      ))}
                    </select>

                    <input
                      placeholder="Quantity"
                      value={row.quantity}
                      onChange={(e) => {
                        const newItems = [...bomForm.items];
                        newItems[index].quantity = e.target.value;
                        setBomForm({ ...bomForm, items: newItems });
                      }}
                    />

                    <input
                      placeholder="Unit"
                      value={row.unit}
                      onChange={(e) => {
                        const newItems = [...bomForm.items];
                        newItems[index].unit = e.target.value;
                        setBomForm({ ...bomForm, items: newItems });
                      }}
                    />

                    {bomForm.items.length > 1 && (
                      <button
                        type="button"
                        className="icon-action-btn"
                        onClick={() => {
                          const newItems = bomForm.items.filter((_, idx) => idx !== index);
                          setBomForm({ ...bomForm, items: newItems });
                        }}
                      >
                        <Trash2 size={13} />
                      </button>
                    )}
                  </div>
                ))}
              </div>

              <div className="modal-footer">
                <button type="button" className="btn-secondary" onClick={() => setShowBOMModal(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn-primary" disabled={isSubmitting}>
                  {isSubmitting ? "Saving..." : "Save BOM Recipe"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
