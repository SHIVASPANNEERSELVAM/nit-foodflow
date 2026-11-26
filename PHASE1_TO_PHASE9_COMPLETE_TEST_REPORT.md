# FOODFLOW ERP — COMPLETE SYSTEM REGRESSION TEST REPORT
## Phases 1–9 | Release Candidate `1.0.0-rc1`

**Test Date:** 2026-11-26  
**Database Isolation:** `foodflow_test` (PostgreSQL 16.6, clean schema + fresh seed per session via `tests/conftest.py`; persistent `foodflow` database preserved untouched)  
**Alembic Revision:** `0008_phase8_manufacturing_ops (head)`  
**Backend Suite:** `90 passed` in `150.09s` (`.\.venv\Scripts\python.exe -m pytest tests/ -v`)  
**Frontend Build:** `PASS` (`npm run build` / `tsc && vite build`, `2584` modules, `0` errors in `3.51s`)  

---

## 1. Executive Summary

| Area | Status | Summary |
| :--- | :--- | :--- |
| Backend Regression Suite (Phases 1–9 + RC1) | **PASS** | `90/90` pytest cases passed in isolated `foodflow_test` DB after all fixes. |
| Frontend TypeScript & Vite Build | **PASS** | `tsc && vite build` exited `0`; `121/121` frontend `/api/*` paths matched `183` backend routes (`0` unmatched). |
| Security, RBAC & Cross-User Isolation | **PASS** | Fixed 3 verified defects (salesman scoping on stock-check/invoices/dispatches, invoice PDF regeneration `AttributeError`, and row-level locking on production issue & plan reservation). |
| Database Integrity & Reconciliation | **PASS** | `52` tables, `128` indexes, `118` FKs, `10` unique constraints, `0` float columns in `foodflow_test`; `0` StockBalance-vs-StockLedger discrepancies in persistent `foodflow` DB. |
| Live Browser UI Automation | **BLOCKED** | Chrome DevTools (`DevToolsActivePort`) unavailable and no Playwright/Cypress installed in `frontend/package.json`; requires manual browser walkthrough. |

---

## 2. Phase-by-Phase Test Results (Phases 1–9)

| Phase | Scope Tested | Test Evidence | Status |
| :--- | :--- | :--- | :--- |
| **Phase 1** | 5-role auth, invalid password/user, invalid/expired JWT, RBAC, products, customers, inventory, BOM, dashboard, audit logs | `test_phase1.py` (21 tests) + `test_regression_rc1.py::test_expired_jwt_rejected` | **PASS** |
| **Phase 2** | Unit conversions, weighted-average valuation, suppliers, POs, partial/duplicate receipt protection, stock adjustments, negative-stock guard | `test_phase2.py` (10 tests) | **PASS** |
| **Phase 3** | Work orders, BOM availability/shortage, material issue, production run, good/rejected output, FG receipt, yield & oil variance, costing | `test_phase3.py` (4 tests) | **PASS** |
| **Phase 4** | Sales orders, salesman ownership, admin approval, intra/inter-state GST, PDF invoice, dispatch, shortage/oversell protection, dashboard | `test_phase4.py` (5 tests) + `test_regression_rc1.py::test_salesman_cross_user_isolation_orders_invoices_dispatches` | **PASS** |
| **Phase 4 (Cancellation)** | Invoice cancellation & credit-note workflow | No `/cancel` or credit-note endpoint exists in `app/routers/sales.py` | **NOT TESTED** |
| **Phase 5** | Payments, sequential receipts, allocations, advances, over-allocation guard, reversal, customer ledger, ageing, PDF receipt, reminders | `test_phase5.py` (10 tests) | **PASS** |
| **Phase 6** | Date presets, GST outward/inward/HSN/reconciliation, sales/purchase registers, inventory & production reports, receivables/financial, audit redaction, CSV/XLSX/PDF exports | `test_phase6.py` (9 tests) | **PASS** |
| **Phase 6.1** | Duplicate movement idempotency, rollback ledger preservation, reconciliation detection & controlled adjustment | `test_phase6_1.py` (4 tests) | **PASS** |
| **Phase 7** | Owner dashboard, date filters, sales/inventory/production/finance intelligence, thresholds, smart alerts ack/resolve/history, RBAC | `test_phase7.py` (7 tests) | **PASS** |
| **Phase 8** | Batches, genealogy, expiry/FEFO, quarantine/write-off, production plans, MRP suggestions, supplier performance, expenses, supplier AP, workflow automation | `test_phase8.py` (5 tests) | **PASS** |
| **Phase 9** | Security headers, `Cache-Control: no-store`, rate limiting (429), invalid/expired JWT, SQLi resistance, RBAC matrix, multi-threaded concurrency | `test_phase9.py` (5 tests) + `test_rc1_validation.py` (3 tests) + `test_regression_rc1.py` (4 tests) | **PASS** |

---

## 3. API Verification

- **Backend Routes:** `183` HTTP method+path endpoints registered on FastAPI `app`.
- **Frontend API Client (`frontend/src/api.ts`):** `121` unique `/api/*` endpoint paths verified against backend router table with `0` unmatched paths.
- **Health Endpoint (`GET /api/health`):** Returns `{"status": "ok", "service": "foodflow-erp", "phase": 8, "database": "postgresql"}`.

---

## 4. Five-Role Permission Matrix

Verified across `test_phase1.py`–`test_phase9.py` and `test_regression_rc1.py`:

| Domain / Endpoint Group | `owner` | `admin` | `accountant` | `production` | `salesman` |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Master Data Read (`/api/products`, `/api/customers`) | PASS | PASS | PASS | PASS (products) | PASS |
| Master Data Write (`POST/PUT` products, customers, suppliers, BOM) | PASS | PASS | 403 | 403 | 403 |
| Purchasing & Stock Adjustments | PASS | PASS | Read | Read | 403 |
| Production Work Orders & Issue | PASS | PASS | Read | PASS | 403 |
| Sales Orders & Invoices | PASS | PASS | Read | Read (orders) | Own orders/invoices/dispatches only (403 cross-user) |
| Order Approval / Invoicing | PASS | PASS | 403 | 403 | 403 |
| Payments & Receivables (`/api/payments`) | PASS | PASS | PASS | 403 | Read-only / restricted |
| Financial Summary & Audit Report (`/api/reports/audit`) | PASS | 403 (audit) | PASS | 403 | 403 |
| Intelligence & Alerts (`/api/intelligence/dashboard`) | PASS | PASS | PASS | Domain-scoped | Sales-scoped |
| Phase 8 Workflow Automation Config | PASS | 403 | 403 | 403 | 403 |

---

## 5. Frontend Interaction Coverage

- **Build & Type Check (`PASS`):** `npx tsc --noEmit` (`0` errors) and `npm run build` (`✓ 2584 modules transformed`, `✓ built in 3.51s`).
- **CSS Validation (`PASS`):** `postcss` parsed `frontend/src/style.css` (`1879` lines) with `0` warnings and `464` root nodes.
- **Static Control Inventory (`11,424` TSX lines across 8 files):** `192` `<button>`, `19` `<form>`, `100` `<input>`, `33` `<select>`.
- **Live Browser Execution (`BLOCKED`):** Browser subagent could not attach to Chrome (`DevToolsActivePort` ENOENT) and no Playwright/Cypress dependency exists in `frontend/package.json`. Live click-through, responsive layout, and console inspection require manual verification at `http://127.0.0.1:5173`.

---

## 6. Database Integrity Results

Inspected PostgreSQL 16.6 (`foodflow_test` & `foodflow`):
- **Schema (`foodflow_test`):** `52` tables, `128` indexes, `118` foreign keys, `10` unique constraints.
- **Decimal Precision:** `0` `real` or `double precision` columns in `public` schema (`float columns: []`); all financial and stock quantities use `NUMERIC`/`Decimal`.
- **Persistent Dev DB (`foodflow`) Stock Reconciliation:** `0` discrepancies between `stock_balances.quantity` and `SUM(stock_ledger.quantity_delta)`.
- **Test DB (`foodflow_test`) Note:** After `test_phase6_1.py::test_reconciliation_detection_and_controlled_adjustment` intentionally simulates an unlogged balance drop on `OIL`, `OIL` in `foodflow_test` retains that test-induced `3.000` delta (`16.000` stored vs `19.000` ledger) until next session reset.

---

## 7. Benchmark Validation

Verified via `test_phase2.py`, `test_phase3.py`, `test_phase4.py`, `test_phase5.py`:
- **Phase 2 (Purchasing):** Opening flour `100 kg @ ₹42/kg` + Purchase `60 kg @ ₹45/kg` -> Weighted-average cost `₹43.125/kg`; closing after issue `120 kg` (`PASS`).
- **Phase 3 (Production):** `188` good packets, `10.5 L` oil vs `10 L` planned (`+5%` oil variance), cost per good packet `~₹31.14` (`PASS`).
- **Phase 4 (Sales & GST):** Retailer A `150` packets -> Taxable `₹7,500`, CGST `₹187.50`, SGST `₹187.50`, Total `₹7,875`; Distributor B `120` ordered vs `88` available -> `32` shortage, overselling blocked (`PASS`).
- **Phase 5 (Payments):** Invoice `₹7,875` - Payment `₹4,000` -> Outstanding `₹3,875`, status `partially_paid` (`PASS`).

---

## 8. Concurrency Test Results

All multi-threaded `ThreadPoolExecutor(max_workers=2)` tests against PostgreSQL row-level locks (`SELECT ... FOR UPDATE`) **PASSED**:
1. **Batch Consumption (`test_rc1_validation.py`):** 2 concurrent 15 kg consumptions on 20 kg batch -> `[200, 400]` (`PASS`).
2. **FEFO Allocation (`test_rc1_validation.py`):** 2 concurrent 8 kg allocations on 10 kg batch -> `[200, 400]` (`PASS`).
3. **Production Material Issue (`test_regression_rc1.py`):** 2 concurrent 60% issues on `SPICE` -> `[200, 400]` (`PASS`).
4. **Production Plan Reservation (`test_regression_rc1.py`):** 2 concurrent reservations on same plan -> `[200, 200]`, `reserved_quantity <= required_quantity` (`PASS`).

---

## 9. Export Verification

- **Report Exports (`test_phase6.py`):** CSV, XLSX, and PDF exports tested for valid headers/magic bytes (`%PDF`, `PK` zip for XLSX), date filtering, INR/GST totals, and RBAC (`PASS`).
- **Invoice PDF (`test_phase4.py`, `test_regression_rc1.py`):** Verified valid `%PDF` output including missing-file regeneration (`PASS`).
- **Payment Receipt PDF (`test_phase5.py`):** Verified valid `%PDF` download (`PASS`).

---

## 10. Security Findings

- **Password Hashing:** `bcrypt` via `passlib` (`app/security.py`) (`PASS`).
- **JWT Validation & Expiry:** `HS256` signed tokens; invalid (`test_phase9.py`) and expired (`test_regression_rc1.py`) tokens return `401` (`PASS`).
- **Brute-Force Protection:** Sliding-window IP rate limit triggers `429` after `auth_rate_limit_max` (`20`) failed logins (`PASS`).
- **Security Headers & Cache-Control:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and `Cache-Control: no-store` on `/api/auth/*` (`PASS`).
- **SQL Injection Resistance:** Parameterized SQLAlchemy queries tested with `'; DROP TABLE users; --` (`PASS`).

---

## 11. Performance Observations

- Full 90-test backend suite completed in `150.09s` against PostgreSQL 16.6 on localhost.
- Vite production bundle (`dist/assets/index-BXZB2j19.js`, `735.66 kB` / `206.49 kB` gzip) emits a chunk-size advisory (>500 kB) while lazy-loading all 6 workspace modules.

---

## 12. Failed Tests

- **0 failing tests** in the final run (`90 passed, 0 failed` in `150.09s`).

---

## 13. Fixed Bugs

1. **[P1] Salesman Cross-User Data Access (`backend/app/routers/sales.py`)**
   - **Functions:** `check_order_stock_availability`, `list_sales_invoices`, `get_invoice_by_id`, `download_invoice_pdf`, `list_dispatches`.
   - **Root Cause:** Missing `salesman_id == current_user.id` checks/filters on stock-check, invoices, and dispatches even though `/orders/{id}` enforced ownership.
   - **Fix:** Added `403` ownership checks and `SalesOrder.salesman_id == current_user.id` query filters for `salesman` role.
   - **Retest:** `test_salesman_cross_user_isolation_orders_invoices_dispatches` **PASS**.

2. **[P2] Invoice PDF Regeneration Crash (`backend/app/routers/sales.py`, `download_invoice_pdf`)**
   - **Root Cause:** Fallback PDF regeneration referenced `inv.grand_total` and `it.total_amount`, whereas `SalesInvoice` has `total_amount` and `SalesInvoiceItem` has `line_total`.
   - **Fix:** Updated to `inv.total_amount` and `it.line_total`.
   - **Retest:** Verified missing-PDF regeneration returns HTTP `200` with `%PDF` header (**PASS**).

3. **[P1] Missing Row-Level Locking in Production Issue & Plan Reservation (`backend/app/services/production.py`, `backend/app/services/planning.py`)**
   - **Functions:** `issue_materials` (line 233) and `reserve_plan_materials` (line 203).
   - **Root Cause:** `StockBalance` in `issue_materials` and `ProductionPlan` in `reserve_plan_materials` were queried without `.with_for_update()`.
   - **Fix:** Added `.with_for_update()` to both queries.
   - **Retest:** `test_concurrent_production_material_issue_prevents_overissue` and `test_concurrent_plan_reservation_prevents_double_reserve` **PASS**.

---

## 14. Remaining Manual Checks

1. Open `http://127.0.0.1:5173` in Chrome/Edge and click through all 6 workspaces (`Sales`, `Payments`, `Production`, `Reports`, `Intelligence`, `Operations`) to verify visual rendering, modals, pagination, and browser console cleanliness.
2. Verify responsive layout on narrow/mobile viewports.

---

## 15. Known Limitations

- Invoice cancellation and credit-note workflow is not implemented in the `1.0.0-rc1` backend router (`NOT TESTED`).
- Rate-limiting (`_FAILED_LOGINS`) is stored in-process in memory; multi-worker deployments would require a shared store such as Redis.
- `fpdf2` emits deprecation warnings for `ln=True`/`ln=False` parameters in `pdf_invoice.py`.

---

## 16. Final Release Decision

**CONDITIONAL GO (Backend & Build Ready for NIT Trichy Evaluation):**  
All `90/90` backend tests, `121/121` frontend API route mappings, PostgreSQL schema/reconciliation checks, concurrency locks, and `tsc && vite build` passed after the final edits. Complete the manual browser UI walkthrough at `http://127.0.0.1:5173` before final live demonstration.
