import pytest
from datetime import datetime, timezone
from decimal import Decimal
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def get_token(email: str, password: str = "Foodflow@123") -> str:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, f"Login failed for {email}: {res.text}"
    return res.json()["access_token"]

def auth_header(email: str) -> dict:
    return {"Authorization": f"Bearer {get_token(email)}"}


# ============================================================
# 1. WORK ORDER LIFECYCLE & MATERIAL AVAILABILITY
# ============================================================

def test_work_order_crud_and_status_transitions():
    admin_hdr = auth_header("admin@foodflow.local")
    supervisor_hdr = auth_header("production@foodflow.local")

    # Fetch product MUR-200
    prod_res = client.get("/api/products", headers=admin_hdr)
    assert prod_res.status_code == 200
    murukku = next(p for p in prod_res.json() if p["sku"] == "MUR-200")

    # Fetch BOM
    bom_res = client.get(f"/api/bom?product_id={murukku['id']}", headers=admin_hdr)
    assert bom_res.status_code == 200
    bom = bom_res.json()[0]

    # 1. Supervisor creates Work Order
    create_payload = {
        "product_id": murukku["id"],
        "bom_id": bom["id"],
        "planned_batch_quantity": "1.00",
        "planned_output_quantity": "200.00",
        "planned_production_date": datetime.now(timezone.utc).isoformat(),
        "notes": "Test Batch 001"
    }
    create_res = client.post("/api/production/work-orders", json=create_payload, headers=supervisor_hdr)
    assert create_res.status_code == 201
    wo = create_res.json()
    wo_id = wo["id"]
    assert wo["status"] == "draft"
    assert wo["work_order_number"].startswith("WO-")
    assert wo["bom_version"] == bom["version"]
    assert Decimal(str(wo["planned_batch_quantity"])) == Decimal("1.00")
    assert Decimal(str(wo["planned_output_quantity"])) == Decimal("200.00")

    # 2. Update draft work order
    update_res = client.put(f"/api/production/work-orders/{wo_id}", json={"notes": "Updated Test Batch 001"}, headers=supervisor_hdr)
    assert update_res.status_code == 200
    assert update_res.json()["notes"] == "Updated Test Batch 001"

    # 3. Check material availability
    avail_res = client.get(f"/api/production/work-orders/{wo_id}/availability", headers=supervisor_hdr)
    assert avail_res.status_code == 200
    avail_data = avail_res.json()
    assert avail_data["work_order_id"] == wo_id
    assert len(avail_data["items"]) == 5
    assert avail_data["all_materials_available"] is True
    assert Decimal(str(avail_data["total_estimated_material_cost"])) > Decimal("0")

    # 4. Cancel work order
    cancel_res = client.post(f"/api/production/work-orders/{wo_id}/cancel?reason=Testing+Cancellation", headers=admin_hdr)
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "cancelled"

    # Cannot edit cancelled work order
    cant_edit = client.put(f"/api/production/work-orders/{wo_id}", json={"notes": "Illegal edit"}, headers=supervisor_hdr)
    assert cant_edit.status_code == 400


def test_material_availability_shortage_detection():
    admin_hdr = auth_header("admin@foodflow.local")

    prod_res = client.get("/api/products", headers=admin_hdr)
    murukku = next(p for p in prod_res.json() if p["sku"] == "MUR-200")

    # Request huge batch (e.g. 1000 batches = 40,000 kg flour) to trigger shortage
    huge_payload = {
        "product_id": murukku["id"],
        "planned_batch_quantity": "1000.00",
        "planned_output_quantity": "200000.00",
        "planned_production_date": datetime.now(timezone.utc).isoformat(),
        "notes": "Excessive Batch to test shortage"
    }
    res = client.post("/api/production/work-orders", json=huge_payload, headers=admin_hdr)
    assert res.status_code == 201
    huge_wo = res.json()

    avail_res = client.get(f"/api/production/work-orders/{huge_wo['id']}/availability", headers=admin_hdr)
    assert avail_res.status_code == 200
    avail = avail_res.json()
    assert avail["all_materials_available"] is False
    assert any(Decimal(str(item["shortage_quantity"])) > Decimal("0") for item in avail["items"])

    # Attempting to approve must fail due to shortage
    approve_fail = client.post(f"/api/production/work-orders/{huge_wo['id']}/approve", headers=admin_hdr)
    assert approve_fail.status_code == 400
    assert "insufficient stock" in approve_fail.json()["detail"].lower()


# ============================================================
# 2. MANDATORY NIT TRICHY BENCHMARK PRODUCTION SCENARIO
# ============================================================

def test_mandatory_benchmark_production_workflow():
    """
    Exact Section 9 Benchmark Challenge:
    - Product: Murukku 200g (MUR-200)
    - BOM batch: 200 packets
      Flour: 40 kg, Oil: 10 L, Spice: 1.2 kg, Pouch: 200 pcs, Carton: 10 pcs
    - Pre-production inventory:
      Flour: 160 kg (from Phase 2 purchase)
      Oil: 30 litres
      Spice: 5 kg
      Pouch: 500 pieces
      Carton: 30 pieces
      Finished Goods (Murukku 200g): 50 packets
    - Actual consumption:
      Flour: 40 kg (0% variance)
      Oil: 10.5 litres (+5% variance)
      Spice: 1.2 kg (0% variance)
      Pouch: 194 pieces (188 good + 6 damaged)
      Carton: 9 pieces (-10% variance)
      Good output: 188 packets (Yield variance: -6%)
      Damaged packaging: 6 pouches
    - Costing:
      Flour: 40 * 43.125 = 1725
      Oil: 10.5 * 140 = 1470
      Spice: 1.2 * 200 = 240
      Pouch: 194 * 2.50 = 485
      Carton: 9 * 15 = 135
      Material Cost = ₹4,055
      Labour = ₹1,200
      Gas and electricity = ₹600
      Total Production Cost = ₹5,855
      Cost per good packet = 5855 / 188 = ₹31.1436 (~₹31.14)
    - Closing inventory:
      Flour: 120 kg
      Oil: 19.5 litres
      Spice: 3.8 kg
      Pouch: 306 pieces
      Carton: 21 pieces
      Murukku 200g: 238 packets (50 opening + 188 production)
    """
    admin_hdr = auth_header("admin@foodflow.local")
    supervisor_hdr = auth_header("production@foodflow.local")

    # Establish exact Section 9 Pre-Production Benchmark Inventory Baseline
    from app.database import SessionLocal
    from app.models import StockBalance, InventoryItem
    with SessionLocal() as session:
        bench_opening = {
            "FLOUR": (Decimal("160.000"), Decimal("43.1250")),
            "OIL": (Decimal("30.000"), Decimal("140.0000")),
            "SPICE": (Decimal("5.000"), Decimal("200.0000")),
            "POUCH-200": (Decimal("500.000"), Decimal("2.5000")),
            "CARTON": (Decimal("30.000"), Decimal("15.0000")),
            "MUR-200-FG": (Decimal("50.000"), Decimal("0.0000")),
        }
        for code, (qty, avg_cost) in bench_opening.items():
            item = session.query(InventoryItem).filter_by(code=code).first()
            if item:
                bal = session.query(StockBalance).filter_by(inventory_item_id=item.id).first()
                if bal:
                    bal.quantity = qty
                    bal.avg_cost = avg_cost
                else:
                    session.add(StockBalance(inventory_item_id=item.id, quantity=qty, avg_cost=avg_cost))
        session.commit()

    # Fetch product & items
    murukku = next(p for p in client.get("/api/products", headers=admin_hdr).json() if p["sku"] == "MUR-200")
    inv_items = {it["code"]: it for it in client.get("/api/inventory/items", headers=admin_hdr).json()}

    # 1. Create Work Order for 1 Standard Batch (200 packets)
    create_payload = {
        "product_id": murukku["id"],
        "planned_batch_quantity": "1.00",
        "planned_output_quantity": "200.00",
        "planned_production_date": datetime.now(timezone.utc).isoformat(),
        "notes": "Mandatory Benchmark Production Run"
    }
    wo_res = client.post("/api/production/work-orders", json=create_payload, headers=supervisor_hdr)
    assert wo_res.status_code == 201
    wo = wo_res.json()
    wo_id = wo["id"]

    # 2. Check Material Availability
    avail_res = client.get(f"/api/production/work-orders/{wo_id}/availability", headers=supervisor_hdr)
    assert avail_res.status_code == 200
    assert avail_res.json()["all_materials_available"] is True

    # 3. Approve Work Order (Admin)
    app_res = client.post(f"/api/production/work-orders/{wo_id}/approve", headers=admin_hdr)
    assert app_res.status_code == 200
    assert app_res.json()["status"] == "approved"
    assert app_res.json()["approved_by_name"] == "Factory Admin"

    # 4. Start Production (Supervisor)
    start_res = client.post(
        f"/api/production/work-orders/{wo_id}/start",
        json={"notes": "Benchmark Production Started"},
        headers=supervisor_hdr
    )
    assert start_res.status_code == 200
    assert start_res.json()["status"] == "in_progress"

    # 5. Issue Materials (or execute with exact consumption)
    # Benchmark consumption:
    # FLOUR: 40 kg
    # OIL: 10.5 L
    # SPICE: 1.2 kg
    # POUCH-200: 194 pcs (damaged: 6)
    # CARTON: 9 pcs
    complete_payload = {
        "actual_quantity_produced": "188.00",
        "good_quantity": "188.00",
        "rejected_quantity": "0.00",
        "damaged_packaging_quantity": "6.00",
        "consumption_lines": [
            {
                "inventory_item_id": inv_items["FLOUR"]["id"],
                "actual_quantity_consumed": "40.000",
                "damaged_quantity": "0",
                "unit": "kg",
                "notes": "Flour consumption"
            },
            {
                "inventory_item_id": inv_items["OIL"]["id"],
                "actual_quantity_consumed": "10.500",
                "damaged_quantity": "0",
                "unit": "litre",
                "notes": "Oil consumption (+5% extra fry loss)"
            },
            {
                "inventory_item_id": inv_items["SPICE"]["id"],
                "actual_quantity_consumed": "1.200",
                "damaged_quantity": "0",
                "unit": "kg",
                "notes": "Spice mix"
            },
            {
                "inventory_item_id": inv_items["POUCH-200"]["id"],
                "actual_quantity_consumed": "194.000",
                "damaged_quantity": "6.000",
                "unit": "piece",
                "notes": "188 good pouches + 6 packaging machine seal damages"
            },
            {
                "inventory_item_id": inv_items["CARTON"]["id"],
                "actual_quantity_consumed": "9.000",
                "damaged_quantity": "0",
                "unit": "piece",
                "notes": "9 shipping cartons"
            }
        ],
        "expenses": [
            {
                "expense_type": "labour",
                "description": "Frying & packaging floor labour",
                "amount": "1200.00"
            },
            {
                "expense_type": "gas_electricity",
                "description": "Commercial LPG and factory power",
                "amount": "600.00"
            }
        ],
        "notes": "Benchmark production run completed with 188 packets good output."
    }

    # 6. Complete Production
    complete_res = client.post(
        f"/api/production/work-orders/{wo_id}/complete",
        json=complete_payload,
        headers=supervisor_hdr
    )
    assert complete_res.status_code == 200
    completed_wo = complete_res.json()
    assert completed_wo["status"] == "completed"

    # --- VERIFY COSTING ---
    cs = completed_wo["cost_summary"]
    assert cs is not None
    assert Decimal(str(cs["material_cost"])) == Decimal("4055.00")
    assert Decimal(str(cs["labour_cost"])) == Decimal("1200.00")
    assert Decimal(str(cs["utility_cost"])) == Decimal("600.00")
    assert Decimal(str(cs["total_production_cost"])) == Decimal("5855.00")
    assert Decimal(str(cs["good_output"])) == Decimal("188.00")
    assert abs(Decimal(str(cs["cost_per_packet"])) - Decimal("31.1436")) < Decimal("0.001")
    assert Decimal(str(cs["yield_variance_pct"])) == Decimal("-6.00")

    # --- VERIFY VARIANCES ---
    variances = {v["inventory_item_code"]: v for v in completed_wo["variances"] if v["variance_type"] == "material_consumption"}
    assert float(variances["FLOUR"]["percentage_variance"]) == 0.0
    assert variances["FLOUR"]["status"] == "within_plan"

    assert float(variances["OIL"]["percentage_variance"]) == 5.0
    assert variances["OIL"]["status"] == "overconsumption"

    assert float(variances["SPICE"]["percentage_variance"]) == 0.0
    assert variances["SPICE"]["status"] == "within_plan"

    assert float(variances["POUCH-200"]["percentage_variance"]) == -3.0
    assert variances["POUCH-200"]["status"] == "underconsumption"

    assert float(variances["CARTON"]["percentage_variance"]) == -10.0
    assert variances["CARTON"]["status"] == "underconsumption"

    yield_var = next(v for v in completed_wo["variances"] if v["variance_type"] == "yield")
    assert float(yield_var["percentage_variance"]) == -6.0

    # --- VERIFY CLOSING INVENTORY BALANCES ---
    # Expected closing inventory:
    # Flour: 120 kg
    # Oil: 19.5 litres
    # Spice: 3.8 kg
    # Pouch: 306 pieces
    # Carton: 21 pieces
    # Murukku 200g: 238 packets
    balances_res = client.get("/api/inventory/balances", headers=admin_hdr)
    assert balances_res.status_code == 200
    stock_balances = {b["inventory_item_code"]: Decimal(str(b["quantity"])) for b in balances_res.json()}

    assert stock_balances["FLOUR"] == Decimal("120.000")
    assert stock_balances["OIL"] == Decimal("19.500")
    assert stock_balances["SPICE"] == Decimal("3.800")
    assert stock_balances["POUCH-200"] == Decimal("306.000")
    assert stock_balances["CARTON"] == Decimal("21.000")
    assert stock_balances["MUR-200-FG"] == Decimal("238.000")

    # --- VERIFY FINISHED GOODS RECEIPT & STOCK LEDGER ---
    assert len(completed_wo["fg_receipts"]) == 1
    fg_rcpt = completed_wo["fg_receipts"][0]
    assert fg_rcpt["receipt_number"].startswith("FGR-")
    assert Decimal(str(fg_rcpt["quantity"])) == Decimal("188.000")
    assert abs(Decimal(str(fg_rcpt["unit_cost"])) - Decimal("31.1436")) < Decimal("0.001")

    # Check stock ledger entries
    ledger_res = client.get("/api/inventory/ledger", headers=admin_hdr)
    assert ledger_res.status_code == 200
    ledger_entries = ledger_res.json()

    # Find the finished goods production receipt in ledger
    fg_ledger = next((l for l in ledger_entries if l["source_type"] == "production_receipt" and l["inventory_item_code"] == "MUR-200-FG"), None)
    assert fg_ledger is not None
    assert Decimal(str(fg_ledger["quantity_delta"])) == Decimal("188.000")

    # Cannot complete again (duplicate completion prevention)
    dup_res = client.post(f"/api/production/work-orders/{wo_id}/complete", json=complete_payload, headers=supervisor_hdr)
    assert dup_res.status_code == 400
    assert "already marked as completed" in dup_res.json()["detail"].lower()


# ============================================================
# 3. RBAC PERMISSIONS ENFORCEMENT
# ============================================================

def test_production_rbac_permissions():
    owner_hdr = auth_header("owner@foodflow.local")
    admin_hdr = auth_header("admin@foodflow.local")
    supervisor_hdr = auth_header("production@foodflow.local")
    accountant_hdr = auth_header("accountant@foodflow.local")
    salesman_hdr = auth_header("salesman.a@foodflow.local")

    # 1. Salesman is FORBIDDEN (403) from all production endpoints
    assert client.get("/api/production/dashboard", headers=salesman_hdr).status_code == 403
    assert client.get("/api/production/work-orders", headers=salesman_hdr).status_code == 403
    assert client.post("/api/production/work-orders", json={}, headers=salesman_hdr).status_code == 403
    assert client.get("/api/production/variance", headers=salesman_hdr).status_code == 403
    assert client.get("/api/production/costs", headers=salesman_hdr).status_code == 403
    assert client.get("/api/production/reports", headers=salesman_hdr).status_code == 403

    # 2. Accountant has READ-ONLY access
    assert client.get("/api/production/dashboard", headers=accountant_hdr).status_code == 200
    assert client.get("/api/production/work-orders", headers=accountant_hdr).status_code == 200
    assert client.get("/api/production/variance", headers=accountant_hdr).status_code == 200
    assert client.get("/api/production/costs", headers=accountant_hdr).status_code == 200
    assert client.get("/api/production/reports", headers=accountant_hdr).status_code == 200
    # Accountant cannot create or approve work orders
    assert client.post("/api/production/work-orders", json={}, headers=accountant_hdr).status_code == 403

    # 3. Supervisor cannot approve work orders (Admin/Owner only)
    assert client.post("/api/production/work-orders/1/approve", headers=supervisor_hdr).status_code == 403

    # 4. Owner & Admin have access to dashboard, costs, reports
    assert client.get("/api/production/dashboard", headers=owner_hdr).status_code == 200
    assert client.get("/api/production/dashboard", headers=admin_hdr).status_code == 200
    assert client.get("/api/production/costs", headers=owner_hdr).status_code == 200
