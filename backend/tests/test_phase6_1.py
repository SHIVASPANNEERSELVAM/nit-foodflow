"""Phase 6.1: Data Integrity, Duplicate Posting Protection & Reconciliation Hardening Tests."""

from decimal import Decimal
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.main import app
from app.database import SessionLocal
from app.models import InventoryItem, StockBalance, StockLedger, AuditLog
from app.services.stock_ledger import (
    post_stock_movement,
    get_detailed_stock_reconciliation,
)

client = TestClient(app)


def get_token(email: str, password: str = "Foodflow@123") -> str:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_duplicate_stock_movement_blocked():
    db = SessionLocal()
    try:
        flour = db.query(InventoryItem).filter(InventoryItem.code == "FLOUR").first()
        assert flour is not None

        post_stock_movement(
            db,
            inventory_item_id=flour.id,
            movement_type="receipt",
            quantity_delta=Decimal("10.000"),
            unit_cost=Decimal("42.0000"),
            source_type="purchase",
            source_id="PO-IDEMPOTENCY-TEST-001",
            notes="First posting",
            allow_duplicate=False,
        )
        db.flush()

        with pytest.raises(HTTPException) as exc_info:
            post_stock_movement(
                db,
                inventory_item_id=flour.id,
                movement_type="receipt",
                quantity_delta=Decimal("10.000"),
                unit_cost=Decimal("42.0000"),
                source_type="purchase",
                source_id="PO-IDEMPOTENCY-TEST-001",
                notes="Duplicate posting",
                allow_duplicate=False,
            )
        assert exc_info.value.status_code == 409
        db.rollback()
    finally:
        db.close()


def test_transaction_rollback_preserves_ledger_integrity():
    db = SessionLocal()
    try:
        flour = db.query(InventoryItem).filter(InventoryItem.code == "FLOUR").first()
        count_before = db.query(StockLedger).filter(StockLedger.inventory_item_id == flour.id).count()

        post_stock_movement(
            db,
            inventory_item_id=flour.id,
            movement_type="receipt",
            quantity_delta=Decimal("5.000"),
            unit_cost=Decimal("42.0000"),
            source_type="purchase",
            source_id="PO-ROLLBACK-TEST-001",
            allow_duplicate=False,
        )
        db.rollback()

        count_after = db.query(StockLedger).filter(StockLedger.inventory_item_id == flour.id).count()
        assert count_after == count_before
    finally:
        db.close()


def test_reconciliation_detection_and_controlled_adjustment():
    owner_tok = get_token("owner@foodflow.local")
    sales_tok = get_token("salesman.a@foodflow.local")
    prod_tok = get_token("production@foodflow.local")

    db = SessionLocal()
    try:
        spice = db.query(InventoryItem).filter(InventoryItem.code == "SPICE").first()
        bal = db.query(StockBalance).filter(StockBalance.inventory_item_id == spice.id).first()
        orig_qty = Decimal(str(bal.quantity))
        # Simulate an unlogged balance discrepancy
        bal.quantity = orig_qty + Decimal("2.500")
        db.commit()

        # 1. Reconciliation report must detect discrepancy without silently modifying stock
        rep = get_detailed_stock_reconciliation(db)
        assert rep["is_fully_reconciled"] is False
        spice_row = next(r for r in rep["items"] if r["item_code"] == "SPICE")
        assert spice_row["discrepancy"] == 2.5

        # 2. RBAC: salesman and production cannot apply reconciliation adjustments
        for tok in (sales_tok, prod_tok):
            r_deny = client.post(
                f"/api/inventory/reconciliation/adjust?inventory_item_id={spice.id}&target_balance={orig_qty}&reason=Unauthorized+test",
                headers=auth_headers(tok),
            )
            assert r_deny.status_code == 403

        # 3. Owner applies controlled reconciliation adjustment
        r_ok = client.post(
            f"/api/inventory/reconciliation/adjust?inventory_item_id={spice.id}&target_balance={orig_qty}&reason=Verified+physical+count+correction",
            headers=auth_headers(owner_tok),
        )
        assert r_ok.status_code == 200, r_ok.text
        adj_data = r_ok.json()
        assert adj_data["reconciled_balance"] == float(orig_qty)

        # 4. Verify reconciliation now passes and AuditLog recorded it
        db.expire_all()
        rep_after = get_detailed_stock_reconciliation(db)
        spice_after = next(r for r in rep_after["items"] if r["item_code"] == "SPICE")
        assert spice_after["discrepancy"] == 0.0
        assert spice_after["status"] == "Reconciled"

        audit = db.query(AuditLog).filter(
            AuditLog.action == "STOCK_RECONCILIATION_ADJUSTMENT",
            AuditLog.entity_id == str(spice.id),
        ).first()
        assert audit is not None
    finally:
        db.close()


def test_standard_stock_adjustment_keeps_ledger_reconciled():
    admin_tok = get_token("admin@foodflow.local")
    items_res = client.get("/api/inventory/items", headers=auth_headers(admin_tok))
    assert items_res.status_code == 200
    oil = next(i for i in items_res.json() if i["code"] == "OIL")

    rec_before = client.get("/api/inventory/reconciliation", headers=auth_headers(admin_tok)).json()
    oil_before = next(r for r in rec_before["items"] if r["item_code"] == "OIL")

    adj_res = client.post(
        "/api/inventory/adjustments",
        json={
            "inventory_item_id": oil["id"],
            "adjustment_type": "positive",
            "quantity": "1.500",
            "reason": "Phase 6.1 reconciliation check adjustment",
        },
        headers=auth_headers(admin_tok),
    )
    assert adj_res.status_code == 201, adj_res.text

    rec_after = client.get("/api/inventory/reconciliation", headers=auth_headers(admin_tok))
    assert rec_after.status_code == 200
    oil_after = next(r for r in rec_after.json()["items"] if r["item_code"] == "OIL")
    assert round(oil_after["stored_stock_balance"] - oil_before["stored_stock_balance"], 3) == 1.5
    assert round(oil_after["ledger_closing_balance"] - oil_before["ledger_closing_balance"], 3) == 1.5
    assert oil_after["discrepancy"] == oil_before["discrepancy"]
