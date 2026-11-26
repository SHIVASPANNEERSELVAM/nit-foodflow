# FOODFLOW ERP — Release Notes (`v1.0.0-rc1`)

**Release Date:** 2026-11-25  
**Target:** NIT Trichy Order-to-Audit Challenge  
**Status:** Release Candidate 1 (`1.0.0-rc1`)

---

## Highlights (Phases 1–9 Complete)
- **Phase 1 — Core Foundation & RBAC**: JWT authentication, 5-role RBAC (`owner`, `admin`, `accountant`, `production`, `salesman`), Product/Customer/Inventory/BOM masters, Stock Ledger & Audit Trail.
- **Phase 2 — Purchasing & Weighted-Average Costing**: Supplier master, PO lifecycle, unit conversions, weighted-average valuation, stock adjustments with negative-stock protection.
- **Phase 3 — Manufacturing Execution & Costing**: Work orders, BOM material availability, material issue, production runs, good/rejected/damaged tracking, yield & consumption variance analysis, per-packet costing.
- **Phase 4 — Sales Orders, GST Invoicing & Dispatch**: Multi-stage order approvals, Intra-State (CGST/SGST) vs Inter-State (IGST) tax engine, downloadable GST Tax Invoice PDFs, warehouse dispatch & shortage protection.
- **Phase 5 — Payments, Receivables & Ledger**: Customer payment receipts (`REC-YYYYMM-XXXX`), PDF receipts, multi-invoice allocations, unallocated advances, double-entry customer ledger reconciliation, AR ageing, payment reminders.
- **Phase 6 & 6.1 — Reporting, Exports & Data Integrity**: Consolidated reporting dashboard, GST/Sales/Purchase/Inventory/Production/Financial/Audit reports, CSV/XLSX/PDF exports, duplicate stock movement protection (`HTTP 409`), controlled reconciliation adjustments, isolated `foodflow_test` DB.
- **Phase 7 — Owner Intelligence & Smart Alerts**: Executive KPIs with previous-period comparisons, Sales/Inventory/Production/Finance intelligence, configurable inventory thresholds, idempotent Smart Alert Engine, rule-based business recommendations.
- **Phase 8 — Advanced Manufacturing Operations & Automation**: Batch & lot traceability with forward/backward genealogy, shelf-life expiry & FEFO allocation, quarantine/write-off workflow, MRP production planning & calendar, automated purchase suggestions, supplier performance scoring, operating expenses & supplier AP ageing, configurable workflow automation.
- **Phase 9 — Production Readiness & Hardening**: Login brute-force rate limiting (`HTTP 429`), security headers middleware, safe global exception handler, row-level concurrency locking (`with_for_update()`), React `lazy()` route code-splitting.
