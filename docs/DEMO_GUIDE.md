# FOODFLOW ERP — Final 8-Minute Executive Demo Guide (`DEMO_GUIDE.md`)

All demo accounts use password: `Foodflow@123`.

1. **Minute 1 — Login & Role-Based Executive Overview (`owner@foodflow.local`)**
   - Open `http://127.0.0.1:5173`.
   - Log in as **Foodflow Owner** (`owner@foodflow.local`).
   - Open **Owner Intelligence** (`Phase 7`): review the 8 live KPIs with previous-period comparisons, revenue vs. collections charts, and click **Smart Alerts** to evaluate and acknowledge/resolve live alerts.

2. **Minute 2 — Purchasing & Weighted-Average Costing (`admin@foodflow.local`)**
   - Switch to **Factory Admin** using the header 1-click account switcher.
   - Open **Purchases**, inspect or confirm a supplier Purchase Order (e.g., 60 kg Flour @ ₹45/kg), and verify **Inventory** weighted-average cost updates cleanly.

3. **Minute 3 — Batch Traceability & Shelf-Life FEFO (`Batches & Genealogy`, `Expiry & FEFO`)**
   - Open **Batches & Genealogy** under **Manufacturing & Automation**: create or inspect a raw material batch, open **Genealogy** to view Forward & Backward traceability links.
   - Open **Expiry & FEFO** to view expiry risk buckets and Quarantine/Write-Off approvals.

4. **Minute 4 — Production Planning (MRP) & Manufacturing Execution (`production@foodflow.local`)**
   - Open **Production Planning**: create a plan, review BOM material shortages and Production Calendar.
   - Switch to **Production** (`Phase 3`), execute a Work Order, record actual material consumption, good output, and inspect variance & per-packet costing.

5. **Minute 5 — Sales Orders, GST Invoicing & Dispatch (`salesman.a@foodflow.local` → `admin@foodflow.local`)**
   - Switch to **Salesman A**, create/submit a Sales Order for **Retailer A** (`150 pkts`).
   - Switch to **Factory Admin**, approve the order, generate the **GST Tax Invoice PDF** (Intra-state CGST 2.5% + SGST 2.5% = ₹7,875), and execute **Dispatch**.

6. **Minute 6 — Payments, Allocations & Customer Ledger (`accountant@foodflow.local`)**
   - Switch to **Senior Accountant**, open **Payments & Ledger** (`Phase 5`).
   - Record a ₹4,000 payment for Retailer A, allocate to the ₹7,875 invoice (`₹3,875` remaining, `partially_paid`), download the **Payment Receipt PDF**, and verify **Customer Ledger** reconciliation.

7. **Minute 7 — Expenses, Supplier AP & Workflow Automation (`Expenses & Supplier AP`, `Workflow Automation`)**
   - Record/approve an Operating Expense and inspect Supplier AP Ageing.
   - Open **Workflow Automation** and click **Evaluate Rules Now** to execute idempotent inventory, expiry, and finance rules.

8. **Minute 8 — Reporting & Export Center (`Reports & Analytics`)**
   - Open **Reporting Dashboard**, **GST Reports**, **Stock Summary & Reconciliation** (`100% Reconciled`), and **Export Center** to download live **CSV**, **Excel (.xlsx)**, and **PDF** reports.
