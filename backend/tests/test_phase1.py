import pytest
from decimal import Decimal
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

DEMO_ACCOUNTS = [
    ("owner@foodflow.local", "Foodflow@123", "owner"),
    ("admin@foodflow.local", "Foodflow@123", "admin"),
    ("salesman.a@foodflow.local", "Foodflow@123", "salesman"),
    ("salesman.b@foodflow.local", "Foodflow@123", "salesman"),
    ("production@foodflow.local", "Foodflow@123", "production"),
    ("accountant@foodflow.local", "Foodflow@123", "accountant"),
]

def get_token(email: str, password: str = "Foodflow@123") -> str:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, f"Login failed for {email}: {res.text}"
    return res.json()["access_token"]

def auth_header(email: str) -> dict:
    return {"Authorization": f"Bearer {get_token(email)}"}

# ============================================================
# 1. SYSTEM HEALTH & AUTHENTICATION
# ============================================================
def test_health():
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["service"] == "foodflow-erp"
    assert data["database"] == "postgresql"

@pytest.mark.parametrize("email,password,expected_role", DEMO_ACCOUNTS)
def test_login_demo_accounts(email, password, expected_role):
    token = get_token(email, password)
    assert token is not None
    assert len(token) > 20

    res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    data = res.json()
    assert data["email"] == email
    assert data["role"] == expected_role

def test_login_invalid_password():
    res = client.post("/api/auth/login", json={"email": "owner@foodflow.local", "password": "WrongPassword"})
    assert res.status_code == 401
    assert "Incorrect email or password" in res.json()["detail"]

def test_login_invalid_user():
    res = client.post("/api/auth/login", json={"email": "unknown@foodflow.local", "password": "Foodflow@123"})
    assert res.status_code == 401

def test_unauthorized_access():
    res = client.get("/api/auth/me")
    assert res.status_code == 401
    res = client.get("/api/products")
    assert res.status_code == 401
    res = client.get("/api/customers")
    assert res.status_code == 401

# ============================================================
# 2. PRODUCT MASTER CRUD & RBAC
# ============================================================
def test_products_list_all_roles():
    for email, _, _ in DEMO_ACCOUNTS:
        res = client.get("/api/products", headers=auth_header(email))
        assert res.status_code == 200
        products = res.json()
        assert len(products) >= 1
        murukku = next((p for p in products if p["sku"] == "MUR-200"), None)
        assert murukku is not None
        assert murukku["name"] == "Murukku 200 g"
        assert float(murukku["selling_price"]) == 50.0

def test_product_crud_and_duplicate_prevention():
    admin_hdr = auth_header("admin@foodflow.local")

    # 1. Create Product
    new_prod = {
        "sku": "THATTI-150",
        "name": "Thattai 150 g",
        "pack_size_g": 150,
        "selling_price": "45.00",
        "gst_rate": "5.00",
        "hsn_code": "190590",
        "description": "Crispy savory rice cracker with chana dal.",
        "category": "Traditional Snacks",
        "unit": "Packet",
        "is_active": True
    }
    # Clean up if existed from previous run
    res = client.post("/api/products", json=new_prod, headers=admin_hdr)
    if res.status_code == 400: # Already exists
        pass
    else:
        assert res.status_code == 201
        data = res.json()
        assert data["sku"] == "THATTI-150"
        assert float(data["selling_price"]) == 45.0

    # 2. Duplicate SKU rejected
    res_dup = client.post("/api/products", json=new_prod, headers=admin_hdr)
    assert res_dup.status_code == 400
    assert "already exists" in res_dup.json()["detail"].lower()

    # 3. Read single
    all_prods = client.get("/api/products", headers=admin_hdr).json()
    created = next(p for p in all_prods if p["sku"] == "THATTI-150")
    res_single = client.get(f"/api/products/{created['id']}", headers=admin_hdr)
    assert res_single.status_code == 200
    assert res_single.json()["name"] == "Thattai 150 g"

    # 4. Update
    res_upd = client.put(f"/api/products/{created['id']}", json={"selling_price": "48.00"}, headers=admin_hdr)
    assert res_upd.status_code == 200
    assert float(res_upd.json()["selling_price"]) == 48.0

    # 5. Toggle Status
    res_toggle = client.patch(f"/api/products/{created['id']}/status?is_active=false", headers=admin_hdr)
    assert res_toggle.status_code == 200
    assert res_toggle.json()["is_active"] is False

    # Reset status back to true
    client.patch(f"/api/products/{created['id']}/status?is_active=true", headers=admin_hdr)

def test_product_write_rbac_blocks_salesman_and_production():
    salesman_hdr = auth_header("salesman.a@foodflow.local")
    production_hdr = auth_header("production@foodflow.local")
    accountant_hdr = auth_header("accountant@foodflow.local")

    payload = {
        "sku": "UNAUTH-SKU",
        "name": "Unauthorized Snack",
        "pack_size_g": 100,
        "selling_price": "20.00",
        "gst_rate": "5.00"
    }

    # Salesman cannot create product
    assert client.post("/api/products", json=payload, headers=salesman_hdr).status_code == 403
    # Production cannot create product
    assert client.post("/api/products", json=payload, headers=production_hdr).status_code == 403
    # Accountant cannot create product
    assert client.post("/api/products", json=payload, headers=accountant_hdr).status_code == 403

# ============================================================
# 3. CUSTOMER MASTER CRUD & RBAC
# ============================================================
def test_customers_rbac():
    # Production cannot view customers
    assert client.get("/api/customers", headers=auth_header("production@foodflow.local")).status_code == 403

    # Owner, Admin, Salesman, Accountant can view
    for role_email in ["owner@foodflow.local", "admin@foodflow.local", "salesman.a@foodflow.local", "accountant@foodflow.local"]:
        res = client.get("/api/customers", headers=auth_header(role_email))
        assert res.status_code == 200
        codes = [c["code"] for c in res.json()]
        assert "RET-A" in codes
        assert "DIST-B" in codes

def test_customer_crud_and_duplicate():
    admin_hdr = auth_header("admin@foodflow.local")

    new_cust = {
        "code": "RET-TEST-C",
        "name": "Retailer C Madurai",
        "customer_type": "retailer",
        "state": "Tamil Nadu",
        "state_code": "33",
        "gstin": "33CCCCC0000C1Z5",
        "address": "88 West Masi St, Madurai",
        "contact_person": "P. Sundaram",
        "phone": "+91 94431 33003",
        "email": "sundaram@retailerc.com",
        "city": "Madurai"
    }
    res = client.post("/api/customers", json=new_cust, headers=admin_hdr)
    if res.status_code != 400:
        assert res.status_code == 201
        data = res.json()
        assert data["code"] == "RET-TEST-C"
        assert data["city"] == "Madurai"

    # Duplicate code rejection
    res_dup = client.post("/api/customers", json=new_cust, headers=admin_hdr)
    assert res_dup.status_code == 400
    assert "already exists" in res_dup.json()["detail"].lower()

# ============================================================
# 4. INVENTORY MANAGEMENT & LEDGER TRACEABILITY
# ============================================================
def test_inventory_rbac():
    # Salesman cannot access inventory items, balances, or ledger
    salesman_hdr = auth_header("salesman.a@foodflow.local")
    assert client.get("/api/inventory/items", headers=salesman_hdr).status_code == 403
    assert client.get("/api/inventory/balances", headers=salesman_hdr).status_code == 403

    # Production, Admin, Owner, Accountant can access inventory
    for role_email in ["owner@foodflow.local", "admin@foodflow.local", "production@foodflow.local", "accountant@foodflow.local"]:
        res = client.get("/api/inventory/items", headers=auth_header(role_email))
        assert res.status_code == 200
        items = res.json()
        assert len(items) >= 6

def test_inventory_creation_creates_stock_ledger_and_balance():
    admin_hdr = auth_header("admin@foodflow.local")

    item_payload = {
        "code": "CARDAMOM",
        "name": "Green Cardamom Elaichi",
        "category": "raw_material",
        "base_unit": "kg",
        "reorder_level": "2.000",
        "opening_quantity": "15.000",
        "opening_unit_cost": "1800.0000",
        "is_active": True
    }
    res = client.post("/api/inventory/items", json=item_payload, headers=admin_hdr)
    if res.status_code != 400:
        assert res.status_code == 201
        created = res.json()
        assert created["code"] == "CARDAMOM"
        assert float(created["quantity"]) == 15.0

        # Verify that StockBalance was created with 15.000
        res_bal = client.get("/api/inventory/balances", headers=admin_hdr)
        assert res_bal.status_code == 200
        cardamom_bal = next((b for b in res_bal.json() if b["inventory_item_code"] == "CARDAMOM"), None)
        assert cardamom_bal is not None
        assert float(cardamom_bal["quantity"]) == 15.0

        # Verify that an opening StockLedger entry was recorded
        res_ledger = client.get(f"/api/inventory/ledger?inventory_item_id={created['id']}", headers=admin_hdr)
        assert res_ledger.status_code == 200
        entries = res_ledger.json()
        assert len(entries) >= 1
        entry = entries[0]
        assert entry["movement_type"] == "receipt"
        assert entry["source_type"] == "opening_balance"
        assert float(entry["quantity_delta"]) == 15.0

# ============================================================
# 5. BILL OF MATERIALS (BOM) CRUD & RBAC
# ============================================================
def test_boms_rbac():
    # Salesman is blocked
    assert client.get("/api/bom", headers=auth_header("salesman.a@foodflow.local")).status_code == 403

    # Owner, Admin, Production, Accountant can view
    for role_email in ["owner@foodflow.local", "admin@foodflow.local", "production@foodflow.local", "accountant@foodflow.local"]:
        res = client.get("/api/bom", headers=auth_header(role_email))
        assert res.status_code == 200
        boms = res.json()
        assert len(boms) >= 1
        murukku_bom = next(b for b in boms if b["product_sku"] == "MUR-200")
        assert murukku_bom["batch_yield_packets"] == 200
        assert len(murukku_bom["items"]) == 5

def test_bom_create_and_validation():
    admin_hdr = auth_header("admin@foodflow.local")

    # Get Thattai product and raw material items
    prods = client.get("/api/products", headers=admin_hdr).json()
    thattai = next((p for p in prods if p["sku"] == "THATTI-150"), None)
    inv_items = client.get("/api/inventory/items", headers=admin_hdr).json()
    flour = next(i for i in inv_items if i["code"] == "FLOUR")
    oil = next(i for i in inv_items if i["code"] == "OIL")

    if thattai:
        bom_payload = {
            "product_id": thattai["id"],
            "version": 1,
            "batch_yield_packets": 150,
            "items": [
                {"inventory_item_id": flour["id"], "quantity": "30.0000", "unit": "kg"},
                {"inventory_item_id": oil["id"], "quantity": "8.0000", "unit": "litre"},
            ]
        }
        res = client.post("/api/bom", json=bom_payload, headers=admin_hdr)
        if res.status_code != 400: # If not already created
            assert res.status_code == 201
            bom_data = res.json()
            assert bom_data["product_id"] == thattai["id"]
            assert bom_data["batch_yield_packets"] == 150
            assert len(bom_data["items"]) == 2

            # Read by ID
            res_get = client.get(f"/api/bom/{bom_data['id']}", headers=admin_hdr)
            assert res_get.status_code == 200
            assert res_get.json()["id"] == bom_data["id"]

# ============================================================
# 6. DASHBOARD METRICS & AUDIT LOGS
# ============================================================
def test_dashboard_summary():
    owner_hdr = auth_header("owner@foodflow.local")
    res = client.get("/api/dashboard/summary", headers=owner_hdr)
    assert res.status_code == 200
    data = res.json()
    assert data["total_products"] >= 1
    assert data["total_customers"] >= 2
    assert data["total_inventory_items"] >= 6
    assert data["total_boms"] >= 1
    assert float(data["total_stock_value"]) > 0

def test_audit_logs_rbac_and_recording():
    # Verify audit logs are recorded and accessible to Admin/Owner/Accountant
    admin_hdr = auth_header("admin@foodflow.local")
    res = client.get("/api/audit-logs", headers=admin_hdr)
    assert res.status_code == 200
    logs = res.json()
    assert len(logs) >= 1

    # Verify salesman cannot read audit logs
    salesman_hdr = auth_header("salesman.a@foodflow.local")
    assert client.get("/api/audit-logs", headers=salesman_hdr).status_code == 403

    # Verify production cannot read audit logs
    production_hdr = auth_header("production@foodflow.local")
    assert client.get("/api/audit-logs", headers=production_hdr).status_code == 403
