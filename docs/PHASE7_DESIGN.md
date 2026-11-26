# FOODFLOW ERP — Phase 7 Design & Architecture (`PHASE7_DESIGN.md`)

## 1. Intelligence Architecture
Phase 7 extends FOODFLOW ERP with an executive intelligence layer (`app/services/intelligence.py`, `app/services/alerts.py`, `app/routers/intelligence.py`, and `frontend/src/IntelligenceWorkspace.tsx`) built directly over Phases 1–6.1 PostgreSQL models and reporting services.

- **Zero Fabricated Metrics**: All KPIs, trends, forecasts, and alerts are computed dynamically from real database transactions using Python `Decimal` and PostgreSQL `NUMERIC(14,2)` / `NUMERIC(14,3)`.
- **Non-Mutating Queries**: Dashboard and intelligence read endpoints never alter `StockBalance`, `StockLedger`, `SalesInvoice`, or `CustomerPayment` records.
- **Financial Separation**: Invoiced sales (`SalesInvoice`), collected cash (`CustomerPayment`), and unpaid dues (`CustomerReceivable`) are strictly separated. Unimplemented accounting categories (general operating expenses, supplier payables, depreciation, net profit) are explicitly labeled `"Not available — required accounting data is not tracked."`.

## 2. Metric Definitions
- **Total Sales**: Sum of `SalesInvoice.total_amount` where `status != 'cancelled'` within the selected period.
- **Collected Payments**: Sum of `CustomerPayment.amount_received` where `status == 'posted'`.
- **Outstanding Receivables**: Sum of `CustomerReceivable.outstanding_amount`.
- **Production Yield %**: `(Actual Good Output / Planned Output) * 100`.
- **Previous Period Comparison**: For any bounded period `[start, end]` of `N` days, the previous equivalent period is `[start - N days, start - 1 day]`.

## 3. Inventory Forecasting & Risk Classification
- **Configurable Thresholds (`inventory_thresholds`)**: Supports `minimum_stock`, `reorder_level`, `safety_stock`, `maximum_stock`, and `preferred_supplier_id`.
- **Risk Classification**:
  - `critical`: `available <= 0` or (`minimum_stock > 0` and `available <= minimum_stock`)
  - `low`: `available <= reorder_level`
  - `overstocked`: `maximum_stock > 0` and `available > maximum_stock`
  - `healthy`: otherwise
- **Days Remaining & Usage History Guard**:
  - `Avg Daily Consumption = Total Outward Qty (lookback window) / Lookback Days`
  - Only calculated when at least 2 outward ledger transactions exist in the lookback window; otherwise displays `"Insufficient usage history"`.
  - `Suggested Reorder Qty = max(0, Maximum Stock - Available Stock)`.

## 4. Smart Alert Lifecycle & Idempotency
- **Tables**: `business_alerts` and `alert_acknowledgements` (migration `0007_phase7_intelligence`).
- **Idempotency**: `evaluate_alerts()` checks `(alert_type, source_type, source_id)` where `status IN ('active', 'acknowledged')` before creating a new alert, preventing duplicate active alerts.
- **Lifecycle**: `active` → `acknowledged` (via `POST /api/intelligence/alerts/{id}/acknowledge`) → `resolved` (via `POST /api/intelligence/alerts/{id}/resolve` with mandatory `resolution_note`).
- **History Preservation**: Resolved alerts and all `AlertAcknowledgement` audit records are preserved permanently.

## 5. Rule-Based Business Recommendation Engine
- Dynamically evaluates inventory reorder candidates, production yield/wastage highlights, and overdue customer invoices without paid AI APIs or external LLM dependencies.
- Uses cautious, evidence-backed language (`"Estimated"`, `"Potential"`, `"Based on historical consumption"`, `"Requires review"`).

## 6. Security & RBAC Matrix
- **Owner**: Full access to all intelligence dashboards, thresholds, alert management, and recommendations.
- **Admin**: Operational dashboards, inventory/production insights, alert management.
- **Accountant**: Financial health, sales/receivables insights, financial alerts (`403` on production & inventory thresholds).
- **Production Supervisor**: Production & inventory intelligence, thresholds, production/inventory alerts (`403` on finance, sales, executive dashboard).
- **Salesman**: Sales intelligence scoped strictly to their own `SalesOrder` / `Customer` records (`403` on finance, inventory, production, executive dashboard).
