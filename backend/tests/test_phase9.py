"""Phase 9: Production Readiness, Security Hardening & Release Candidate Tests."""

from fastapi.testclient import TestClient
from app.main import app
from app.routers.auth import _FAILED_LOGINS
from app.config import settings

client = TestClient(app)


def get_token(email: str, password: str = "Foodflow@123") -> str:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_security_headers_present():
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"
    assert res.headers.get("referrer-policy") == "strict-origin-when-cross-origin"


def test_auth_cache_control_and_rate_limiting():
    _FAILED_LOGINS.clear()
    # Trigger failed login attempts up to threshold
    for _ in range(settings.auth_rate_limit_max):
        r = client.post("/api/auth/login", json={"email": "owner@foodflow.local", "password": "wrong"})
        assert r.status_code == 401
        assert "no-store" in r.headers.get("cache-control", "")

    # Next attempt must be rate-limited (HTTP 429)
    blocked = client.post("/api/auth/login", json={"email": "owner@foodflow.local", "password": "wrong"})
    assert blocked.status_code == 429

    # Clear so subsequent tests can log in cleanly
    _FAILED_LOGINS.clear()


def test_invalid_jwt_rejected():
    res = client.get("/api/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"})
    assert res.status_code == 401

    res_no_hdr = client.get("/api/intelligence/dashboard")
    assert res_no_hdr.status_code == 401


def test_sql_injection_resilience_in_search():
    owner_tok = get_token("owner@foodflow.local")
    sqli_payload = "'; DROP TABLE users; --"
    r1 = client.get(f"/api/reports/sales/register?search={sqli_payload}", headers=auth_headers(owner_tok))
    assert r1.status_code == 200
    r2 = client.get(f"/api/ops/batches?search={sqli_payload}", headers=auth_headers(owner_tok))
    assert r2.status_code == 200

    # Verify users table still intact
    assert client.get("/api/auth/me", headers=auth_headers(owner_tok)).status_code == 200


def test_comprehensive_rbac_matrix_rc1():
    sales_tok = get_token("salesman.a@foodflow.local")
    prod_tok = get_token("production@foodflow.local")
    acc_tok = get_token("accountant@foodflow.local")
    admin_tok = get_token("admin@foodflow.local")

    # Salesman blocked from financial, inventory, production, ops, audit
    for path in [
        "/api/reports/audit",
        "/api/reports/financial/summary",
        "/api/intelligence/dashboard",
        "/api/ops/expenses",
        "/api/ops/supplier-invoices",
        "/api/ops/production-plans",
    ]:
        assert client.get(path, headers=auth_headers(sales_tok)).status_code == 403, f"Salesman should get 403 on {path}"

    # Production blocked from finance, sales reports, audit
    for path in [
        "/api/reports/audit",
        "/api/reports/financial/summary",
        "/api/reports/sales/register",
        "/api/ops/supplier-payables/ageing",
    ]:
        assert client.get(path, headers=auth_headers(prod_tok)).status_code == 403, f"Production should get 403 on {path}"

    # Admin blocked from restricted audit report
    assert client.get("/api/reports/audit", headers=auth_headers(admin_tok)).status_code == 403

    # Accountant allowed on audit & financial, blocked on production intelligence
    assert client.get("/api/reports/audit", headers=auth_headers(acc_tok)).status_code == 200
    assert client.get("/api/intelligence/finance/overview", headers=auth_headers(acc_tok)).status_code == 200
    assert client.get("/api/intelligence/production/overview", headers=auth_headers(acc_tok)).status_code == 403
