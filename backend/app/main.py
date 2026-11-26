import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.config import settings
from app.routers import auth, masters, products, customers, suppliers, purchases, inventory, bom, production, sales, payments, reports, intelligence, operations, dashboard, audit

logger = logging.getLogger("foodflow")

app = FastAPI(
    title="FOODFLOW ERP API",
    version="1.0.0-rc1",
    description="Enterprise Order-to-Audit ERP for South Indian Packaged Food Manufacturing - Release Candidate 1 (Phases 1-9)"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if request.url.path.startswith("/api/auth"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "An unexpected internal server error occurred."})

# Authentication & Existing Masters
app.include_router(auth.router)
app.include_router(masters.router)

# Full CRUD & Operational Endpoints
app.include_router(products.router)
app.include_router(customers.router)
app.include_router(suppliers.router)
app.include_router(purchases.router)
app.include_router(inventory.router)
app.include_router(bom.router)
app.include_router(production.router)
app.include_router(sales.router)
app.include_router(payments.router)
app.include_router(reports.router)
app.include_router(intelligence.router)
app.include_router(operations.router)
app.include_router(dashboard.router)
app.include_router(audit.router)

@app.get("/api/health", tags=["System"])
def health():
    return {
        "status": "ok",
        "service": "foodflow-erp",
        "phase": 8,
        "database": "postgresql"
    }
