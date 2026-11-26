"""Complete System Regression Tests: Cross-User Authorization, Expired JWT, PDF Regeneration & Row-Level Concurrency."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from fastapi.testclient import TestClient
from jose import jwt

from app.main import app
from app.config import settings
from app.database import SessionLocal
from app.models import Customer, Product, InventoryItem, StockBalance, SalesInvoice, BOM
from app.security import ALGORITHM

client = TestClient(app)


def get_token(email: str, password: str = "Foodflow@123") -> str:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_expired_jwt_rejected():
    expired = datetime.now(timezone.utc) - timedelta(minutes=10)
    token = jwt.encode({"sub": "owner@foodflow.local", "exp": expired}, settings.secret_key, algorithm=ALGORITHM)
    res = client.get("/api/auth/me", headers=auth_headers(token))
    assert res.status_code == 401


def test_salesman_cross_user_isolation_orders_invoices_dispatches():
    sa_tok = get_token("salesman.a@foodflow.local")
    sb_tok = get_token("salesman.b@foodflow.local")
    admin_tok = get_token("admin@foodflow.local")

    db = SessionLocal()
    try:
        cust = db.query(Customer).first()
        prod = db.query(Product).first()
        cust_id, prod_id = cust.id, prod.id
    finally:
        db.close()

    # Salesman A creates an order
    o_res = client.post(
        "/api/sales/orders",
        json={"customer_id": cust_id, "items": [{"product_id": prod_id, "ordered_quantity": 2}]},
        headers=auth_headers(sa_tok),
    )
    assert o_res.status_code == 201
    oid = o_res.json()["id"]

    # Salesman B must be blocked from viewing order or stock-check or submitting
    assert client.get(f"/api/sales/orders/{oid}", headers=auth_headers(sb_tok)).status_code == 403
    assert client.get(f"/api/sales/orders/{oid}/stock-check", headers=auth_headers(sb_tok)).status_code == 403
    assert client.post(f"/api/sales/orders/{oid}/submit", headers=auth_headers(sb_tok)).status_code == 403

    # Admin approves and invoices Salesman A's order
    assert client.post(f"/api/sales/orders/{oid}/submit", headers=auth_headers(sa_tok)).status_code == 200
    assert client.post(f"/api/sales/orders/{oid}/approve", json={}, headers=auth_headers(admin_tok)).status_code == 200
    inv_res = client.post(f"/api/sales/orders/{oid}/invoice", headers=auth_headers(admin_tok))
    assert inv_res.status_code == 201
    inv_id = inv_res.json()["id"]

    # Salesman B must NOT see Salesman A's invoice in list, detail, or PDF
    sb_invs = client.get("/api/sales/invoices", headers=auth_headers(sb_tok)).json()
    assert all(i["id"] != inv_id for i in sb_invs)
    assert client.get(f"/api/sales/invoices/{inv_id}", headers=auth_headers(sb_tok)).status_code == 403
    assert client.get(f"/api/sales/invoices/{inv_id}/pdf", headers=auth_headers(sb_tok)).status_code == 403

    # Salesman A CAN view and download their own invoice PDF, even if missing on disk
    db = SessionLocal()
    try:
        inv = db.query(SalesInvoice).filter(SalesInvoice.id == inv_id).first()
        if inv and inv.pdf_path and Path(inv.pdf_path).exists():
            Path(inv.pdf_path).unlink()
        inv.pdf_path = ""
        db.commit()
    finally:
        db.close()

    pdf_res = client.get(f"/api/sales/invoices/{inv_id}/pdf", headers=auth_headers(sa_tok))
    assert pdf_res.status_code == 200
    assert pdf_res.content[:4] == b"%PDF"


def test_concurrent_production_material_issue_prevents_overissue():
    admin_tok = get_token("admin@foodflow.local")
    prod_tok = get_token("production@foodflow.local")

    db = SessionLocal()
    try:
        bom = db.query(BOM).first()
        spice = db.query(InventoryItem).filter(InventoryItem.code == "SPICE").first()
        bal = db.query(StockBalance).filter(StockBalance.inventory_item_id == spice.id).first()
        avail = float(bal.quantity)
        bom_id, prod_id, spice_id = bom.id, bom.product_id, spice.id
    finally:
        db.close()

    # Create and approve 2 work orders
    wo_ids = []
    for _ in range(2):
        w = client.post(
            "/api/production/work-orders",
            json={
                "product_id": prod_id,
                "bom_id": bom_id,
                "planned_batch_quantity": 1,
                "planned_output_quantity": 200,
                "planned_production_date": datetime.now(timezone.utc).isoformat(),
            },
            headers=auth_headers(admin_tok),
        )
        assert w.status_code == 201
        wid = w.json()["id"]
        assert client.post(f"/api/production/work-orders/{wid}/approve", headers=auth_headers(admin_tok)).status_code == 200
        wo_ids.append(wid)

    # Request 60% of available SPICE concurrently in each WO -> only one may succeed
    req_qty = round(avail * 0.6, 3)
    assert req_qty > 0

    def _issue(wid: int):
        return client.post(
            f"/api/production/work-orders/{wid}/issue",
            json={"items": [{"inventory_item_id": spice_id, "actual_issued_quantity": req_qty, "unit": "kg"}]},
            headers=auth_headers(prod_tok),
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_issue, wo_ids[0])
        f2 = pool.submit(_issue, wo_ids[1])
        statuses = sorted([f1.result().status_code, f2.result().status_code])

    assert statuses == [200, 400], f"Expected [200, 400] under concurrent material issue, got {statuses}"


def test_concurrent_plan_reservation_prevents_double_reserve():
    admin_tok = get_token("admin@foodflow.local")
    db = SessionLocal()
    try:
        prod = db.query(Product).first()
        prod_id = prod.id
    finally:
        db.close()

    target_date = (datetime.now(timezone.utc) + timedelta(days=5)).strftime("%Y-%m-%d")
    p_res = client.post(
        "/api/ops/production-plans",
        json={"product_id": prod_id, "target_quantity": 1, "target_date": target_date},
        headers=auth_headers(admin_tok),
    )
    assert p_res.status_code == 201
    pid = p_res.json()["id"]
    assert client.post(f"/api/ops/production-plans/{pid}/approve", headers=auth_headers(admin_tok)).status_code == 200

    def _reserve():
        return client.post(f"/api/ops/production-plans/{pid}/reserve", headers=auth_headers(admin_tok))

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_reserve)
        f2 = pool.submit(_reserve)
        r1, r2 = f1.result(), f2.result()

    assert r1.status_code == 200 and r2.status_code == 200
    detail = r1.json()
    for m in detail["materials"]:
        assert Decimal(str(m["reserved_quantity"])) <= Decimal(str(m["required_quantity"]))
