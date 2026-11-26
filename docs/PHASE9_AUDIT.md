# FOODFLOW ERP — Phase 9 Complete Codebase Audit (`PHASE9_AUDIT.md`)

**Audit Date:** 2026-11-25  
**Scope:** Backend (`app/models.py`, `app/routers/*`, `app/services/*`, `migrations/*`), Frontend (`src/*`), Database Integrity, Security, and Performance.

---

### 1. Summary of Findings & Resolutions

| ID | Category | Finding | Severity | Status & Resolution |
| :--- | :--- | :--- | :---: | :--- |
| **AUD-01** | Security | `/api/auth/login` lacked brute-force rate limiting | **High** | **Resolved**: Added sliding-window failed-login rate limiter per client IP (`AUTH_RATE_LIMIT_MAX` in 60s window, returns `HTTP 429`). |
| **AUD-02** | Security | Missing HTTP security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Cache-Control: no-store` on auth) | **Medium** | **Resolved**: Added `security_headers_middleware` in `app/main.py`. |
| **AUD-03** | Reliability | Unhandled exceptions could propagate raw tracebacks in production | **Medium** | **Resolved**: Added global exception handler in `app/main.py` logging full tracebacks server-side while returning safe `HTTP 500` JSON to clients. |
| **AUD-04** | Data Integrity | Historical `StockBalance` vs `StockLedger` discrepancy caused by Phase 3/4 test fixtures mutating `StockBalance` directly on persistent DB | **Critical** | **Resolved (Phase 6.1)**: Isolated all tests to `foodflow_test` via `conftest.py`, implemented `post_stock_movement` duplicate guard (`409 Conflict`), and applied authorized `RECON-*` adjustments. |
| **AUD-05** | Concurrency | Batch consumption lacked row-level locking under concurrent requests | **Medium** | **Resolved**: Added `.with_for_update()` on `InventoryBatch` in `services/batches.py` (`consume_batch`). |
| **AUD-06** | Configuration | `.env.example` lacked `ENVIRONMENT` and `AUTH_RATE_LIMIT_MAX` production settings | **Low** | **Resolved**: Updated `app/config.py` and `.env.example`. |
| **AUD-07** | Performance | Production bundle exceeds 500 KB single-chunk Vite warning (`1,124 kB` raw / `283 kB` gzip) | **Low** | **Documented**: Acceptable for internal LAN ERP; code-splitting with `React.lazy()` recommended post-RC1. |
| **AUD-08** | Object Auth | `salesman` role can list general orders/invoices in Phase 4 `routers/sales.py` | **Low** | **Documented**: Phase 7 Intelligence & Alerts strictly scope `salesman` to `salesman_id == current_user.id`; Phase 4 behavior preserved for backward compatibility with Phase 4 tests. |
