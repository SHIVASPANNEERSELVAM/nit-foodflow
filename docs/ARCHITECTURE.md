# FOODFLOW ERP — System Architecture (`ARCHITECTURE.md`)

## 1. High-Level Architecture
FOODFLOW ERP is a modular monolith built with **FastAPI + SQLAlchemy 2.0 + PostgreSQL 16** on the backend and **React 19 + TypeScript + Vite 8** on the frontend.

```
[ React 19 + TypeScript SPA (Vite) ]
        │  REST / JSON / Blob Downloads (JWT Bearer)
        ▼
[ FastAPI Application (app/main.py) ]
  ├── Security Middleware (Headers, CORS, Global Exception Handler)
  ├── Routers: auth, masters, products, customers, suppliers, purchases,
  │            inventory, bom, production, sales, payments, reports,
  │            intelligence, operations, dashboard, audit
  └── Services Layer (Decimal Arithmetic, Transactional Boundaries)
        ├── stock_ledger.py (Idempotent ledger posting & reconciliation)
        ├── valuation.py (Weighted-Average Costing)
        ├── gst.py & pdf_invoice.py & pdf_receipt.py
        ├── purchasing.py, production.py, sales.py, payments.py
        ├── reporting.py & exports.py (CSV, XLSX, PDF)
        ├── intelligence.py & alerts.py
        └── batches.py, planning.py, accounting_ops.py, automation.py
        │
        ▼
[ PostgreSQL 16 (Alembic Migrations 0001–0008) ]
```

## 2. Financial & Inventory Integrity Invariants
- **No Floating-Point Money**: All monetary values use Python `Decimal` and PostgreSQL `NUMERIC(14, 2)` / `NUMERIC(14, 4)`.
- **Single Stock Ledger Truth**: Every physical stock movement posts through `post_stock_movement(...)` with duplicate-posting protection (`HTTP 409 Conflict` on repeated `(item, movement_type, source_type, source_id)`).
- **Double-Entry Customer Ledger**: $\sum \text{Invoices} - \sum \text{Payments} = \sum \text{Outstanding} - \sum \text{Advances}$.
- **Isolated Testing**: `tests/conftest.py` routes all pytest runs to `foodflow_test` so automated tests never contaminate `foodflow`.
