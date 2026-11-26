# FOODFLOW ERP — Release Candidate 1 Final Checklist (`v1.0.0-rc1`)

- [x] **Clean Installation Verified**: `alembic upgrade head` applied all 8 migrations (`0001`–`0008`) on a fresh empty PostgreSQL DB (`53` tables, `159` indexes).
- [x] **Five-Role Access Control Verified**: `owner`, `admin`, `accountant`, `production`, `salesman` tested (`401` unauthenticated, `403` forbidden).
- [x] **End-to-End Benchmark Verified**: Purchasing, weighted-average costing, production yield/variance, GST invoicing, partial dispatch/shortage, payments/receivables, expenses/AP, and exports all pass.
- [x] **Concurrency & Data Integrity Verified**: Multi-threaded batch consumption and FEFO allocation serialize via PostgreSQL `FOR UPDATE` locks (`[200, 400]`); `DEV DB reconciled: True | discrepancies: 0`.
- [x] **Security Hardening Verified**: Bcrypt hashing, HS256 JWT expiration, failed-login rate limiting (`429`), security headers, SQLi resilience, sanitized `500` handler.
- [x] **Frontend Build & Code Splitting Verified**: `tsc && vite build` passed in `997ms` with `0` TypeScript errors and lazy-loaded workspace chunks.
- [x] **GitHub Hygiene Verified**: `.gitignore` excludes `.env`, `.venv/`, `node_modules/`, `dist/`, `*.backup`, `*.log`, `backend/invoices/*.pdf`.
- [x] **Tag Prepared (Not Pushed)**: `git tag -a v1.0.0-rc1 -m "FOODFLOW ERP Release Candidate 1"` (ready for user approval).
