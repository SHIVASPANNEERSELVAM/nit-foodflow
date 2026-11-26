# FOODFLOW ERP — Phases 1–6 Complete: GST, Financial & Business Reporting Engine

FOODFLOW ERP is an enterprise Order-to-Audit ERP web application purpose-built for packaged South Indian snack manufacturing companies.

Phase 6 implements a centralized **GST, Financial & Business Reporting Engine**: Outward Supply & GSTR-1 support summaries, Recorded Input Tax & GST Reconciliation, Sales & Purchase Registers, Inventory Summary/Ledger/Valuation/Reconciliation, Production Variance/Yield/Costing analytics with packaging validation warnings, Receivables Ageing & Collections integration, Operational Financial Summary, Read-Only Audit Trail reports, Consolidated Executive Reporting Dashboard, and downloadable **CSV, Excel (.xlsx), and PDF** exports with strict backend RBAC.

---

## 🏗️ Technology Stack

- **Backend**: Python 3.12, FastAPI 0.115+, Uvicorn 0.34+, SQLAlchemy 2.0 ORM, Pydantic v2
- **PDF Generation**: `fpdf2` 2.9+ (pure Python, high performance, zero external runtime binaries)
- **Database**: PostgreSQL 16 (`psycopg 3` binary driver, Alembic migrations `0001` through `0006`)
- **Security**: JWT Bearer Tokens (HS256, `python-jose`), Passlib (`bcrypt 4.0`)
- **Frontend**: React 19, TypeScript 5, Vite 8, Lucide React icons, Recharts for visual analytics
- **Testing**: Pytest 9.2+, Starlette TestClient, HTTPX (**50/50 automated tests passing across all 5 phases**)
- **Financial Integrity**: Python `Decimal` and PostgreSQL `NUMERIC(14,2)` — zero floating-point math for money

---

## 👥 Roles & Access Control Matrix (Backend Enforced)

| Operational Resource | Factory Owner (`owner`) | Factory Admin (`admin`) | Field Salesman (`salesman`) | Production Supervisor (`production`) | Senior Accountant (`accountant`) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **System Dashboard** | Full Overview | Admin Desk | Catalog & Field Sales | Floor & Materials | Financial & Audit |
| **Payments & Allocations** | Record / Allocate / Reverse | Record / Allocate / Reverse | Read-Only | ❌ **Forbidden (403)** | Record / Allocate / Reverse |
| **Payment Receipt PDF** | View / Download | View / Download | View / Download | ❌ **Forbidden (403)** | View / Download |
| **Receivables & Ageing** | Full Analytics | Full Analytics | View Assigned | ❌ **Forbidden (403)** | Full Analytics & Ledger |
| **Customer Ledger** | View & Reconcile | View & Reconcile | View Assigned | ❌ **Forbidden (403)** | View & Reconcile |
| **Payment Reminders** | Log & View | Log & View | Log & View | ❌ **Forbidden (403)** | Log & View |
| **Sales Orders (Create/Edit)** | Full Access | Full Access | Create & Edit Own Drafts | Read-Only | Read-Only |
| **Sales Order Approval/Reject** | Approve / Reject | Approve / Reject | ❌ **Forbidden (403)** | ❌ **Forbidden (403)** | ❌ **Forbidden (403)** |
| **GST Tax Invoices & PDF** | Generate / View | Generate / View | View / Download PDF | View Only | View / Download PDF |
| **Sales Goods Dispatch** | Execute Dispatch | Execute Dispatch | ❌ **Forbidden (403)** | Execute Dispatch | Read-Only |
| **Production Work Orders** | Read / Approve / Cancel | Manage / Approve / Cancel | ❌ **Forbidden (403)** | Create / Issue / Execute / Complete | Read-Only |
| **Material Issues & Execution** | Read / Manage | Read / Manage | ❌ **Forbidden (403)** | Issue / Execute / Complete | Read-Only |
| **Purchase Orders** | Read / Confirm | Create / Confirm | ❌ **Forbidden (403)** | Read-Only (Cannot Confirm) | Read-Only (Cannot Confirm) |
| **Stock Adjustments** | Read / Create | Read / Create | ❌ **Forbidden (403)** | ❌ **Forbidden (403)** | Read-Only |
| **Suppliers Master** | Read / Write | Read / Write | ❌ **Forbidden (403)** | Read-Only | Read-Only |
| **Customers Master** | Read / Write | Read / Write | Read-Only | ❌ **Forbidden (403)** | Read-Only |
| **Products Master** | Read / Write | Read / Write | Read-Only | Read-Only | Read-Only |
| **Audit Trail Logs** | Read-Only | Read-Only | ❌ **Forbidden (403)** | ❌ **Forbidden (403)** | Read-Only |

---

## 🔑 Demo Benchmark Accounts

All demo accounts share the password: `Foodflow@123`

| Full Name | Email Address | Role | Operational Responsibilities |
| :--- | :--- | :--- | :--- |
| **Foodflow Owner** | `owner@foodflow.local` | `owner` | Executive business oversight, financial audit, sales approvals, payments |
| **Factory Admin** | `admin@foodflow.local` | `admin` | Order approval, GST invoicing, purchase orders, payments, master data |
| **Salesman A** | `salesman.a@foodflow.local` | `salesman` | Tamil Nadu retail sales order entry, field catalog, reminders |
| **Salesman B** | `salesman.b@foodflow.local` | `salesman` | Inter-state distributor accounts, restocking orders, reminders |
| **Production Supervisor** | `production@foodflow.local` | `production` | Work orders, BOM availability, warehouse dispatch execution |
| **Senior Accountant** | `accountant@foodflow.local` | `accountant` | Payments recording, multi-invoice allocation, AR ageing, customer ledger |

---

## 📦 Phase 5 Benchmark Scenarios (Verified)

### Benchmark Scenario 1: Retailer A Payment & Allocation (Section 8 Benchmark)
- **Customer**: Retailer A Supermarket (`RET-A`).
- **Initial Invoice**: `INV-202611-0001` with Total = **₹7,875.00** (Intra-State GST: CGST ₹187.50 + SGST ₹187.50).
- **Payment Received**: ₹4,000.00 via Bank Transfer (NEFT/RTGS Ref: `TXN-RET-A-4000`).
- **Receipt Generated**: `REC-202611-0001` with downloadable PDF and amount in words (*"Four Thousand Rupees Only"*).
- **Allocation Executed**:
  - Allocated to `INV-202611-0001`: **₹4,000.00**.
  - Invoice Total: **₹7,875.00**.
  - Paid Amount: **₹4,000.00**.
  - Outstanding Due: **₹3,875.00**.
  - Invoice Status: Transitions to `partially_paid`.
  - Unallocated Advance: **₹0.00**.

### Benchmark Scenario 2: Second Payment Completing Invoice
- **Payment Received**: ₹3,875.00 via UPI (Ref: `UPI-RET-A-FINAL`).
- **Allocation Executed**:
  - Allocated to `INV-202611-0001`: **₹3,875.00**.
  - Paid Amount: **₹7,875.00**.
  - Outstanding Due: **₹0.00**.
  - Invoice Status: Transitions to `paid`.

### Benchmark Scenario 3: Customer Advance & Multi-Invoice Allocation
- **Payment Received**: Advance of **₹10,000.00** from Distributor B (`DIST-B`).
- **Initial Unallocated Advance**: **₹10,000.00** visible on Receivables Dashboard.
- **Later Allocation**:
  - Allocated ₹6,300.00 to Invoice `INV-DIST-B`.
  - Remaining Unallocated Advance: **₹3,700.00** preserved for future orders.

### Benchmark Scenario 4: Customer Ledger Accounting Identity
- Chronological debit (invoices) and credit (payments) entries tracked per customer.
- Automated reconciliation assertion verified:
  $$\sum \text{Invoiced} - \sum \text{Paid} = \sum \text{Outstanding Invoices} - \sum \text{Unallocated Advances} = \text{Closing Balance}$$

---

## 🚀 Windows Native Execution Instructions

### 1. Database Service (PostgreSQL 16)
PostgreSQL runs directly as a Windows background daemon without Docker:
```powershell
& "C:\Users\shiva\Downloads\foodflow_erp_phase1\pgsql\bin\postgres.exe" -D "C:\Users\shiva\Downloads\foodflow_erp_phase1\pgsql\data"
```

### 2. Backend Application (FastAPI)
```powershell
cd "C:\Users\shiva\Downloads\foodflow_erp_phase1\foodflow_erp_phase1\backend"
.\.venv\Scripts\Activate.ps1
# Apply migrations up to head (0006_phase5_payments_receivable)
python -m alembic upgrade head
# Start FastAPI API server on port 8000
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 3. Frontend Application (React + Vite)
```powershell
$env:PATH = "C:\Program Files\nodejs;$env:PATH"
cd "C:\Users\shiva\Downloads\foodflow_erp_phase1\foodflow_erp_phase1\frontend"
npm run dev -- --host 127.0.0.1 --port 5173
```
- Open browser at `http://127.0.0.1:5173`
- Switch between demo accounts in 1-click using the header account switcher.
- Access **Payments & Ledger** under Operations in the sidebar.

### 4. Running Automated Tests
```powershell
cd "C:\Users\shiva\Downloads\foodflow_erp_phase1\foodflow_erp_phase1\backend"
# Run complete test suite (50 tests across Phases 1, 2, 3, 4 & 5)
.\.venv\Scripts\python.exe -m pytest tests/ -v
```

---

## ✅ Verified Quality Summary

- **Phase 1 Foundation**: 17 tests passed (JWT auth, RBAC, master catalogs, baseline BOMs).
- **Phase 2 Purchasing & Valuation**: 9 tests passed (Suppliers, PO lifecycle, weighted average valuation, stock adjustments).
- **Phase 3 Manufacturing**: 9 tests passed (Work orders, BOM availability, material issues, production costing, yield & consumption variances).
- **Phase 4 Sales & Invoicing**: 5 tests passed (Dual-state GST calculation, GST invoice generation, downloadable PDF invoices, over-dispatch & shortage prevention, partial dispatch, customer receivables).
- **Phase 5 Payments & Receivables**: 10 tests passed (Retailer A mandatory benchmark, multi-invoice allocation, advance handling, allocation reversal, customer ledger reconciliation, AR ageing buckets, PDF receipts, reminder tracking, RBAC security).
- **Phase 6 GST, Financial & Business Reporting**: 10 tests passed (Date presets, GST outward/inward/reconciliation, sales & purchase registers, stock summary/ledger/valuation/reconciliation, production variance/yield/costing, financial summary, audit trail RBAC, CSV/XLSX/PDF exports).
- **Phase 6.1 Data Integrity & Reconciliation**: 4 tests passed (Duplicate movement protection, transaction rollback, reconciliation adjustment, isolated `foodflow_test` DB).
- **Phase 7 Owner Intelligence & Smart Alerts**: 8 tests passed (Executive KPIs, date filters, previous-period comparison, inventory thresholds & insufficient-history guard, production yield, idempotent alerts, acknowledge/resolve history, RBAC).
- **Phase 8 Advanced Manufacturing & Automation**: 6 tests passed (Batch traceability & genealogy, expiry & FEFO allocation, quarantine/write-off, MRP production planning, purchase suggestions, supplier performance, expenses & supplier AP, workflow automation).
- **Phase 9 Production Readiness & Security Hardening**: 5 tests passed (Security headers, login rate limiting `429`, JWT rejection `401`, SQLi resilience, comprehensive RBAC matrix).
- **Total Tests Passing**: **83 / 83 (100%)**
- **Frontend Production Build**: `tsc && vite build` compiled in **1.02s** with **0 TypeScript errors**.
- **Release Documentation**: See `docs/PHASE9_AUDIT.md`, `docs/PHASE9_TEST_REPORT.md`, `docs/DEPLOYMENT_GUIDE.md`, `docs/ARCHITECTURE.md`, and `docs/DEMO_GUIDE.md`.

---

## 📊 Phase 6 Reporting & Export Usage

- Open **Reports & Analytics** in the sidebar to access:
  - **Reporting Dashboard**, **GST Reports**, **Outward Supply**, **Input Tax**, **Sales Register**, **Purchase Register**, **Stock Summary**, **Stock Ledger**, **Stock Valuation**, **Production Reports**, **Receivables Reports**, **Financial Summary**, **Audit Reports**, and **Export Center**.
- **Exports**: Every authorized report supports 1-click download in **CSV** (`UTF-8` with BOM), **Excel (.xlsx)** (`Summary` + formatted `Report Data` sheet with INR currency formatting), and **PDF** (landscape A4 with FOODFLOW branding and page numbers) via `/api/reports/export/{report_name}?format=csv|xlsx|pdf`.
