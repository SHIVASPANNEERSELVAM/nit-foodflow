import pytest
from datetime import datetime, timezone
from decimal import Decimal
from fastapi.testclient import TestClient
from app.main import app
from app.services.unit_conversion import convert_unit, are_units_compatible
from app.services.valuation import calculate_weighted_average_cost

client = TestClient(app)

def get_token(email: str, password: str = "Foodflow@123") -> str:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, f"Login failed for {email}: {res.text}"
    return res.json()["access_token"]

def auth_header(email: str) -> dict:
    return {"Authorization": f"Bearer {get_token(email)}"}

# ============================================================
# 1. UNIT CONVERSION & VALUATION FORMULA UNIT TESTS
# ============================================================
def test_unit_conversions_logic():
    # Mass conversions
    assert are_units_compatible("kg", "g") is True
    assert are_units_compatible("kg", "kg") is True
    assert convert_unit(Decimal("2.5"), "kg", "g") == Decimal("2500")
    assert convert_unit(Decimal("500"), "g", "kg") == Decimal("0.5")

    # Volume conversions
    assert are_units_compatible("litre", "ml") is True
    assert convert_unit(Decimal("3"), "litre", "ml") == Decimal("3000")
    assert convert_unit(Decimal("1500"), "ml", "litre") == Decimal("1.5")

    # Packaging: 1 carton = 20 packets
    assert are_units_compatible("carton", "packet") is True
    assert convert_unit(Decimal("2"), "carton", "packet") == Decimal("40")
    assert convert_unit(Decimal("60"), "packet", "carton") == Decimal("3")

    # Incompatible units
    assert are_units_compatible("kg", "litre") is False
    assert are_units_compatible("kg", "packet") is False
    assert are_units_compatible("piece", "kg") is False

    with pytest.raises(ValueError, match="Incompatible unit conversion"):
        convert_unit(Decimal("10"), "kg", "litre")

def test_weighted_average_valuation_formula():
    # Exact NIT Trichy Benchmark calculation:
    # 100 kg @ ₹42 + 60 kg @ ₹45 = 160 kg @ ₹43.125
    rate = calculate_weighted_average_cost(
        old_qty=Decimal("100"),
        old_avg_cost=Decimal("42.0000"),
        purchased_qty=Decimal("60"),
        purchase_rate=Decimal("45.0000")
    )
    assert rate == Decimal("43.1250")

    # Zero opening quantity: average cost is the purchase rate
    rate_zero = calculate_weighted_average_cost(
        old_qty=Decimal("0"),
        old_avg_cost=Decimal("0.0000"),
        purchased_qty=Decimal("50"),
        purchase_rate=Decimal("75.5000")
    )
    assert rate_zero == Decimal("75.5000")

    # Multiple successive purchases
    # 160 kg @ 43.125 + 40 kg @ 50.0 = ((160 * 43.125) + (40 * 50)) / 200 = (6900 + 2000) / 200 = 8900 / 200 = 44.5
    rate_next = calculate_weighted_average_cost(
        old_qty=Decimal("160"),
        old_avg_cost=rate,
        purchased_qty=Decimal("40"),
        purchase_rate=Decimal("50.0000")
    )
    assert rate_next == Decimal("44.5000")

# ============================================================
# 2. SUPPLIER MANAGEMENT CRUD & RBAC
# ============================================================
def test_supplier_crud_and_duplicate_prevention():
    admin_hdr = auth_header("admin@foodflow.local")

    new_supp = {
        "code": "SUP-TEST-DAL",
        "name": "Madurai Dhal Traders",
        "contact_person": "A. Senthil",
        "phone": "+91 94431 88001",
        "email": "senthil@dhaltraders.com",
        "address": "45 Goods Shed St, Madurai",
        "city": "Madurai",
        "state": "Tamil Nadu",
        "gstin": "33AABCD1111E1Z9",
        "payment_terms": "Net 15",
        "is_active": True
    }
    # Create
    res = client.post("/api/suppliers", json=new_supp, headers=admin_hdr)
    if res.status_code == 400: # Already created
        pass
    else:
        assert res.status_code == 201
        data = res.json()
        assert data["code"] == "SUP-TEST-DAL"
        assert data["name"] == "Madurai Dhal Traders"

    # Duplicate code rejected
    res_dup = client.post("/api/suppliers", json=new_supp, headers=admin_hdr)
    assert res_dup.status_code == 400
    assert "already exists" in res_dup.json()["detail"].lower()

    # Read list
    res_list = client.get("/api/suppliers", headers=admin_hdr)
    assert res_list.status_code == 200
    all_supps = res_list.json()
    created = next(s for s in all_supps if s["code"] == "SUP-TEST-DAL")

    # Read single
    res_single = client.get(f"/api/suppliers/{created['id']}", headers=admin_hdr)
    assert res_single.status_code == 200
    assert res_single.json()["code"] == "SUP-TEST-DAL"

    # Update
    res_upd = client.put(f"/api/suppliers/{created['id']}", json={"payment_terms": "Net 45"}, headers=admin_hdr)
    assert res_upd.status_code == 200
    assert res_upd.json()["payment_terms"] == "Net 45"

    # Status toggle
    res_toggle = client.patch(f"/api/suppliers/{created['id']}/status?is_active=false", headers=admin_hdr)
    assert res_toggle.status_code == 200
    assert res_toggle.json()["is_active"] is False

    # Reset back to active
    client.patch(f"/api/suppliers/{created['id']}/status?is_active=true", headers=admin_hdr)

def test_supplier_rbac_blocks_salesman():
    salesman_hdr = auth_header("salesman.a@foodflow.local")

    # Salesman cannot view or create suppliers
    assert client.get("/api/suppliers", headers=salesman_hdr).status_code == 403
    assert client.post("/api/suppliers", json={"code": "X", "name": "Y"}, headers=salesman_hdr).status_code == 403

# ============================================================
# 3. PURCHASE MANAGEMENT & MANDATORY BENCHMARK SCENARIO
# ============================================================
def test_mandatory_benchmark_purchase_workflow():
    admin_hdr = auth_header("admin@foodflow.local")

    # 1. Fetch FLOUR inventory item and SUP-FLOUR supplier
    inv_items = client.get("/api/inventory/items", headers=admin_hdr).json()
    flour_item = next(i for i in inv_items if i["code"] == "FLOUR")

    suppliers = client.get("/api/suppliers", headers=admin_hdr).json()
    flour_supp = next(s for s in suppliers if s["code"] == "SUP-FLOUR")

    # Check baseline balance of flour before benchmark purchase
    bal_res = client.get("/api/inventory/balances", headers=admin_hdr)
    flour_bal_before = next(b for b in bal_res.json() if b["inventory_item_code"] == "FLOUR")
    qty_before = float(flour_bal_before["quantity"])
    avg_before = float(flour_bal_before["avg_cost"])

    # 2. Create Purchase Order for 60 kg Flour @ ₹45/kg
    pnum = f"PO-BENCH-{int(datetime.now().timestamp())}"
    purchase_payload = {
        "purchase_number": pnum,
        "supplier_id": flour_supp["id"],
        "supplier_invoice_no": "INV-FLOUR-60KG",
        "purchase_date": datetime.now(timezone.utc).isoformat(),
        "notes": "NIT Trichy Benchmark Flour Purchase",
        "items": [
            {
                "inventory_item_id": flour_item["id"],
                "quantity": "60.000",
                "unit": "kg",
                "unit_rate": "45.0000",
                "tax_pct": "5.00"
            }
        ]
    }

    create_res = client.post("/api/purchases", json=purchase_payload, headers=admin_hdr)
    assert create_res.status_code == 201
    po = create_res.json()
    assert po["status"] == "draft"
    assert float(po["subtotal"]) == 2700.0  # 60 * 45 = 2700
    assert float(po["tax_amount"]) == 135.0 # 5% of 2700 = 135
    assert float(po["total_amount"]) == 2835.0

    # 3. Confirm Purchase Order
    confirm_res = client.post(f"/api/purchases/{po['id']}/confirm", headers=admin_hdr)
    assert confirm_res.status_code == 200
    confirmed_po = confirm_res.json()
    assert confirmed_po["status"] == "confirmed"

    # 4. Verify Stock Ledger Receipt Entry
    ledger_res = client.get(f"/api/inventory/ledger?inventory_item_id={flour_item['id']}&movement_type=receipt", headers=admin_hdr)
    assert ledger_res.status_code == 200
    ledger_entries = ledger_res.json()
    receipt_entry = next((e for e in ledger_entries if e["source_id"] == pnum), None)
    assert receipt_entry is not None
    assert float(receipt_entry["quantity_delta"]) == 60.0
    assert float(receipt_entry["unit_cost"]) == 45.0
    assert receipt_entry["movement_type"] == "receipt"
    assert receipt_entry["source_type"] == "purchase"

    # 5. Verify Stock Balance & Weighted Average Cost
    bal_after_res = client.get("/api/inventory/balances", headers=admin_hdr)
    flour_bal_after = next(b for b in bal_after_res.json() if b["inventory_item_code"] == "FLOUR")
    assert float(flour_bal_after["quantity"]) == qty_before + 60.0

    # If baseline was exactly 100 kg @ ₹42, after 60 kg @ ₹45 it must be exactly 43.125
    if qty_before == 100.0 and avg_before == 42.0:
        assert float(flour_bal_after["quantity"]) == 160.0
        assert float(flour_bal_after["avg_cost"]) == 43.125

def test_prevent_duplicate_confirmation_and_editing():
    admin_hdr = auth_header("admin@foodflow.local")

    # Find any confirmed purchase
    purchases = client.get("/api/purchases?status=confirmed", headers=admin_hdr).json()
    if purchases:
        confirmed_po = purchases[0]

        # Duplicate confirmation must be rejected
        res_dup = client.post(f"/api/purchases/{confirmed_po['id']}/confirm", headers=admin_hdr)
        assert res_dup.status_code == 400
        assert "already" in res_dup.json()["detail"].lower()

        # Editing confirmed purchase must be rejected
        res_edit = client.put(f"/api/purchases/{confirmed_po['id']}", json={"notes": "Hacked"}, headers=admin_hdr)
        assert res_edit.status_code == 400
        assert "cannot edit" in res_edit.json()["detail"].lower()

def test_purchase_validation_invalid_quantities_and_rates():
    admin_hdr = auth_header("admin@foodflow.local")
    suppliers = client.get("/api/suppliers", headers=admin_hdr).json()
    inv_items = client.get("/api/inventory/items", headers=admin_hdr).json()

    # Zero or negative quantity
    bad_payload_qty = {
        "purchase_number": f"PO-BAD-QTY-{int(datetime.now().timestamp())}",
        "supplier_id": suppliers[0]["id"],
        "purchase_date": datetime.now(timezone.utc).isoformat(),
        "items": [
            {
                "inventory_item_id": inv_items[0]["id"],
                "quantity": "-10.000",
                "unit": "kg",
                "unit_rate": "50.0000"
            }
        ]
    }
    assert client.post("/api/purchases", json=bad_payload_qty, headers=admin_hdr).status_code in [400, 422]

    # Negative rate
    bad_payload_rate = {
        "purchase_number": f"PO-BAD-RATE-{int(datetime.now().timestamp())}",
        "supplier_id": suppliers[0]["id"],
        "purchase_date": datetime.now(timezone.utc).isoformat(),
        "items": [
            {
                "inventory_item_id": inv_items[0]["id"],
                "quantity": "10.000",
                "unit": "kg",
                "unit_rate": "-5.0000"
            }
        ]
    }
    assert client.post("/api/purchases", json=bad_payload_rate, headers=admin_hdr).status_code in [400, 422]

def test_purchase_rbac_permissions():
    production_hdr = auth_header("production@foodflow.local")
    salesman_hdr = auth_header("salesman.a@foodflow.local")
    accountant_hdr = auth_header("accountant@foodflow.local")

    # Salesman cannot view purchases
    assert client.get("/api/purchases", headers=salesman_hdr).status_code == 403
    assert client.post("/api/purchases", json={}, headers=salesman_hdr).status_code == 403

    # Production cannot confirm purchases
    assert client.post("/api/purchases/1/confirm", headers=production_hdr).status_code == 403

    # Accountant can view but cannot confirm
    assert client.get("/api/purchases", headers=accountant_hdr).status_code == 200
    assert client.post("/api/purchases/1/confirm", headers=accountant_hdr).status_code == 403

# ============================================================
# 4. STOCK ADJUSTMENTS & AUDIT TRACEABILITY
# ============================================================
def test_stock_adjustments_and_negative_stock_protection():
    admin_hdr = auth_header("admin@foodflow.local")
    inv_items = client.get("/api/inventory/items", headers=admin_hdr).json()
    oil_item = next(i for i in inv_items if i["code"] == "OIL")

    bal_before = client.get("/api/inventory/balances", headers=admin_hdr).json()
    oil_bal = next(b for b in bal_before if b["inventory_item_code"] == "OIL")
    qty_before = float(oil_bal["quantity"])

    # 1. Positive adjustment (+5 L)
    adj_pos = {
        "inventory_item_id": oil_item["id"],
        "adjustment_type": "positive",
        "quantity": "5.000",
        "unit": "litre",
        "reason": "Found physical extra container during stock count",
        "notes": "Verified by inventory auditor"
    }
    res_pos = client.post("/api/inventory/adjustments", json=adj_pos, headers=admin_hdr)
    assert res_pos.status_code == 201
    data_pos = res_pos.json()
    assert float(data_pos["quantity_delta"]) == 5.0
    assert float(data_pos["new_balance"]) == qty_before + 5.0

    # 2. Damage adjustment (-2 L)
    adj_dmg = {
        "inventory_item_id": oil_item["id"],
        "adjustment_type": "damage",
        "quantity": "2.000",
        "unit": "litre",
        "reason": "Container leaked on storage pallet",
        "notes": "Disposed per factory safety guidelines"
    }
    res_dmg = client.post("/api/inventory/adjustments", json=adj_dmg, headers=admin_hdr)
    assert res_dmg.status_code == 201
    data_dmg = res_dmg.json()
    assert float(data_dmg["quantity_delta"]) == -2.0
    assert float(data_dmg["new_balance"]) == qty_before + 3.0

    # 3. Excessive negative adjustment must be rejected
    adj_excessive = {
        "inventory_item_id": oil_item["id"],
        "adjustment_type": "negative",
        "quantity": "99999.000",
        "unit": "litre",
        "reason": "Accidental high entry",
    }
    res_exc = client.post("/api/inventory/adjustments", json=adj_excessive, headers=admin_hdr)
    assert res_exc.status_code == 400
    assert "negative stock" in res_exc.json()["detail"].lower()

    # 4. Salesman & Production blocked from adjustments
    salesman_hdr = auth_header("salesman.a@foodflow.local")
    production_hdr = auth_header("production@foodflow.local")
    assert client.post("/api/inventory/adjustments", json=adj_pos, headers=salesman_hdr).status_code == 403
    assert client.post("/api/inventory/adjustments", json=adj_pos, headers=production_hdr).status_code == 403

# ============================================================
# 5. INVENTORY VALUATION & LOW STOCK ALERTS
# ============================================================
def test_inventory_valuation_and_low_stock_endpoints():
    owner_hdr = auth_header("owner@foodflow.local")

    # Valuation
    val_res = client.get("/api/inventory/valuation", headers=owner_hdr)
    assert val_res.status_code == 200
    val_data = val_res.json()
    assert float(val_data["total_valuation"]) > 0
    assert float(val_data["raw_materials_valuation"]) > 0
    assert len(val_data["items"]) >= 6

    # Low stock alerts
    low_res = client.get("/api/inventory/low-stock", headers=owner_hdr)
    assert low_res.status_code == 200
    assert isinstance(low_res.json(), list)
