"""Phase 4 Test Suite: Sales Orders, GST Invoicing, Dispatch & Customer Receivables."""

import pytest
from datetime import datetime, timezone
from decimal import Decimal
from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal
from app.models import Product, Customer, InventoryItem, StockBalance, StockLedger, User, Role
from app.security import hash_password

client = TestClient(app)

_token_cache = {}

def get_token(email: str, password: str = "Foodflow@123") -> str:
    if email in _token_cache:
        return _token_cache[email]
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, f"Login failed for {email}: {res.text}"
    token = res.json()["access_token"]
    _token_cache[email] = token
    return token

def auth_header(email: str) -> dict:
    return {"Authorization": f"Bearer {get_token(email)}"}


@pytest.fixture(autouse=True, scope="module")
def ensure_benchmark_baseline():
    """Sets up deterministic inventory and customer state for Phase 4 tests."""
    db = SessionLocal()
    try:
        # 1. Ensure MUR-200 Product exists
        prod = db.query(Product).filter(Product.sku == "MUR-200").first()
        if not prod:
            prod = Product(
                sku="MUR-200",
                name="Murukku 200g Pouch",
                pack_size_g=200,
                selling_price=Decimal("50.00"),
                gst_rate=Decimal("5.00"),
                hsn_code="1905",
                category="Traditional Snacks",
                unit="Packet",
                is_active=True
            )
            db.add(prod)
            db.flush()

        # 2. Ensure Finished Goods Inventory Item exists (MUR-200-FG)
        fg_item = db.query(InventoryItem).filter(InventoryItem.code == "MUR-200-FG").first()
        if not fg_item:
            fg_item = InventoryItem(
                code="MUR-200-FG",
                name="Murukku 200g Finished Goods",
                category="finished_goods",
                base_unit="Packet",
                opening_quantity=Decimal("50.000"),
                opening_unit_cost=Decimal("23.00"),
                reorder_level=Decimal("50.000"),
                is_active=True
            )
            db.add(fg_item)
            db.flush()

        # 3. Ensure starting balance is exactly 238 packets (50 opening + 188 Phase 3 production)
        bal = db.query(StockBalance).filter(StockBalance.inventory_item_id == fg_item.id).first()
        if not bal:
            bal = StockBalance(
                inventory_item_id=fg_item.id,
                quantity=Decimal("238.000"),
                avg_cost=Decimal("23.00")
            )
            db.add(bal)
        else:
            bal.quantity = Decimal("238.000")
            bal.avg_cost = Decimal("23.00")

        # 4. Ensure Retailer A (Tamil Nadu - 33) and Distributor B (Karnataka - 29) exist
        ret_a = db.query(Customer).filter(Customer.code == "RET-A").first()
        if not ret_a:
            ret_a = Customer(
                code="RET-A",
                name="Retailer A Supermarket",
                customer_type="retailer",
                state="Tamil Nadu",
                state_code="33",
                gstin="33AAAAA0000A1Z5",
                address="12 Cross Cut Rd, Coimbatore",
                billing_address="12 Cross Cut Rd, Coimbatore, Tamil Nadu - 641012",
                shipping_address="12 Cross Cut Rd, Coimbatore, Tamil Nadu - 641012",
                is_active=True
            )
            db.add(ret_a)

        dist_b = db.query(Customer).filter(Customer.code == "DIST-B").first()
        if not dist_b:
            dist_b = Customer(
                code="DIST-B",
                name="Distributor B Wholesale",
                customer_type="distributor",
                state="Karnataka",
                state_code="29",
                gstin="29BBBBB0000B1Z5",
                address="45 BVK Iyengar Rd, Bangalore",
                billing_address="45 BVK Iyengar Rd, Bangalore, Karnataka - 560053",
                shipping_address="45 BVK Iyengar Rd, Bangalore, Karnataka - 560053",
                is_active=True
            )
            db.add(dist_b)

        db.commit()
    finally:
        db.close()


# ============================================================
# 1. BENCHMARK SCENARIO: ORDER A (INTRA-STATE) & DISPATCH
# ============================================================

def test_order_a_intra_state_gst_and_dispatch():
    salesman_hdr = auth_header("salesman.a@foodflow.local")
    admin_hdr = auth_header("admin@foodflow.local")

    # Fetch customer RET-A and product MUR-200
    db = SessionLocal()
    ret_a = db.query(Customer).filter(Customer.code == "RET-A").first()
    prod = db.query(Product).filter(Product.sku == "MUR-200").first()
    fg_item = db.query(InventoryItem).filter(InventoryItem.code == "MUR-200-FG").first()
    bal_before = db.query(StockBalance).filter(StockBalance.inventory_item_id == fg_item.id).first()
    qty_before = Decimal(str(bal_before.quantity))
    assert qty_before == Decimal("238.000")
    db.close()

    # Step 1: Salesman creates Order A: 150 pkts @ ₹50
    order_payload = {
        "customer_id": ret_a.id,
        "payment_terms": "Net 30",
        "notes": "Weekly retail stock replenishment",
        "items": [
            {
                "product_id": prod.id,
                "ordered_quantity": 150,
                "unit_selling_price": "50.00",
                "discount_percent": "0.00"
            }
        ]
    }
    create_res = client.post("/api/sales/orders", json=order_payload, headers=salesman_hdr)
    assert create_res.status_code == 201, create_res.text
    order = create_res.json()
    order_id = order["id"]

    # Verify Tax Calculations:
    # 150 * 50 = ₹7,500.00
    # Intra-state Tamil Nadu: CGST 2.5% = ₹187.50, SGST 2.5% = ₹187.50, IGST = ₹0.00
    # Grand Total = ₹7,875.00
    assert order["status"] == "draft"
    assert Decimal(str(order["taxable_amount"])) == Decimal("7500.00")
    assert Decimal(str(order["cgst_amount"])) == Decimal("187.50")
    assert Decimal(str(order["sgst_amount"])) == Decimal("187.50")
    assert Decimal(str(order["igst_amount"])) == Decimal("0.00")
    assert Decimal(str(order["grand_total"])) == Decimal("7875.00")

    # Step 2: Salesman submits order
    submit_res = client.post(f"/api/sales/orders/{order_id}/submit", headers=salesman_hdr)
    assert submit_res.status_code == 200
    assert submit_res.json()["status"] == "submitted"

    # Step 3: Admin reviews stock availability without stock deduction
    stock_check_res = client.get(f"/api/sales/orders/{order_id}/stock-check", headers=admin_hdr)
    assert stock_check_res.status_code == 200
    sc = stock_check_res.json()
    assert sc["has_shortage"] is False
    assert sc["items"][0]["available_quantity"] >= 150

    # Step 4: Admin approves order
    approve_res = client.post(f"/api/sales/orders/{order_id}/approve", json={"notes": "Credit check passed"}, headers=admin_hdr)
    assert approve_res.status_code == 200
    assert approve_res.json()["status"] == "approved"

    # Verify inventory was NOT yet deducted on approval
    db = SessionLocal()
    bal_after_approve = db.query(StockBalance).filter(StockBalance.inventory_item_id == fg_item.id).first()
    assert Decimal(str(bal_after_approve.quantity)) == Decimal("238.000")
    db.close()

    # Step 5: Admin generates GST Tax Invoice
    inv_res = client.post(f"/api/sales/orders/{order_id}/invoice", headers=admin_hdr)
    assert inv_res.status_code == 201
    invoice = inv_res.json()
    assert invoice["invoice_number"].startswith("INV-")
    assert Decimal(str(invoice["taxable_amount"])) == Decimal("7500.00")
    assert Decimal(str(invoice["cgst_amount"])) == Decimal("187.50")
    assert Decimal(str(invoice["sgst_amount"])) == Decimal("187.50")
    assert Decimal(str(invoice["grand_total"])) == Decimal("7875.00")
    assert "Seven Thousand Eight Hundred and Seventy Five" in invoice["amount_in_words"]

    # Verify PDF download endpoint works
    pdf_res = client.get(f"/api/sales/invoices/{invoice['id']}/pdf", headers=admin_hdr)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert len(pdf_res.content) > 1000

    # Step 6: Dispatch 150 pkts
    dispatch_payload = {
        "vehicle_number": "TN-38-BZ-4412",
        "transporter_name": "FastTrack Logistics",
        "delivery_reference": "LR-9921",
        "notes": "Priority morning delivery",
        "items": [
            {"product_id": prod.id, "quantity": 150}
        ]
    }
    dsp_res = client.post(f"/api/sales/orders/{order_id}/dispatch", json=dispatch_payload, headers=admin_hdr)
    assert dsp_res.status_code == 201
    dispatch = dsp_res.json()
    assert dispatch["status"] in ["confirmed", "dispatched"]
    assert dispatch["dispatch_number"].startswith("DSP-")

    # Step 7: Verify Stock dropped from 238 to 88 pkts
    db = SessionLocal()
    bal_after_dsp = db.query(StockBalance).filter(StockBalance.inventory_item_id == fg_item.id).first()
    assert Decimal(str(bal_after_dsp.quantity)) == Decimal("88.000")

    # Verify StockLedger has OUT entry
    ledger_entry = db.query(StockLedger).filter(
        StockLedger.source_type == "sales_dispatch",
        StockLedger.inventory_item_id == fg_item.id
    ).order_by(StockLedger.id.desc()).first()
    assert ledger_entry is not None
    assert Decimal(str(ledger_entry.quantity_delta)) == Decimal("-150.000")
    assert ledger_entry.notes == dispatch["dispatch_number"]
    db.close()

    # Step 8: Verify CustomerReceivable created
    rec_res = client.get(f"/api/sales/receivables?customer_id={ret_a.id}", headers=admin_hdr)
    assert rec_res.status_code == 200
    recs = rec_res.json()
    assert len(recs) >= 1
    target_rec = next(r for r in recs if r["sales_invoice_id"] == invoice["id"])
    assert Decimal(str(target_rec["outstanding_amount"])) == Decimal("7875.00")
    assert target_rec["payment_status"] == "unpaid"


# ============================================================
# 2. BENCHMARK SCENARIO: ORDER B (INTER-STATE, SHORTAGE & PARTIAL)
# ============================================================

def test_order_b_inter_state_shortage_and_partial_dispatch():
    salesman_hdr = auth_header("salesman.b@foodflow.local")
    admin_hdr = auth_header("admin@foodflow.local")

    db = SessionLocal()
    dist_b = db.query(Customer).filter(Customer.code == "DIST-B").first()
    prod = db.query(Product).filter(Product.sku == "MUR-200").first()
    fg_item = db.query(InventoryItem).filter(InventoryItem.code == "MUR-200-FG").first()
    bal = db.query(StockBalance).filter(StockBalance.inventory_item_id == fg_item.id).first()
    available_stock = Decimal(str(bal.quantity))
    assert available_stock == Decimal("88.000")
    db.close()

    # Step 1: Salesman creates Order B: 120 pkts @ ₹50 to Karnataka (State Code 29)
    order_payload = {
        "customer_id": dist_b.id,
        "payment_terms": "Net 15",
        "notes": "Bangalore distributor restocking order",
        "items": [
            {
                "product_id": prod.id,
                "ordered_quantity": 120,
                "unit_selling_price": "50.00"
            }
        ]
    }
    create_res = client.post("/api/sales/orders", json=order_payload, headers=salesman_hdr)
    assert create_res.status_code == 201
    order = create_res.json()
    order_id = order["id"]

    # Verify Inter-state IGST:
    # 120 * ₹50 = ₹6,000.00
    # IGST 5% = ₹300.00, CGST = ₹0.00, SGST = ₹0.00
    # Grand Total = ₹6,300.00
    assert Decimal(str(order["taxable_amount"])) == Decimal("6000.00")
    assert Decimal(str(order["cgst_amount"])) == Decimal("0.00")
    assert Decimal(str(order["sgst_amount"])) == Decimal("0.00")
    assert Decimal(str(order["igst_amount"])) == Decimal("300.00")
    assert Decimal(str(order["grand_total"])) == Decimal("6300.00")

    # Step 2: Submit and Approve
    client.post(f"/api/sales/orders/{order_id}/submit", headers=salesman_hdr)
    approve_res = client.post(f"/api/sales/orders/{order_id}/approve", headers=admin_hdr)
    assert approve_res.status_code == 200

    # Step 3: Check stock shortage
    # Needed: 120, Available: 88 -> Shortage: 32
    check_res = client.get(f"/api/sales/orders/{order_id}/stock-check", headers=admin_hdr)
    assert check_res.status_code == 200
    sc = check_res.json()
    assert sc["has_shortage"] is True
    assert sc["items"][0]["available_quantity"] == 88.0
    assert sc["items"][0]["shortage"] == 32.0

    # Step 4: Attempting to dispatch 120 pkts MUST BE REJECTED
    over_dispatch_payload = {
        "vehicle_number": "KA-01-MJ-8819",
        "transporter_name": "InterState Cargo",
        "items": [
            {"product_id": prod.id, "quantity": 120}
        ]
    }
    fail_dsp = client.post(f"/api/sales/orders/{order_id}/dispatch", json=over_dispatch_payload, headers=admin_hdr)
    assert fail_dsp.status_code == 400
    err_msg = fail_dsp.json()["detail"]
    assert "Insufficient inventory" in err_msg
    assert "Shortage: 32" in err_msg

    # Step 5: Partial dispatch of 88 pkts succeeds
    partial_dispatch_payload = {
        "vehicle_number": "KA-01-MJ-8819",
        "transporter_name": "InterState Cargo",
        "items": [
            {"product_id": prod.id, "quantity": 88}
        ]
    }
    ok_dsp = client.post(f"/api/sales/orders/{order_id}/dispatch", json=partial_dispatch_payload, headers=admin_hdr)
    assert ok_dsp.status_code == 201
    dsp_data = ok_dsp.json()
    assert dsp_data["status"] in ["confirmed", "dispatched"]

    # Order status should now be partially_dispatched
    order_res = client.get(f"/api/sales/orders/{order_id}", headers=admin_hdr)
    assert order_res.status_code == 200
    assert order_res.json()["status"] == "partially_dispatched"
    assert Decimal(str(order_res.json()["items"][0]["dispatched_quantity"])) == Decimal("88.000")

    # Inventory balance is now exactly 0
    db = SessionLocal()
    bal_after = db.query(StockBalance).filter(StockBalance.inventory_item_id == fg_item.id).first()
    assert Decimal(str(bal_after.quantity)) == Decimal("0.000")
    db.close()


# ============================================================
# 3. RBAC PERMISSIONS & ACCESS CONTROL
# ============================================================

def test_sales_rbac_permissions():
    salesman_hdr = auth_header("salesman.a@foodflow.local")
    accountant_hdr = auth_header("accountant@foodflow.local")
    admin_hdr = auth_header("admin@foodflow.local")

    # 1. Salesman CANNOT approve or reject orders
    assert client.post("/api/sales/orders/1/approve", json={}, headers=salesman_hdr).status_code == 403
    assert client.post("/api/sales/orders/1/reject", json={"reason": "test"}, headers=salesman_hdr).status_code == 403

    # 2. Salesman CANNOT generate GST tax invoices
    assert client.post("/api/sales/orders/1/invoice", headers=salesman_hdr).status_code == 403

    # 3. Salesman CANNOT dispatch goods
    assert client.post("/api/sales/orders/1/dispatch", json={"items": []}, headers=salesman_hdr).status_code == 403

    # 4. Accountant can view invoices and receivables
    assert client.get("/api/sales/invoices", headers=accountant_hdr).status_code == 200
    assert client.get("/api/sales/receivables", headers=accountant_hdr).status_code == 200

    # 5. Accountant CANNOT approve orders or create dispatches
    assert client.post("/api/sales/orders/1/approve", json={}, headers=accountant_hdr).status_code == 403
    assert client.post("/api/sales/orders/1/dispatch", json={"items": []}, headers=accountant_hdr).status_code == 403


# ============================================================
# 4. CUSTOMER PAYMENT COLLECTIONS
# ============================================================

def test_customer_payment_collections():
    admin_hdr = auth_header("admin@foodflow.local")
    accountant_hdr = auth_header("accountant@foodflow.local")

    recs_res = client.get("/api/sales/receivables", headers=accountant_hdr)
    assert recs_res.status_code == 200
    recs = recs_res.json()
    assert len(recs) > 0
    rec = recs[0]
    rec_id = rec["id"]
    outstanding = Decimal(str(rec["outstanding_amount"]))
    assert outstanding > 0

    # 1. Record partial payment of ₹2,000
    pay_res = client.post(
        f"/api/sales/receivables/{rec_id}/pay",
        json={"amount": "2000.00", "payment_mode": "NEFT", "reference_note": "UTR123456789"},
        headers=accountant_hdr
    )
    assert pay_res.status_code == 200
    updated = pay_res.json()
    assert updated["payment_status"] in ["partial", "partially_paid"]
    assert Decimal(str(updated["paid_amount"])) == Decimal("2000.00")
    assert Decimal(str(updated["outstanding_amount"])) == outstanding - Decimal("2000.00")

    # 2. Prevent overpayment
    excess = outstanding + Decimal("1000.00")
    fail_pay = client.post(
        f"/api/sales/receivables/{rec_id}/pay",
        json={"amount": str(excess)},
        headers=accountant_hdr
    )
    assert fail_pay.status_code == 400
    assert "exceeds outstanding" in fail_pay.json()["detail"].lower()


# ============================================================
# 5. SALES DASHBOARD METRICS
# ============================================================

def test_sales_dashboard_metrics():
    admin_hdr = auth_header("admin@foodflow.local")
    dash_res = client.get("/api/sales/dashboard", headers=admin_hdr)
    assert dash_res.status_code == 200
    data = dash_res.json()

    assert "total_sales_revenue" in data
    assert "order_counts" in data
    assert "tax_breakdown" in data
    assert "top_selling_products" in data
    assert data["order_counts"]["total"] >= 2
    assert data["tax_breakdown"]["intra_state_gst"] > 0
