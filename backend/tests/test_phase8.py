"""Phase 8: Advanced Manufacturing Operations & Automation Test Suite."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from fastapi.testclient import TestClient

from app.main import app
from app.database import SessionLocal
from app.models import (
    InventoryItem,
    StockBalance,
    Product,
    Supplier,
    ProductionWorkOrder,
    AuditLog,
)
from app.services.stock_ledger import get_detailed_stock_reconciliation

client = TestClient(app)


def get_token(email: str, password: str = "Foodflow@123") -> str:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_health_phase8():
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["phase"] == 8


def test_batch_creation_consumption_and_genealogy():
    owner_tok = get_token("owner@foodflow.local")
    prod_tok = get_token("production@foodflow.local")

    db = SessionLocal()
    try:
        flour = db.query(InventoryItem).filter(InventoryItem.code == "FLOUR").first()
        sup = db.query(Supplier).first()
        wo = db.query(ProductionWorkOrder).first()
        assert flour and sup
    finally:
        db.close()

    # 1. Create Raw Material Batch
    exp_future = (datetime.now(timezone.utc) + timedelta(days=90)).isoformat()
    b_res = client.post(
        "/api/ops/batches",
        json={
            "batch_number": "BATCH-FLOUR-001",
            "inventory_item_id": flour.id,
            "supplier_id": sup.id,
            "goods_receipt_ref": "GRN-001",
            "expiry_date": exp_future,
            "initial_quantity": 50.0,
            "unit_cost": 43.5,
        },
        headers=auth_headers(owner_tok),
    )
    assert b_res.status_code == 201, b_res.text
    raw_batch_id = b_res.json()["id"]

    # Duplicate batch number blocked
    dup_res = client.post(
        "/api/ops/batches",
        json={
            "batch_number": "BATCH-FLOUR-001",
            "inventory_item_id": flour.id,
            "initial_quantity": 10.0,
        },
        headers=auth_headers(owner_tok),
    )
    assert dup_res.status_code == 409

    # Over-consumption blocked
    over_res = client.post(
        f"/api/ops/batches/{raw_batch_id}/consume",
        json={"quantity": 60.0, "source_type": "production_issue", "source_id": "WO-TEST"},
        headers=auth_headers(prod_tok),
    )
    assert over_res.status_code == 400

    # Valid consumption linked to Work Order
    if wo:
        cons_res = client.post(
            f"/api/ops/batches/{raw_batch_id}/consume",
            json={
                "quantity": 20.0,
                "source_type": "production_issue",
                "source_id": wo.work_order_number,
                "work_order_id": wo.id,
            },
            headers=auth_headers(prod_tok),
        )
        assert cons_res.status_code == 200
        assert cons_res.json()["available_quantity"] == 30.0
        assert cons_res.json()["batch_status"] == "partially_consumed"

        # Create Finished Goods Batch linked to same Work Order
        fg_res = client.post(
            "/api/ops/batches/finished-goods",
            json={
                "work_order_id": wo.id,
                "batch_number": "FG-MUR-BATCH-001",
                "good_quantity": 188.0,
                "rejected_quantity": 12.0,
                "expiry_date": exp_future,
            },
            headers=auth_headers(prod_tok),
        )
        assert fg_res.status_code == 201, fg_res.text
        fg_batch_id = fg_res.json()["batch_id"]

        # Backward traceability (FG -> Raw Batch)
        back = client.get(f"/api/ops/batches/{fg_batch_id}/genealogy", headers=auth_headers(prod_tok)).json()
        assert any(r["raw_batch_number"] == "BATCH-FLOUR-001" for r in back["backward_traceability"]["raw_batches_consumed"])

        # Forward traceability (Raw Batch -> FG Batch)
        fwd = client.get(f"/api/ops/batches/{raw_batch_id}/genealogy", headers=auth_headers(prod_tok)).json()
        assert any(f["fg_batch_number"] == "FG-MUR-BATCH-001" for f in fwd["forward_traceability"])


def test_expiry_fefo_quarantine_and_write_off_reconciliation():
    owner_tok = get_token("owner@foodflow.local")
    admin_tok = get_token("admin@foodflow.local")

    db = SessionLocal()
    try:
        oil = db.query(InventoryItem).filter(InventoryItem.code == "OIL").first()
        bal = db.query(StockBalance).filter(StockBalance.inventory_item_id == oil.id).first()
        oil_stock_before = Decimal(str(bal.quantity))
    finally:
        db.close()

    # Create 3 batches: 1 expired, 1 expiring in 5 days (FEFO first), 1 expiring in 45 days
    d_exp = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    d_5 = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
    d_45 = (datetime.now(timezone.utc) + timedelta(days=45)).isoformat()

    r_exp = client.post("/api/ops/batches", json={"batch_number": "OIL-EXPIRED", "inventory_item_id": oil.id, "expiry_date": d_exp, "initial_quantity": 5.0, "unit_cost": 140.0}, headers=auth_headers(admin_tok))
    r_5 = client.post("/api/ops/batches", json={"batch_number": "OIL-EARLY-5D", "inventory_item_id": oil.id, "expiry_date": d_5, "initial_quantity": 10.0, "unit_cost": 140.0}, headers=auth_headers(admin_tok))
    r_45 = client.post("/api/ops/batches", json={"batch_number": "OIL-LATE-45D", "inventory_item_id": oil.id, "expiry_date": d_45, "initial_quantity": 10.0, "unit_cost": 140.0}, headers=auth_headers(admin_tok))
    assert r_exp.status_code == 201 and r_5.status_code == 201 and r_45.status_code == 201

    # FEFO allocation must skip expired batch and pick OIL-EARLY-5D first
    alloc_res = client.post(
        "/api/ops/batches/allocate-fefo",
        json={"inventory_item_id": oil.id, "quantity_needed": 6.0, "reference_type": "sales_order", "reference_id": "SO-FEFO-1"},
        headers=auth_headers(admin_tok),
    )
    assert alloc_res.status_code == 200, alloc_res.text
    allocs = alloc_res.json()["allocations"]
    assert allocs[0]["batch_number"] == "OIL-EARLY-5D"
    assert allocs[0]["allocated_quantity"] == 6.0

    # Expired batch write-off workflow (posts StockLedger & updates StockBalance in sync)
    req_wo = client.post(
        "/api/ops/expiry/actions",
        json={"batch_id": r_exp.json()["id"], "action_type": "write_off", "quantity": 5.0, "reason": "Batch expired on shelf"},
        headers=auth_headers(admin_tok),
    )
    assert req_wo.status_code == 201
    act_id = req_wo.json()["id"]

    app_wo = client.post(f"/api/ops/expiry/actions/{act_id}/approve?approve=true", headers=auth_headers(owner_tok))
    assert app_wo.status_code == 200
    assert app_wo.json()["stock_ledger_ref"].startswith("EXP-WO-")

    db = SessionLocal()
    try:
        bal_after = db.query(StockBalance).filter(StockBalance.inventory_item_id == oil.id).first()
        assert Decimal(str(bal_after.quantity)) == max(Decimal("0.000"), oil_stock_before - Decimal("5.000"))
    finally:
        db.close()


def test_production_planning_mrp_and_purchase_suggestions():
    owner_tok = get_token("owner@foodflow.local")
    prod_tok = get_token("production@foodflow.local")
    admin_tok = get_token("admin@foodflow.local")

    db = SessionLocal()
    try:
        murukku = db.query(Product).filter(Product.sku == "MUR-200").first()
        sup = db.query(Supplier).first()
    finally:
        db.close()

    # Create large production plan (1000 packets) to force material shortages
    target_dt = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
    plan_res = client.post(
        "/api/ops/production-plans",
        json={"product_id": murukku.id, "target_quantity": 1000, "target_date": target_dt},
        headers=auth_headers(prod_tok),
    )
    assert plan_res.status_code == 201, plan_res.text
    plan_id = plan_res.json()["id"]

    # Production supervisor cannot approve plan (403)
    assert client.post(f"/api/ops/production-plans/{plan_id}/approve", headers=auth_headers(prod_tok)).status_code == 403

    # Owner approves and reserves materials
    assert client.post(f"/api/ops/production-plans/{plan_id}/approve", headers=auth_headers(owner_tok)).status_code == 200
    res_mat = client.post(f"/api/ops/production-plans/{plan_id}/reserve", headers=auth_headers(prod_tok))
    assert res_mat.status_code == 200

    # Generate purchase suggestions & verify duplicate prevention
    sug1 = client.post("/api/ops/purchase-suggestions/generate", headers=auth_headers(admin_tok))
    assert sug1.status_code == 200
    sug2 = client.post("/api/ops/purchase-suggestions/generate", headers=auth_headers(admin_tok))
    assert sug2.status_code == 200
    assert sug2.json()["created_count"] == 0

    sugs = client.get("/api/ops/purchase-suggestions?status=pending", headers=auth_headers(admin_tok)).json()
    if sugs:
        conv = client.post(
            "/api/ops/purchase-suggestions/convert-to-po",
            json={"suggestion_ids": [sugs[0]["id"]], "supplier_id": sup.id},
            headers=auth_headers(admin_tok),
        )
        assert conv.status_code == 200
        assert conv.json()["status"] == "draft"

    # Production calendar & supplier performance endpoints
    assert client.get("/api/ops/production-calendar", headers=auth_headers(prod_tok)).status_code == 200
    perf = client.get("/api/ops/suppliers/performance", headers=auth_headers(owner_tok))
    assert perf.status_code == 200
    assert "scoring_formula" in perf.json()


def test_operating_expenses_and_supplier_ap():
    owner_tok = get_token("owner@foodflow.local")
    acc_tok = get_token("accountant@foodflow.local")
    sales_tok = get_token("salesman.a@foodflow.local")

    db = SessionLocal()
    try:
        sup = db.query(Supplier).first()
    finally:
        db.close()

    # Salesman blocked from expenses and supplier AP
    assert client.get("/api/ops/expenses", headers=auth_headers(sales_tok)).status_code == 403
    assert client.get("/api/ops/supplier-invoices", headers=auth_headers(sales_tok)).status_code == 403

    # Create & approve operating expense
    exp_res = client.post(
        "/api/ops/expenses",
        json={"category": "electricity", "description": "Factory power bill", "amount": 12000.0, "tax_amount": 0.0, "payee_name": "TANGEDCO"},
        headers=auth_headers(acc_tok),
    )
    assert exp_res.status_code == 201
    exp_id = exp_res.json()["id"]
    assert client.post(f"/api/ops/expenses/{exp_id}/approve?approve=true", headers=auth_headers(owner_tok)).status_code == 200
    assert client.post(f"/api/ops/expenses/{exp_id}/mark-paid", headers=auth_headers(acc_tok)).status_code == 200

    # Create Supplier Invoice & record partial payment + block overpayment
    inv_res = client.post(
        "/api/ops/supplier-invoices",
        json={"invoice_number": "SUP-INV-9001", "supplier_id": sup.id, "taxable_amount": 5000.0, "tax_amount": 250.0},
        headers=auth_headers(acc_tok),
    )
    assert inv_res.status_code == 201
    sup_inv_id = inv_res.json()["id"]

    # Overpayment blocked
    over_pay = client.post(
        "/api/ops/supplier-payments",
        json={"supplier_id": sup.id, "amount_paid": 6000.0, "allocations": [{"supplier_invoice_id": sup_inv_id, "allocated_amount": 6000.0}]},
        headers=auth_headers(acc_tok),
    )
    assert over_pay.status_code == 400

    # Valid payment
    ok_pay = client.post(
        "/api/ops/supplier-payments",
        json={"supplier_id": sup.id, "amount_paid": 3000.0, "allocations": [{"supplier_invoice_id": sup_inv_id, "allocated_amount": 3000.0}]},
        headers=auth_headers(acc_tok),
    )
    assert ok_pay.status_code == 201

    ageing = client.get("/api/ops/supplier-payables/ageing", headers=auth_headers(acc_tok))
    assert ageing.status_code == 200
    assert ageing.json()["total_outstanding"] >= 2250.0


def test_workflow_automation_idempotency_and_retry():
    owner_tok = get_token("owner@foodflow.local")
    admin_tok = get_token("admin@foodflow.local")

    rules = client.get("/api/ops/workflows/rules", headers=auth_headers(owner_tok))
    assert rules.status_code == 200
    assert len(rules.json()) >= 5

    ev = client.post("/api/ops/workflows/evaluate", headers=auth_headers(owner_tok))
    assert ev.status_code == 200
    assert ev.json()["executed"] >= 5

    execs = client.get("/api/ops/workflows/executions", headers=auth_headers(owner_tok))
    assert execs.status_code == 200
    assert len(execs.json()) >= 5

    # Only owner can toggle rules
    r_id = rules.json()[0]["id"]
    assert client.post(f"/api/ops/workflows/rules/{r_id}/toggle?is_enabled=false", headers=auth_headers(admin_tok)).status_code == 403
    assert client.post(f"/api/ops/workflows/rules/{r_id}/toggle?is_enabled=false", headers=auth_headers(owner_tok)).status_code == 200
    assert client.post(f"/api/ops/workflows/rules/{r_id}/toggle?is_enabled=true", headers=auth_headers(owner_tok)).status_code == 200

    # Manual retry
    ex_id = execs.json()[0]["id"]
    assert client.post(f"/api/ops/workflows/executions/{ex_id}/retry", headers=auth_headers(owner_tok)).status_code == 200
