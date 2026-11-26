"""Phase 7: Owner Intelligence, Business Insights & Smart Alerts Test Suite."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from fastapi.testclient import TestClient

from app.main import app
from app.database import SessionLocal
from app.models import (
    InventoryItem,
    StockBalance,
    StockLedger,
    InventoryThreshold,
    CustomerReceivable,
    BusinessAlert,
    AlertAcknowledgement,
)
from app.services.stock_ledger import get_detailed_stock_reconciliation

client = TestClient(app)


def get_token(email: str, password: str = "Foodflow@123") -> str:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_health_phase7():
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["phase"] >= 7


def test_executive_dashboard_and_date_filters():
    owner_tok = get_token("owner@foodflow.local")

    for preset in ["today", "this_week", "this_month", "last_month", "this_quarter", "this_year"]:
        res = client.get(f"/api/intelligence/dashboard?date_preset={preset}", headers=auth_headers(owner_tok))
        assert res.status_code == 200, f"Preset {preset} failed: {res.text}"
        data = res.json()
        assert "kpis" in data
        assert "total_sales" in data["kpis"]
        assert "collected_payments" in data["kpis"]
        assert "previous_value" in data["kpis"]["total_sales"]
        assert "change_pct" in data["kpis"]["total_sales"]

    # Empty future date range produces valid empty state without errors
    res_empty = client.get(
        "/api/intelligence/dashboard?date_preset=custom&start_date=2099-01-01&end_date=2099-01-31",
        headers=auth_headers(owner_tok),
    )
    assert res_empty.status_code == 200
    assert res_empty.json()["kpis"]["total_sales"]["value"] == 0.0
    assert res_empty.json()["kpis"]["collected_payments"]["value"] == 0.0


def test_dashboard_does_not_modify_stock_or_reconciliation():
    owner_tok = get_token("owner@foodflow.local")
    db = SessionLocal()
    try:
        before = get_detailed_stock_reconciliation(db)
        res = client.get("/api/intelligence/dashboard", headers=auth_headers(owner_tok))
        assert res.status_code == 200
        after = get_detailed_stock_reconciliation(db)
        assert before["discrepancy_count"] == after["discrepancy_count"]
        for b_item, a_item in zip(before["items"], after["items"]):
            assert b_item["stored_stock_balance"] == a_item["stored_stock_balance"]
    finally:
        db.close()


def test_sales_intelligence_distinguishes_invoiced_vs_collections_and_geography():
    owner_tok = get_token("owner@foodflow.local")
    res = client.get("/api/intelligence/sales/overview", headers=auth_headers(owner_tok))
    assert res.status_code == 200
    data = res.json()
    assert "overview" in data
    assert "trends" in data
    assert "products" in data
    assert "customers" in data
    assert "geography" in data

    fin_res = client.get("/api/intelligence/finance/overview", headers=auth_headers(owner_tok))
    assert fin_res.status_code == 200
    fin = fin_res.json()
    assert fin["business_health"]["operating_expenses"] == "Not available — required accounting data is not tracked."
    assert fin["business_health"]["net_profit"] == "Not available — required accounting data is not tracked."


def test_inventory_thresholds_classification_and_insufficient_history():
    owner_tok = get_token("owner@foodflow.local")

    # Fetch items and configure threshold for SPICE
    th_list = client.get("/api/intelligence/inventory/thresholds", headers=auth_headers(owner_tok))
    assert th_list.status_code == 200
    spice = next(t for t in th_list.json() if t["item_code"] == "SPICE")

    # Set reorder_level higher than current stock to trigger low/critical classification & reorder qty
    upsert_res = client.post(
        "/api/intelligence/inventory/thresholds",
        json={
            "inventory_item_id": spice["inventory_item_id"],
            "minimum_stock": 1.0,
            "reorder_level": 50.0,
            "safety_stock": 2.0,
            "maximum_stock": 100.0,
        },
        headers=auth_headers(owner_tok),
    )
    assert upsert_res.status_code == 200

    inv_res = client.get("/api/intelligence/inventory/overview", headers=auth_headers(owner_tok))
    assert inv_res.status_code == 200
    inv_data = inv_res.json()
    spice_intel = next(i for i in inv_data["items"] if i["item_code"] == "SPICE")
    assert spice_intel["risk_classification"] in {"low", "critical"}
    assert spice_intel["suggested_reorder_quantity"] == round(100.0 - spice_intel["available_stock"], 3)

    # Item with <2 outward ledger entries must report Insufficient usage history
    # Create a brand new item with no outward consumption
    new_item_res = client.post(
        "/api/inventory/items",
        json={
            "code": "NO-HIST-ITEM",
            "name": "New Spice Test",
            "category": "raw_material",
            "base_unit": "kg",
            "reorder_level": 5.0,
            "opening_quantity": 20.0,
            "opening_unit_cost": 100.0,
        },
        headers=auth_headers(owner_tok),
    )
    assert new_item_res.status_code == 201
    inv_res2 = client.get("/api/intelligence/inventory/forecast", headers=auth_headers(owner_tok))
    assert inv_res2.status_code == 200
    no_hist = next(i for i in inv_res2.json()["items"] if i["item_code"] == "NO-HIST-ITEM")
    assert no_hist["avg_daily_consumption"] is None
    assert no_hist["days_remaining_display"] == "Insufficient usage history"


def test_production_intelligence_yield_and_variance():
    prod_tok = get_token("production@foodflow.local")
    for ep in ["overview", "yield", "variance", "costing"]:
        res = client.get(f"/api/intelligence/production/{ep}", headers=auth_headers(prod_tok))
        assert res.status_code == 200, res.text

    ov = client.get("/api/intelligence/production/overview", headers=auth_headers(prod_tok)).json()
    assert "kpis" in ov
    assert "average_yield_pct" in ov["kpis"]


def test_smart_alerts_idempotency_acknowledge_and_resolve():
    owner_tok = get_token("owner@foodflow.local")
    acc_tok = get_token("accountant@foodflow.local")

    # Ensure an overdue invoice exists to test overdue_invoice alert
    db = SessionLocal()
    try:
        rec = db.query(CustomerReceivable).filter(CustomerReceivable.outstanding_amount > Decimal("0")).first()
        if rec:
            rec.due_date = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=10)
            db.commit()
    finally:
        db.close()

    # Evaluate alerts twice -> second run must NOT create duplicates
    ev1 = client.post("/api/intelligence/alerts/evaluate", headers=auth_headers(owner_tok))
    assert ev1.status_code == 200
    ev2 = client.post("/api/intelligence/alerts/evaluate", headers=auth_headers(owner_tok))
    assert ev2.status_code == 200
    assert ev2.json()["new_alerts_created"] == 0

    alerts_res = client.get("/api/intelligence/alerts", headers=auth_headers(owner_tok))
    assert alerts_res.status_code == 200
    alerts_list = alerts_res.json()["items"]
    assert len(alerts_list) > 0

    target_alert = alerts_list[0]
    aid = target_alert["id"]

    # Acknowledge alert
    ack_res = client.post(
        f"/api/intelligence/alerts/{aid}/acknowledge",
        json={"note": "Investigating alert"},
        headers=auth_headers(owner_tok),
    )
    assert ack_res.status_code == 200
    assert ack_res.json()["status"] == "acknowledged"
    assert ack_res.json()["is_read"] is True

    # Resolve alert (must preserve history)
    res_res = client.post(
        f"/api/intelligence/alerts/{aid}/resolve",
        json={"resolution_note": "Action taken and verified"},
        headers=auth_headers(owner_tok),
    )
    assert res_res.status_code == 200
    assert res_res.json()["status"] == "resolved"

    detail = client.get(f"/api/intelligence/alerts/{aid}", headers=auth_headers(owner_tok)).json()
    assert detail["status"] == "resolved"
    assert len(detail["acknowledgements"]) >= 2

    # Recommendations endpoint works
    rec_res = client.get("/api/intelligence/recommendations", headers=auth_headers(owner_tok))
    assert rec_res.status_code == 200
    assert "items" in rec_res.json()


def test_phase7_rbac_restrictions():
    sales_tok = get_token("salesman.a@foodflow.local")
    prod_tok = get_token("production@foodflow.local")
    acc_tok = get_token("accountant@foodflow.local")

    # Salesman: allowed on sales intelligence, 403 on finance, inventory, production, executive dashboard
    assert client.get("/api/intelligence/sales/overview", headers=auth_headers(sales_tok)).status_code == 200
    assert client.get("/api/intelligence/dashboard", headers=auth_headers(sales_tok)).status_code == 403
    assert client.get("/api/intelligence/finance/overview", headers=auth_headers(sales_tok)).status_code == 403
    assert client.get("/api/intelligence/inventory/overview", headers=auth_headers(sales_tok)).status_code == 403
    assert client.get("/api/intelligence/production/overview", headers=auth_headers(sales_tok)).status_code == 403

    # Production: allowed on production & inventory, 403 on finance, sales, executive dashboard
    assert client.get("/api/intelligence/production/overview", headers=auth_headers(prod_tok)).status_code == 200
    assert client.get("/api/intelligence/inventory/overview", headers=auth_headers(prod_tok)).status_code == 200
    assert client.get("/api/intelligence/finance/overview", headers=auth_headers(prod_tok)).status_code == 403
    assert client.get("/api/intelligence/sales/overview", headers=auth_headers(prod_tok)).status_code == 403
    assert client.get("/api/intelligence/dashboard", headers=auth_headers(prod_tok)).status_code == 403

    # Accountant: allowed on finance, sales, executive dashboard; 403 on production & inventory thresholds
    assert client.get("/api/intelligence/finance/overview", headers=auth_headers(acc_tok)).status_code == 200
    assert client.get("/api/intelligence/sales/overview", headers=auth_headers(acc_tok)).status_code == 200
    assert client.get("/api/intelligence/dashboard", headers=auth_headers(acc_tok)).status_code == 200
    assert client.get("/api/intelligence/production/overview", headers=auth_headers(acc_tok)).status_code == 403
    assert client.get("/api/intelligence/inventory/overview", headers=auth_headers(acc_tok)).status_code == 403
