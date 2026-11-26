# FOODFLOW ERP — Production Deployment Guide (Windows Native, No Docker)

## 1. Prerequisites
- **Python**: 3.11+ (tested on Python 3.12.10)
- **Node.js**: 20+ LTS (for building frontend static assets)
- **PostgreSQL**: 16+ installed locally

## 2. Environment Configuration
1. Navigate to `foodflow_erp_phase1/backend`.
2. Copy `.env.example` to `.env`:
   ```powershell
   copy .env.example .env
   ```
3. Edit `.env` and set strong production values:
   - `ENVIRONMENT=production`
   - `DATABASE_URL=postgresql+psycopg://<db_user>:<strong_password>@127.0.0.1:5432/foodflow`
   - `SECRET_KEY=<64-char random hex secret>` (generate via `python -c "import secrets; print(secrets.token_hex(32))"`)
   - `CORS_ORIGINS=https://erp.yourcompany.com`
   - `AUTH_RATE_LIMIT_MAX=15`

## 3. Database Setup & Alembic Migrations
1. Start PostgreSQL service:
   ```powershell
   & "C:\Users\shiva\Downloads\foodflow_erp_phase1\pgsql\bin\postgres.exe" -D "C:\Users\shiva\Downloads\foodflow_erp_phase1\pgsql\data"
   ```
2. Apply all migrations (`0001` through `0008`):
   ```powershell
   cd "C:\Users\shiva\Downloads\foodflow_erp_phase1\foodflow_erp_phase1\backend"
   .\.venv\Scripts\python.exe -m alembic upgrade head
   ```
3. Verify current migration head:
   ```powershell
   .\.venv\Scripts\python.exe -m alembic current
   ```

## 4. Database Backup & Restore
- **Backup (`pg_dump`)**:
  ```powershell
  & "C:\Users\shiva\Downloads\foodflow_erp_phase1\pgsql\bin\pg_dump.exe" -U foodflow -h 127.0.0.1 -F c -b -v -f "C:\backups\foodflow_$(Get-Date -Format 'yyyyMMdd_HHmm').backup" foodflow
  ```
- **Restore (`pg_restore`)**:
  ```powershell
  & "C:\Users\shiva\Downloads\foodflow_erp_phase1\pgsql\bin\pg_restore.exe" -U foodflow -h 127.0.0.1 -d foodflow -v "C:\backups\foodflow_YYYYMMDD_HHMM.backup"
  ```

## 5. Backend Startup (Production)
```powershell
cd "C:\Users\shiva\Downloads\foodflow_erp_phase1\foodflow_erp_phase1\backend"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2
```

## 6. Frontend Build & Serving
```powershell
cd "C:\Users\shiva\Downloads\foodflow_erp_phase1\foodflow_erp_phase1\frontend"
npm install
npm run build
```
Serve `frontend/dist` behind IIS, Nginx for Windows, or Caddy, and proxy `/api/*` to `http://127.0.0.1:8000`.

## 7. Health-Check Verification
```powershell
curl.exe -s http://127.0.0.1:8000/api/health
# Expected: {"status":"ok","service":"foodflow-erp","phase":8,"database":"postgresql"}
```
