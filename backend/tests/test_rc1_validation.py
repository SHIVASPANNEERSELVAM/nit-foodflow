"""RC1 Final Validation: True Multi-Threaded Concurrency & Object-Level Authorization Tests."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from fastapi.testclient import TestClient

from app.main import app
from app.database import SessionLocal
from app.models import InventoryItem

client = TestClient(app)


def get_token(email: str, password: str = "Foodflow@123") -> str:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_concurrent_batch_consumption_prevents_overconsume():
    admin_tok = get_token("admin@foodflow.local")
    prod_tok = get_token("production@foodflow.local")

    db = SessionLocal()
    try:
        flour = db.query(InventoryItem).filter(InventoryItem.code == "FLOUR").first()
        flour_id = flour.id
    finally:
        db.close()

    exp = (datetime.now(timezone.utc) + timedelta(days=60)).isoformat()
    b_res = client.post(
        "/api/ops/batches",
        json={"batch_number": "CONC-FLOUR-20", "inventory_item_id": flour_id, "expiry_date": exp, "initial_quantity": 20.0},
        headers=auth_headers(admin_tok),
    )
    assert b_res.status_code == 201
    bid = b_res.json()["id"]

    def _consume_15(idx: int):
        return client.post(
            f"/api/ops/batches/{bid}/consume",
            json={"quantity": 15.0, "source_type": "production_issue", "source_id": f"CONC-WO-{idx}"},
            headers=auth_headers(prod_tok),
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_consume_15, 1)
        f2 = pool.submit(_consume_15, 2)
        statuses = sorted([f1.result().status_code, f2.result().status_code])

    assert statuses == [200, 400], f"Expected [200, 400] under concurrent consume, got {statuses}"


def test_concurrent_fefo_allocation_prevents_double_allocation():
    admin_tok = get_token("admin@foodflow.local")

    db = SessionLocal()
    try:
        spice = db.query(InventoryItem).filter(InventoryItem.code == "SPICE").first()
        spice_id = spice.id
    finally:
        db.close()

    exp = (datetime.now(timezone.utc) + timedelta(days=45)).isoformat()
    b_res = client.post(
        "/api/ops/batches",
        json={"batch_number": "CONC-SPICE-10", "inventory_item_id": spice_id, "expiry_date": exp, "initial_quantity": 10.0},
        headers=auth_headers(admin_tok),
    )
    assert b_res.status_code == 201

    def _alloc_8(idx: int):
        return client.post(
            "/api/ops/batches/allocate-fefo",
            json={"inventory_item_id": spice_id, "quantity_needed": 8.0, "reference_type": "sales_order", "reference_id": f"SO-CONC-{idx}"},
            headers=auth_headers(admin_tok),
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_alloc_8, 1)
        f2 = pool.submit(_alloc_8, 2)
        statuses = sorted([f1.result().status_code, f2.result().status_code])

    assert statuses == [200, 400], f"Expected [200, 400] under concurrent FEFO allocation, got {statuses}"


def test_salesman_scoping_in_sales_intelligence():
    sa_tok = get_token("salesman.a@foodflow.local")
    sb_tok = get_token("salesman.b@foodflow.local")

    r_a = client.get("/api/intelligence/sales/overview", headers=auth_headers(sa_tok))
    r_b = client.get("/api/intelligence/sales/overview", headers=auth_headers(sb_tok))
    assert r_a.status_code == 200 and r_b.status_code == 200
    assert r_a.json()["scoped_to_salesman"] is True
    assert r_b.json()["scoped_to_salesman"] is True
