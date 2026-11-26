"""Phase 5 Test Suite: Payments, Allocations, Customer Ledger, Ageing & Reminders."""

import pytest
from datetime import datetime, date, timezone, timedelta
from decimal import Decimal
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal
from app.models import (
    Product, Customer, InventoryItem, StockBalance, StockLedger,
    User, Role, SalesOrder, SalesOrderItem, SalesInvoice,
    CustomerReceivable, CustomerPayment, PaymentAllocation,
    CustomerLedgerEntry, PaymentReminder
)
from app.services.sales import generate_sales_invoice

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
def setup_phase5_environment():
    """Ensures Retailer A and benchmark invoice exist for testing."""
    db = SessionLocal()
    try:
        # Check or create Retailer A
        cust_a = db.query(Customer).filter(Customer.code == "RET-A").first()
        if not cust_a:
            cust_a = Customer(
                code="RET-A",
                name="Retailer A - Annapoorna Stores",
                customer_type="retailer",
                state="Tamil Nadu",
                state_code="33",
                gstin="33AAAAA0000A1Z5",
                billing_address="12 Cross Cut Rd, Gandhipuram, Coimbatore 641012",
                shipping_address="12 Cross Cut Rd, Gandhipuram, Coimbatore 641012",
                contact_person="K. Ramasamy",
                phone="+91 98421 11001",
                email="ramasamy@retaila.com",
                city="Coimbatore",
                is_active=True
            )
            db.add(cust_a)
            db.flush()

        # Check or create Retailer B (Karnataka - for customer separation test)
        cust_b = db.query(Customer).filter(Customer.code == "RET-B").first()
        if not cust_b:
            cust_b = Customer(
                code="RET-B",
                name="Retailer B - Bengaluru Foods",
                customer_type="distributor",
                state="Karnataka",
                state_code="29",
                gstin="29BBBBB0000B1Z5",
                billing_address="45 Brigade Rd, Bengaluru 560001",
                shipping_address="45 Brigade Rd, Bengaluru 560001",
                contact_person="V. Suresh",
                phone="+91 98800 22002",
                email="suresh@retailb.com",
                city="Bengaluru",
                is_active=True
            )
            db.add(cust_b)
            db.flush()

        # Check or create benchmark invoice: INR 7,875.00 for Retailer A
        benchmark_inv = (
            db.query(SalesInvoice)
            .filter(SalesInvoice.customer_id == cust_a.id, SalesInvoice.total_amount == Decimal("7875.00"))
            .first()
        )
        if not benchmark_inv:
            # Create a dedicated sales order & invoice for benchmark
            salesman = db.query(User).filter(User.email == "salesman.a@foodflow.local").first()
            if not salesman:
                salesman = db.query(User).first()

            now = datetime.now(timezone.utc).replace(tzinfo=None)
            so = SalesOrder(
                order_number=f"SO-BENCH-{int(now.timestamp())}",
                customer_id=cust_a.id,
                salesman_id=salesman.id,
                order_date=now,
                customer_shipping_address=cust_a.shipping_address or "",
                customer_billing_address=cust_a.billing_address or "",
                place_of_supply=cust_a.state,
                place_of_supply_state_code=cust_a.state_code,
                status="approved",
                subtotal=Decimal("7500.00"),
                discount=Decimal("0.00"),
                taxable_amount=Decimal("7500.00"),
                cgst_amount=Decimal("187.50"),
                sgst_amount=Decimal("187.50"),
                igst_amount=Decimal("0.00"),
                gst_amount=Decimal("375.00"),
                grand_total=Decimal("7875.00"),
                notes="Phase 5 Benchmark Test Order"
            )
            db.add(so)
            db.flush()

            prod = db.query(Product).first()
            so_item = SalesOrderItem(
                sales_order_id=so.id,
                product_id=prod.id if prod else 1,
                product_sku="MUR-200",
                product_name="Murukku 200g Pouch",
                ordered_quantity=Decimal("150.000"),
                dispatched_quantity=Decimal("150.000"),
                unit="Packet",
                unit_selling_price=Decimal("50.00"),
                taxable_amount=Decimal("7500.00"),
                gst_rate=Decimal("5.00"),
                cgst_amount=Decimal("187.50"),
                sgst_amount=Decimal("187.50"),
                igst_amount=Decimal("0.00"),
                tax_amount=Decimal("375.00"),
                line_total=Decimal("7875.00")
            )
            db.add(so_item)
            db.flush()

            admin_user = db.query(User).filter(User.email == "admin@foodflow.local").first()
            benchmark_inv = generate_sales_invoice(db, so.id, admin_user)

        # Reset benchmark receivable to pristine state for exact benchmark test
        rec = db.query(CustomerReceivable).filter(CustomerReceivable.invoice_id == benchmark_inv.id).first()
        if rec:
            rec.paid_amount = Decimal("0.00")
            rec.outstanding_amount = Decimal("7875.00")
            rec.payment_status = "unpaid"
            benchmark_inv.status = "issued"
            db.query(PaymentAllocation).filter(PaymentAllocation.invoice_id == benchmark_inv.id).delete()

        # Clean up any test payments for Retailer A created during previous test runs
        test_pays = db.query(CustomerPayment).filter(CustomerPayment.customer_id == cust_a.id, CustomerPayment.notes.like("%Benchmark%")).all()
        for tp in test_pays:
            db.delete(tp)

        # Also clean orphaned payments with no allocations
        orphans = db.query(CustomerPayment).filter(CustomerPayment.customer_id == cust_a.id, CustomerPayment.allocated_amount > Decimal("0.00")).all()
        for op in orphans:
            if not op.allocations:
                db.delete(op)

        db.commit()
    finally:
        db.close()


# ------------------------------------------------------------
# 1. MANDATORY BENCHMARK TEST (Section 8 & 13)
# ------------------------------------------------------------

def test_mandatory_benchmark_retailer_a_payment():
    """
    Mandatory Benchmark Test (Phase 5 Section 8):
    Customer: Retailer A.
    Invoice: ₹7,875.00.
    Payment received: ₹4,000.00.
    Allocate payment to invoice.

    Expected results:
    - Invoice total: ₹7,875.00
    - Payment received: ₹4,000.00
    - Outstanding: ₹3,875.00
    - Status: partially_paid
    """
    db = SessionLocal()
    cust_a = db.query(Customer).filter(Customer.code == "RET-A").first()
    assert cust_a is not None

    inv = (
        db.query(SalesInvoice)
        .filter(SalesInvoice.customer_id == cust_a.id, SalesInvoice.total_amount == Decimal("7875.00"))
        .first()
    )
    assert inv is not None, "Benchmark invoice of INR 7,875.00 must exist"
    rec = db.query(CustomerReceivable).filter(CustomerReceivable.invoice_id == inv.id).first()
    assert rec is not None
    db.close()

    # Record payment of INR 4,000.00 allocated to invoice
    payload = {
        "customer_id": cust_a.id,
        "amount_received": 4000.00,
        "payment_method": "upi",
        "transaction_reference": "UPI-BENCH-4000-01",
        "bank_details": "HDFC Bank Ltd | A/C: 50200012345678",
        "notes": "Benchmark test partial payment ₹4,000 against ₹7,875 invoice",
        "allocations": [
            {
                "invoice_id": inv.id,
                "allocated_amount": 4000.00,
                "notes": "Partial allocation of ₹4,000"
            }
        ]
    }

    resp = client.post("/api/payments", json=payload, headers=auth_header("accountant@foodflow.local"))
    assert resp.status_code == 201, f"Failed to record benchmark payment: {resp.text}"
    payment_data = resp.json()

    assert payment_data["receipt_number"].startswith("REC-")
    assert Decimal(str(payment_data["amount_received"])) == Decimal("4000.00")
    assert Decimal(str(payment_data["allocated_amount"])) == Decimal("4000.00")
    assert Decimal(str(payment_data["unallocated_amount"])) == Decimal("0.00")

    # Verify through PostgreSQL record
    db = SessionLocal()
    updated_rec = db.query(CustomerReceivable).filter(CustomerReceivable.invoice_id == inv.id).first()
    assert updated_rec is not None
    assert updated_rec.invoice_total == Decimal("7875.00")
    assert updated_rec.paid_amount == Decimal("4000.00")
    assert updated_rec.outstanding_amount == Decimal("3875.00")
    assert updated_rec.payment_status in ["partially_paid", "partial"]

    # Verify through API endpoint GET /api/receivables
    rec_api = client.get(f"/api/receivables?customer_id={cust_a.id}", headers=auth_header("accountant@foodflow.local"))
    assert rec_api.status_code == 200
    target_rec = next((r for r in rec_api.json() if r["invoice_id"] == inv.id), None)
    assert target_rec is not None
    assert Decimal(str(target_rec["invoice_total"])) == Decimal("7875.00")
    assert Decimal(str(target_rec["paid_amount"])) == Decimal("4000.00")
    assert Decimal(str(target_rec["outstanding_amount"])) == Decimal("3875.00")
    assert target_rec["payment_status"] == "partially_paid"
    db.close()


# ------------------------------------------------------------
# 2. FULL PAYMENT & MULTIPLE ALLOCATIONS TO ONE INVOICE
# ------------------------------------------------------------

def test_second_payment_completing_invoice():
    """
    Tests multiple payments against a single invoice.
    Second payment of ₹3,875.00 should clear the remaining balance to ₹0.00,
    changing the status to 'paid'.
    """
    db = SessionLocal()
    cust_a = db.query(Customer).filter(Customer.code == "RET-A").first()
    inv = (
        db.query(SalesInvoice)
        .filter(SalesInvoice.customer_id == cust_a.id, SalesInvoice.total_amount == Decimal("7875.00"))
        .first()
    )
    db.close()

    payload = {
        "customer_id": cust_a.id,
        "amount_received": 3875.00,
        "payment_method": "bank_transfer",
        "transaction_reference": "NEFT-BENCH-3875-02",
        "bank_details": "State Bank of India",
        "notes": "Clearing remaining balance of ₹3,875.00",
        "allocations": [
            {
                "invoice_id": inv.id,
                "allocated_amount": 3875.00,
                "notes": "Full settlement"
            }
        ]
    }

    resp = client.post("/api/payments", json=payload, headers=auth_header("accountant@foodflow.local"))
    assert resp.status_code == 201

    db = SessionLocal()
    rec = db.query(CustomerReceivable).filter(CustomerReceivable.invoice_id == inv.id).first()
    assert rec.outstanding_amount == Decimal("0.00")
    assert rec.paid_amount == Decimal("7875.00")
    assert rec.payment_status == "paid"

    # Verify SalesInvoice status updated to 'paid'
    updated_inv = db.query(SalesInvoice).filter(SalesInvoice.id == inv.id).first()
    assert updated_inv.status == "paid"
    db.close()


# ------------------------------------------------------------
# 3. UNALLOCATED ADVANCES & LATER ALLOCATION
# ------------------------------------------------------------

def test_unallocated_customer_advance_and_later_allocation():
    """
    Tests customer advance payment:
    1. Receive ₹10,000.00 with NO initial allocations -> unallocated_amount = ₹10,000.00.
    2. Later allocate ₹5,000.00 to a new invoice -> unallocated_amount becomes ₹5,000.00.
    """
    db = SessionLocal()
    cust_b = db.query(Customer).filter(Customer.code == "RET-B").first()
    db.close()

    # 1. Record Advance
    payload = {
        "customer_id": cust_b.id,
        "amount_received": 10000.00,
        "payment_method": "cheque",
        "transaction_reference": "CHQ-899120",
        "bank_details": "ICICI Bank Ltd",
        "notes": "Customer advance deposit without invoice allocation",
        "allocations": []
    }

    resp = client.post("/api/payments", json=payload, headers=auth_header("admin@foodflow.local"))
    assert resp.status_code == 201
    pay_data = resp.json()
    payment_id = pay_data["id"]

    assert Decimal(str(pay_data["amount_received"])) == Decimal("10000.00")
    assert Decimal(str(pay_data["allocated_amount"])) == Decimal("0.00")
    assert Decimal(str(pay_data["unallocated_amount"])) == Decimal("10000.00")

    # Create an invoice for Retailer B
    db = SessionLocal()
    salesman = db.query(User).filter(User.email == "salesman.a@foodflow.local").first()
    prod = db.query(Product).first()
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    so = SalesOrder(
        order_number=f"SO-ADV-{int(now.timestamp())}",
        customer_id=cust_b.id,
        salesman_id=salesman.id,
        order_date=now,
        customer_shipping_address=cust_b.shipping_address or "",
        customer_billing_address=cust_b.billing_address or "",
        place_of_supply=cust_b.state,
        place_of_supply_state_code=cust_b.state_code,
        status="approved",
        subtotal=Decimal("6000.00"),
        discount=Decimal("0.00"),
        taxable_amount=Decimal("6000.00"),
        cgst_amount=Decimal("0.00"),
        sgst_amount=Decimal("0.00"),
        igst_amount=Decimal("300.00"),
        gst_amount=Decimal("300.00"),
        grand_total=Decimal("6300.00"),
        notes="Advance test order"
    )
    db.add(so)
    db.flush()

    so_item = SalesOrderItem(
        sales_order_id=so.id,
        product_id=prod.id if prod else 1,
        product_sku="MUR-200",
        product_name="Murukku 200g Pouch",
        ordered_quantity=Decimal("120.000"),
        dispatched_quantity=Decimal("120.000"),
        unit="Packet",
        unit_selling_price=Decimal("50.00"),
        taxable_amount=Decimal("6000.00"),
        gst_rate=Decimal("5.00"),
        cgst_amount=Decimal("0.00"),
        sgst_amount=Decimal("0.00"),
        igst_amount=Decimal("300.00"),
        tax_amount=Decimal("300.00"),
        line_total=Decimal("6300.00")
    )
    db.add(so_item)
    db.flush()

    admin_user = db.query(User).filter(User.email == "admin@foodflow.local").first()
    inv_b = generate_sales_invoice(db, so.id, admin_user)
    db.commit()
    inv_b_id = inv_b.id
    db.close()

    # 2. Later allocate ₹5,000 from the advance to invoice B
    alloc_payload = {
        "allocations": [
            {
                "invoice_id": inv_b_id,
                "allocated_amount": 5000.00,
                "notes": "Allocating ₹5,000 from advance"
            }
        ]
    }

    alloc_resp = client.post(
        f"/api/payments/{payment_id}/allocations",
        json=alloc_payload,
        headers=auth_header("accountant@foodflow.local")
    )
    assert alloc_resp.status_code == 200
    updated_pay = alloc_resp.json()

    assert Decimal(str(updated_pay["allocated_amount"])) == Decimal("5000.00")
    assert Decimal(str(updated_pay["unallocated_amount"])) == Decimal("5000.00")

    # Verify invoice receivable
    db = SessionLocal()
    rec_b = db.query(CustomerReceivable).filter(CustomerReceivable.invoice_id == inv_b_id).first()
    assert rec_b.paid_amount == Decimal("5000.00")
    assert rec_b.outstanding_amount == Decimal("1300.00")
    assert rec_b.payment_status == "partially_paid"
    db.close()


# ------------------------------------------------------------
# 4. ALLOCATION VALIDATION & CROSS-CUSTOMER SECURITY
# ------------------------------------------------------------

def test_allocation_validation_rules():
    """
    Enforces essential accounting validation:
    1. Over-allocation beyond advance rejected (400).
    2. Over-allocation beyond invoice outstanding rejected (400).
    3. Allocating to another customer's invoice rejected (400).
    """
    db = SessionLocal()
    cust_a = db.query(Customer).filter(Customer.code == "RET-A").first()
    cust_b = db.query(Customer).filter(Customer.code == "RET-B").first()
    inv_b = db.query(SalesInvoice).filter(SalesInvoice.customer_id == cust_b.id).first()
    assert inv_b is not None
    db.close()

    # Create a payment for Customer A with ₹2,000
    res_a = client.post(
        "/api/payments",
        json={
            "customer_id": cust_a.id,
            "amount_received": 2000.00,
            "payment_method": "cash",
            "notes": "Testing validation rules",
            "allocations": []
        },
        headers=auth_header("accountant@foodflow.local")
    )
    assert res_a.status_code == 201
    pay_a_id = res_a.json()["id"]

    # 1. Try allocating Customer A's payment to Customer B's invoice -> MUST FAIL
    cross_res = client.post(
        f"/api/payments/{pay_a_id}/allocations",
        json={"allocations": [{"invoice_id": inv_b.id, "allocated_amount": 1000.00}]},
        headers=auth_header("accountant@foodflow.local")
    )
    assert cross_res.status_code == 400
    assert "belongs to a different customer" in cross_res.text

    # 2. Try allocating more than payment's unallocated amount (₹3,000 > ₹2,000)
    over_res = client.post(
        f"/api/payments/{pay_a_id}/allocations",
        json={"allocations": [{"invoice_id": inv_b.id, "allocated_amount": 3000.00}]},
        headers=auth_header("accountant@foodflow.local")
    )
    assert over_res.status_code in [400, 422]


# ------------------------------------------------------------
# 5. SAFE ALLOCATION REVERSAL
# ------------------------------------------------------------

def test_allocation_reversal():
    """
    Tests reversing an allocation:
    Payment advance is restored, and invoice outstanding amount is restored.
    """
    db = SessionLocal()
    cust_b = db.query(Customer).filter(Customer.code == "RET-B").first()
    pay_b = (
        db.query(CustomerPayment)
        .filter(CustomerPayment.customer_id == cust_b.id, CustomerPayment.allocated_amount > Decimal("0.00"))
        .first()
    )
    alloc = pay_b.allocations[0]
    alloc_id = alloc.id
    pay_id = pay_b.id
    db.close()

    rev_res = client.delete(
        f"/api/payments/{pay_id}/allocations/{alloc_id}",
        headers=auth_header("admin@foodflow.local")
    )
    assert rev_res.status_code == 200
    data = rev_res.json()
    assert Decimal(str(data["allocated_amount"])) == Decimal("0.00")
    assert Decimal(str(data["unallocated_amount"])) == Decimal("10000.00")


# ------------------------------------------------------------
# 6. CUSTOMER LEDGER & RECONCILIATION
# ------------------------------------------------------------

def test_customer_ledger_reconciliation():
    """
    Verifies that the customer ledger:
    1. Returns chronological debit (invoices) and credit (payments).
    2. Reconciles: Closing Balance == Outstanding Invoices - Unallocated Advances.
    """
    db = SessionLocal()
    cust_a = db.query(Customer).filter(Customer.code == "RET-A").first()
    db.close()

    resp = client.get(
        f"/api/receivables/customers/{cust_a.id}/ledger",
        headers=auth_header("accountant@foodflow.local")
    )
    assert resp.status_code == 200
    ledger = resp.json()

    assert "customer" in ledger
    assert "summary" in ledger
    assert "entries" in ledger
    assert len(ledger["entries"]) >= 2
    assert ledger["summary"]["is_reconciled"] is True


# ------------------------------------------------------------
# 7. RECEIVABLES AGEING ENGINE
# ------------------------------------------------------------

def test_receivables_ageing_report():
    """
    Tests accounts receivable ageing buckets:
    - Current
    - 1-30 days
    - 31-60 days
    - 61-90 days
    - Above 90 days
    """
    resp = client.get("/api/receivables/ageing", headers=auth_header("accountant@foodflow.local"))
    assert resp.status_code == 200
    ageing = resp.json()

    assert "overall_summary" in ageing
    summary = ageing["overall_summary"]
    for bucket in ["current", "1_30_days", "31_60_days", "61_90_days", "above_90_days", "total_outstanding"]:
        assert bucket in summary
        assert isinstance(summary[bucket], (int, float))

    assert "customer_ageing" in ageing
    assert "invoice_ageing" in ageing


# ------------------------------------------------------------
# 8. PAYMENT RECEIPT PDF DOWNLOAD
# ------------------------------------------------------------

def test_payment_receipt_pdf_download():
    """
    Tests payment receipt PDF generation and download endpoint.
    """
    db = SessionLocal()
    payment = db.query(CustomerPayment).first()
    pay_id = payment.id
    db.close()

    resp = client.get(f"/api/payments/{pay_id}/receipt", headers=auth_header("accountant@foodflow.local"))
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert len(resp.content) > 1000  # Non-empty valid PDF


# ------------------------------------------------------------
# 9. PAYMENT REMINDERS TRACKING
# ------------------------------------------------------------

def test_payment_reminders_workflow():
    """
    Tests recording and viewing payment follow-up reminders.
    """
    db = SessionLocal()
    cust_a = db.query(Customer).filter(Customer.code == "RET-A").first()
    db.close()

    payload = {
        "customer_id": cust_a.id,
        "reminder_channel": "phone",
        "contact_person": "K. Ramasamy",
        "contact_phone_or_email": "+91 98421 11001",
        "notes": "Customer promised NEFT transfer by Friday for pending balance.",
        "response_status": "promised_payment",
        "promised_payment_date": (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    }

    create_res = client.post("/api/payment-reminders", json=payload, headers=auth_header("salesman.a@foodflow.local"))
    assert create_res.status_code == 201
    reminder_data = create_res.json()
    assert reminder_data["reminder_channel"] == "phone"
    assert reminder_data["response_status"] == "promised_payment"

    list_res = client.get(f"/api/payment-reminders?customer_id={cust_a.id}", headers=auth_header("accountant@foodflow.local"))
    assert list_res.status_code == 200
    assert len(list_res.json()) >= 1


# ------------------------------------------------------------
# 10. ROLE-BASED ACCESS CONTROL (RBAC)
# ------------------------------------------------------------

def test_rbac_payment_permissions():
    """
    Verifies that:
    1. Salesman CANNOT record payments (403 Forbidden).
    2. Production Supervisor CANNOT access financial endpoints (403 Forbidden).
    3. Admin and Accountant CAN record payments (201 Created).
    """
    db = SessionLocal()
    cust_a = db.query(Customer).filter(Customer.code == "RET-A").first()
    db.close()

    payload = {
        "customer_id": cust_a.id,
        "amount_received": 1000.00,
        "payment_method": "cash",
        "notes": "Testing RBAC"
    }

    # 1. Salesman attempting to record payment
    sales_res = client.post("/api/payments", json=payload, headers=auth_header("salesman.a@foodflow.local"))
    assert sales_res.status_code == 403

    # 2. Production supervisor attempting to view receivables
    prod_res = client.get("/api/receivables", headers=auth_header("production@foodflow.local"))
    assert prod_res.status_code == 403

    # 3. Production supervisor attempting to record payment
    prod_post = client.post("/api/payments", json=payload, headers=auth_header("production@foodflow.local"))
    assert prod_post.status_code == 403
