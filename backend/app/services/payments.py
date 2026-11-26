"""Phase 5: Payments, Allocations, Customer Ledger, Ageing & Reminders Engine."""

from datetime import datetime, date, timezone, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional
from fastapi import HTTPException
from sqlalchemy import func, or_, desc, asc
from sqlalchemy.orm import Session

from app.models import (
    User,
    Customer,
    SalesInvoice,
    CustomerReceivable,
    CustomerPayment,
    PaymentAllocation,
    CustomerLedgerEntry,
    PaymentReminder,
    AuditLog
)
from app.services.audit import record_audit
from app.services.gst import number_to_words_inr
from app.services.pdf_receipt import generate_receipt_pdf


# ------------------------------------------------------------
# 1. Receipt Number Generation
# ------------------------------------------------------------

def generate_receipt_number(db: Session, payment_date: datetime) -> str:
    """Generates unique sequential receipt number in format REC-YYYYMM-XXXX."""
    prefix = f"REC-{payment_date.strftime('%Y%m')}-"
    last_payment = (
        db.query(CustomerPayment)
        .filter(CustomerPayment.receipt_number.like(f"{prefix}%"))
        .order_by(desc(CustomerPayment.receipt_number))
        .first()
    )
    if last_payment:
        try:
            seq = int(last_payment.receipt_number.split("-")[-1]) + 1
        except Exception:
            seq = 1
    else:
        seq = 1
    return f"{prefix}{seq:04d}"


# ------------------------------------------------------------
# 2. Payment Recording
# ------------------------------------------------------------

def record_customer_payment_service(
    db: Session,
    payload: Dict[str, Any],
    current_user: User
) -> CustomerPayment:
    """
    Records a customer payment, performs optional atomic allocations,
    updates customer ledger, records audit log, and generates PDF receipt.
    """
    if current_user.role.name not in ["owner", "admin", "accountant"]:
        raise HTTPException(status_code=403, detail="Not authorized to record customer payments")

    customer_id = payload.get("customer_id")
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    if not customer.is_active:
        raise HTTPException(status_code=400, detail="Cannot record payment for an inactive customer")

    amount_received = Decimal(str(payload.get("amount_received", "0"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if amount_received <= Decimal("0.00"):
        raise HTTPException(status_code=400, detail="Payment amount received must be greater than zero")

    raw_date = payload.get("payment_date")
    if isinstance(raw_date, datetime):
        payment_date = raw_date
    elif isinstance(raw_date, str) and raw_date:
        try:
            payment_date = datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
        except Exception:
            payment_date = datetime.now(timezone.utc)
    else:
        payment_date = datetime.now(timezone.utc)

    # Ensure payment_date has no timezone tzinfo issues with naive timestamps in DB
    if payment_date.tzinfo is not None:
        payment_date = payment_date.astimezone(timezone.utc).replace(tzinfo=None)

    payment_method = str(payload.get("payment_method", "bank_transfer")).lower()
    valid_methods = ["cash", "upi", "bank_transfer", "cheque", "other"]
    if payment_method not in valid_methods:
        raise HTTPException(status_code=400, detail=f"Invalid payment method. Choose from: {', '.join(valid_methods)}")

    transaction_reference = str(payload.get("transaction_reference", "")).strip()
    bank_details = str(payload.get("bank_details", "")).strip()
    notes = str(payload.get("notes", "")).strip()
    receipt_no = generate_receipt_number(db, payment_date)

    payment = CustomerPayment(
        receipt_number=receipt_no,
        customer_id=customer.id,
        payment_date=payment_date,
        amount_received=amount_received,
        allocated_amount=Decimal("0.00"),
        unallocated_amount=amount_received,
        payment_method=payment_method,
        transaction_reference=transaction_reference,
        bank_details=bank_details,
        notes=notes,
        status="posted",
        pdf_path="",
        recorded_by=current_user.id
    )
    db.add(payment)
    db.flush()

    # Process initial allocations if provided
    initial_allocations = payload.get("allocations", [])
    total_alloc_requested = Decimal("0.00")
    for alloc_item in initial_allocations:
        inv_id = alloc_item.get("invoice_id")
        alloc_amt = Decimal(str(alloc_item.get("allocated_amount", "0"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if alloc_amt <= Decimal("0.00"):
            continue

        invoice = db.query(SalesInvoice).filter(SalesInvoice.id == inv_id).first()
        if not invoice:
            raise HTTPException(status_code=404, detail=f"Invoice #{inv_id} not found")
        if invoice.customer_id != customer.id:
            raise HTTPException(status_code=400, detail=f"Invoice #{invoice.invoice_number} does not belong to this customer")
        if invoice.status == "cancelled":
            raise HTTPException(status_code=400, detail=f"Invoice #{invoice.invoice_number} is cancelled")

        receivable = db.query(CustomerReceivable).filter(CustomerReceivable.invoice_id == inv_id).first()
        if not receivable:
            raise HTTPException(status_code=404, detail=f"Receivable record for invoice #{invoice.invoice_number} not found")

        if alloc_amt > receivable.outstanding_amount:
            raise HTTPException(
                status_code=400,
                detail=f"Allocation amount INR {alloc_amt} exceeds invoice outstanding amount INR {receivable.outstanding_amount}"
            )

        total_alloc_requested += alloc_amt
        if total_alloc_requested > amount_received:
            raise HTTPException(
                status_code=400,
                detail=f"Total allocations (INR {total_alloc_requested}) exceed payment amount received (INR {amount_received})"
            )

        # Apply allocation
        payment.allocated_amount += alloc_amt
        payment.unallocated_amount -= alloc_amt

        receivable.paid_amount += alloc_amt
        receivable.outstanding_amount -= alloc_amt
        if receivable.outstanding_amount <= Decimal("0.00"):
            receivable.payment_status = "paid"
            invoice.status = "paid"
        else:
            receivable.payment_status = "partially_paid"

        alloc_record = PaymentAllocation(
            payment_id=payment.id,
            invoice_id=invoice.id,
            receivable_id=receivable.id,
            allocated_amount=alloc_amt,
            allocation_date=payment_date,
            allocated_by=current_user.id,
            notes=str(alloc_item.get("notes", ""))
        )
        db.add(alloc_record)

    # Post Customer Ledger Entry
    # Compute running balance
    last_ledger = (
        db.query(CustomerLedgerEntry)
        .filter(CustomerLedgerEntry.customer_id == customer.id)
        .order_by(desc(CustomerLedgerEntry.entry_date), desc(CustomerLedgerEntry.id))
        .first()
    )
    prev_balance = last_ledger.running_balance if last_ledger else Decimal("0.00")
    new_balance = prev_balance - amount_received  # Payment reduces what customer owes

    ledger_entry = CustomerLedgerEntry(
        customer_id=customer.id,
        entry_date=payment_date,
        entry_type="PAYMENT",
        reference_type="customer_payment",
        reference_id=payment.receipt_number,
        debit_amount=Decimal("0.00"),
        credit_amount=amount_received,
        running_balance=new_balance,
        description=f"Payment received via {payment_method.upper()} Ref: {transaction_reference or 'N/A'}",
        created_by=current_user.id
    )
    db.add(ledger_entry)

    # Generate PDF receipt
    pdf_allocations = []
    for alloc in payment.allocations:
        inv = alloc.invoice
        rec = alloc.receivable
        pdf_allocations.append({
            "invoice_number": inv.invoice_number,
            "invoice_date": inv.invoice_date.strftime("%Y-%m-%d"),
            "invoice_total": float(inv.total_amount),
            "allocated_amount": float(alloc.allocated_amount),
            "remaining_outstanding": float(rec.outstanding_amount) if rec else 0.0
        })

    pdf_data = {
        "receipt_number": payment.receipt_number,
        "payment_date": payment.payment_date.strftime("%Y-%m-%d"),
        "customer_name": customer.name,
        "customer_gstin": customer.gstin,
        "customer_address": customer.address or f"{customer.city}, {customer.state}",
        "customer_phone": customer.phone,
        "amount_received": float(payment.amount_received),
        "amount_in_words": number_to_words_inr(payment.amount_received),
        "payment_method": payment.payment_method,
        "transaction_reference": payment.transaction_reference,
        "status": payment.status,
        "notes": payment.notes,
        "bank_details": payment.bank_details or "State Bank of India | A/C: 39820019482 | IFSC: SBIN0001234",
        "allocations": pdf_allocations
    }
    pdf_path = generate_receipt_pdf(pdf_data)
    payment.pdf_path = pdf_path

    # Audit Log
    record_audit(
        db=db,
        user_id=current_user.id,
        action="RECORD_PAYMENT",
        entity_type="customer_payment",
        entity_id=payment.id,
        details={
            "receipt_number": payment.receipt_number,
            "customer_id": customer.id,
            "customer_name": customer.name,
            "amount_received": str(payment.amount_received),
            "allocated_amount": str(payment.allocated_amount),
            "unallocated_amount": str(payment.unallocated_amount),
            "payment_method": payment.payment_method
        }
    )

    db.commit()
    db.refresh(payment)
    return payment


# ------------------------------------------------------------
# 3. Payment Allocation Engine
# ------------------------------------------------------------

def allocate_customer_payment_service(
    db: Session,
    payment_id: int,
    allocations_payload: List[Dict[str, Any]],
    current_user: User
) -> CustomerPayment:
    """
    Allocates an unallocated payment or customer advance against one or more invoices.
    Prevents over-allocation, customer mismatch, and duplicate allocations.
    """
    if current_user.role.name not in ["owner", "admin", "accountant"]:
        raise HTTPException(status_code=403, detail="Not authorized to allocate customer payments")

    payment = db.query(CustomerPayment).filter(CustomerPayment.id == payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Customer payment not found")
    if payment.status != "posted":
        raise HTTPException(status_code=400, detail=f"Cannot allocate payment with status '{payment.status}'")

    if payment.unallocated_amount <= Decimal("0.00"):
        raise HTTPException(status_code=400, detail="This payment has no unallocated funds remaining")

    total_allocating = Decimal("0.00")
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    for item in allocations_payload:
        inv_id = item.get("invoice_id")
        alloc_amt = Decimal(str(item.get("allocated_amount", "0"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if alloc_amt <= Decimal("0.00"):
            continue

        invoice = db.query(SalesInvoice).filter(SalesInvoice.id == inv_id).first()
        if not invoice:
            raise HTTPException(status_code=404, detail=f"Invoice #{inv_id} not found")

        # Crucial Rule: Do not allocate payments to another customer's invoices
        if invoice.customer_id != payment.customer_id:
            raise HTTPException(
                status_code=400,
                detail=f"Invoice #{invoice.invoice_number} belongs to a different customer"
            )

        if invoice.status == "cancelled":
            raise HTTPException(status_code=400, detail=f"Invoice #{invoice.invoice_number} is cancelled")

        receivable = db.query(CustomerReceivable).filter(CustomerReceivable.invoice_id == inv_id).first()
        if not receivable:
            raise HTTPException(status_code=404, detail=f"Receivable record for invoice #{invoice.invoice_number} not found")

        if alloc_amt > receivable.outstanding_amount:
            raise HTTPException(
                status_code=400,
                detail=f"Allocation amount INR {alloc_amt} exceeds invoice #{invoice.invoice_number} outstanding amount INR {receivable.outstanding_amount}"
            )

        total_allocating += alloc_amt
        if total_allocating > payment.unallocated_amount:
            raise HTTPException(
                status_code=400,
                detail=f"Total allocation (INR {total_allocating}) exceeds available unallocated advance (INR {payment.unallocated_amount})"
            )

        # Apply allocation
        payment.allocated_amount += alloc_amt
        payment.unallocated_amount -= alloc_amt

        receivable.paid_amount += alloc_amt
        receivable.outstanding_amount -= alloc_amt
        if receivable.outstanding_amount <= Decimal("0.00"):
            receivable.payment_status = "paid"
            invoice.status = "paid"
        else:
            receivable.payment_status = "partially_paid"

        alloc_record = PaymentAllocation(
            payment_id=payment.id,
            invoice_id=invoice.id,
            receivable_id=receivable.id,
            allocated_amount=alloc_amt,
            allocation_date=now,
            allocated_by=current_user.id,
            notes=str(item.get("notes", ""))
        )
        db.add(alloc_record)

    # Re-generate PDF receipt with updated allocations
    pdf_allocations = []
    for alloc in payment.allocations:
        inv = alloc.invoice
        rec = alloc.receivable
        pdf_allocations.append({
            "invoice_number": inv.invoice_number,
            "invoice_date": inv.invoice_date.strftime("%Y-%m-%d"),
            "invoice_total": float(inv.total_amount),
            "allocated_amount": float(alloc.allocated_amount),
            "remaining_outstanding": float(rec.outstanding_amount) if rec else 0.0
        })

    pdf_data = {
        "receipt_number": payment.receipt_number,
        "payment_date": payment.payment_date.strftime("%Y-%m-%d"),
        "customer_name": payment.customer.name,
        "customer_gstin": payment.customer.gstin,
        "customer_address": payment.customer.address or f"{payment.customer.city}, {payment.customer.state}",
        "customer_phone": payment.customer.phone,
        "amount_received": float(payment.amount_received),
        "amount_in_words": number_to_words_inr(payment.amount_received),
        "payment_method": payment.payment_method,
        "transaction_reference": payment.transaction_reference,
        "status": payment.status,
        "notes": payment.notes,
        "bank_details": payment.bank_details or "State Bank of India | A/C: 39820019482 | IFSC: SBIN0001234",
        "allocations": pdf_allocations
    }
    pdf_path = generate_receipt_pdf(pdf_data)
    payment.pdf_path = pdf_path

    # Audit Log
    record_audit(
        db=db,
        user_id=current_user.id,
        action="ALLOCATE_PAYMENT",
        entity_type="customer_payment",
        entity_id=payment.id,
        details={
            "payment_id": payment.id,
            "allocated_now": str(total_allocating),
            "total_allocated": str(payment.allocated_amount),
            "unallocated_remaining": str(payment.unallocated_amount)
        }
    )

    db.commit()
    db.refresh(payment)
    return payment


# ------------------------------------------------------------
# 4. Safe Allocation Reversal
# ------------------------------------------------------------

def reverse_payment_allocation_service(
    db: Session,
    payment_id: int,
    allocation_id: int,
    current_user: User
) -> CustomerPayment:
    """
    Safely reverses a specific payment allocation, restoring the invoice's outstanding
    balance and the payment's unallocated amount.
    """
    if current_user.role.name not in ["owner", "admin"]:
        raise HTTPException(status_code=403, detail="Only Owners and Admins can reverse payment allocations")

    payment = db.query(CustomerPayment).filter(CustomerPayment.id == payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment record not found")

    alloc = (
        db.query(PaymentAllocation)
        .filter(PaymentAllocation.id == allocation_id, PaymentAllocation.payment_id == payment_id)
        .first()
    )
    if not alloc:
        raise HTTPException(status_code=404, detail="Payment allocation record not found")

    alloc_amt = alloc.allocated_amount
    receivable = db.query(CustomerReceivable).filter(CustomerReceivable.id == alloc.receivable_id).first()
    invoice = db.query(SalesInvoice).filter(SalesInvoice.id == alloc.invoice_id).first()

    # Revert payment balances
    payment.allocated_amount -= alloc_amt
    payment.unallocated_amount += alloc_amt

    # Revert receivable balances
    if receivable:
        receivable.paid_amount -= alloc_amt
        receivable.outstanding_amount += alloc_amt
        if receivable.paid_amount <= Decimal("0.00"):
            receivable.payment_status = "unpaid"
        else:
            receivable.payment_status = "partially_paid"

    if invoice and invoice.status == "paid":
        invoice.status = "issued"

    db.delete(alloc)
    db.flush()

    # Re-generate PDF receipt
    pdf_allocations = []
    for a in payment.allocations:
        if a.id == allocation_id:
            continue
        pdf_allocations.append({
            "invoice_number": a.invoice.invoice_number,
            "invoice_date": a.invoice.invoice_date.strftime("%Y-%m-%d"),
            "invoice_total": float(a.invoice.total_amount),
            "allocated_amount": float(a.allocated_amount),
            "remaining_outstanding": float(a.receivable.outstanding_amount) if a.receivable else 0.0
        })

    pdf_data = {
        "receipt_number": payment.receipt_number,
        "payment_date": payment.payment_date.strftime("%Y-%m-%d"),
        "customer_name": payment.customer.name,
        "customer_gstin": payment.customer.gstin,
        "customer_address": payment.customer.address or f"{payment.customer.city}, {payment.customer.state}",
        "customer_phone": payment.customer.phone,
        "amount_received": float(payment.amount_received),
        "amount_in_words": number_to_words_inr(payment.amount_received),
        "payment_method": payment.payment_method,
        "transaction_reference": payment.transaction_reference,
        "status": payment.status,
        "notes": payment.notes,
        "bank_details": payment.bank_details or "State Bank of India | A/C: 39820019482 | IFSC: SBIN0001234",
        "allocations": pdf_allocations
    }
    pdf_path = generate_receipt_pdf(pdf_data)
    payment.pdf_path = pdf_path

    record_audit(
        db=db,
        user_id=current_user.id,
        action="REVERSE_ALLOCATION",
        entity_type="payment_allocation",
        entity_id=allocation_id,
        details={
            "payment_id": payment.id,
            "reversed_amount": str(alloc_amt),
            "restored_unallocated": str(payment.unallocated_amount)
        }
    )

    db.commit()
    db.refresh(payment)
    return payment


# ------------------------------------------------------------
# 5. Receivables Dashboard & Overview Metrics
# ------------------------------------------------------------

def get_receivables_summary_metrics(db: Session, customer_id: Optional[int] = None) -> Dict[str, Any]:
    """
    Computes real-time accounts receivable metrics from actual database records.
    Outstanding = Invoice Total - Allocated Payments - Applicable Credit Notes.
    """
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    rec_query = db.query(CustomerReceivable)
    inv_query = db.query(SalesInvoice)
    pay_query = db.query(CustomerPayment)

    if customer_id:
        rec_query = rec_query.filter(CustomerReceivable.customer_id == customer_id)
        inv_query = inv_query.filter(SalesInvoice.customer_id == customer_id)
        pay_query = pay_query.filter(CustomerPayment.customer_id == customer_id)

    total_invoiced = db.query(func.coalesce(func.sum(SalesInvoice.total_amount), Decimal("0.00")))
    if customer_id:
        total_invoiced = total_invoiced.filter(SalesInvoice.customer_id == customer_id)
    total_invoiced_val = total_invoiced.scalar()

    total_received = db.query(func.coalesce(func.sum(CustomerPayment.amount_received), Decimal("0.00")))
    if customer_id:
        total_received = total_received.filter(CustomerPayment.customer_id == customer_id)
    total_received_val = total_received.scalar()

    total_outstanding = db.query(func.coalesce(func.sum(CustomerReceivable.outstanding_amount), Decimal("0.00")))
    if customer_id:
        total_outstanding = total_outstanding.filter(CustomerReceivable.customer_id == customer_id)
    total_outstanding_val = total_outstanding.scalar()

    overdue_query = db.query(func.coalesce(func.sum(CustomerReceivable.outstanding_amount), Decimal("0.00"))).filter(
        CustomerReceivable.outstanding_amount > Decimal("0.00"),
        CustomerReceivable.due_date < now
    )
    if customer_id:
        overdue_query = overdue_query.filter(CustomerReceivable.customer_id == customer_id)
    overdue_amount_val = overdue_query.scalar()

    unallocated_advances = db.query(func.coalesce(func.sum(CustomerPayment.unallocated_amount), Decimal("0.00"))).filter(
        CustomerPayment.status == "posted",
        CustomerPayment.unallocated_amount > Decimal("0.00")
    )
    if customer_id:
        unallocated_advances = unallocated_advances.filter(CustomerPayment.customer_id == customer_id)
    unallocated_advances_val = unallocated_advances.scalar()

    receivables = rec_query.all()
    partially_paid_count = sum(1 for r in receivables if r.payment_status == "partially_paid")
    unpaid_count = sum(1 for r in receivables if r.payment_status == "unpaid")
    paid_count = sum(1 for r in receivables if r.payment_status == "paid")
    overdue_count = sum(1 for r in receivables if r.outstanding_amount > 0 and r.due_date < now)

    return {
        "total_invoiced": float(total_invoiced_val),
        "total_received": float(total_received_val),
        "total_outstanding": float(total_outstanding_val),
        "overdue_amount": float(overdue_amount_val),
        "unallocated_advances": float(unallocated_advances_val),
        "partially_paid_invoices": partially_paid_count,
        "unpaid_invoices": unpaid_count,
        "paid_invoices": paid_count,
        "overdue_invoices_count": overdue_count,
        "total_receivables_records": len(receivables)
    }


# ------------------------------------------------------------
# 6. Accounts Receivable Ageing Engine
# ------------------------------------------------------------

def get_receivables_ageing_report(db: Session, as_of: Optional[date] = None) -> Dict[str, Any]:
    """
    Computes AR Ageing report categorized into standard enterprise buckets:
    - Current (not yet due)
    - 1-30 days overdue
    - 31-60 days overdue
    - 61-90 days overdue
    - Above 90 days overdue
    Default policy if due date is missing: 30 days from invoice_date.
    """
    if as_of is None:
        as_of = datetime.now(timezone.utc).date()

    now_datetime = datetime.combine(as_of, datetime.min.time())

    # Fetch all receivables with outstanding balances
    receivables = (
        db.query(CustomerReceivable)
        .join(Customer, CustomerReceivable.customer_id == Customer.id)
        .join(SalesInvoice, CustomerReceivable.invoice_id == SalesInvoice.id)
        .filter(CustomerReceivable.outstanding_amount > Decimal("0.00"))
        .all()
    )

    summary_buckets = {
        "current": Decimal("0.00"),
        "1_30_days": Decimal("0.00"),
        "31_60_days": Decimal("0.00"),
        "61_90_days": Decimal("0.00"),
        "above_90_days": Decimal("0.00"),
        "total_outstanding": Decimal("0.00")
    }

    customer_map: Dict[int, Dict[str, Any]] = {}
    invoice_list: List[Dict[str, Any]] = []

    for rec in receivables:
        inv = rec.invoice
        cust = rec.customer

        effective_due_date = rec.due_date or (inv.invoice_date + timedelta(days=30))
        due_date_only = effective_due_date.date() if isinstance(effective_due_date, datetime) else effective_due_date

        delta_days = (as_of - due_date_only).days
        outstanding = rec.outstanding_amount

        bucket = "current"
        if delta_days <= 0:
            bucket = "current"
        elif 1 <= delta_days <= 30:
            bucket = "1_30_days"
        elif 31 <= delta_days <= 60:
            bucket = "31_60_days"
        elif 61 <= delta_days <= 90:
            bucket = "61_90_days"
        else:
            bucket = "above_90_days"

        summary_buckets[bucket] += outstanding
        summary_buckets["total_outstanding"] += outstanding

        # Customer aggregation
        if cust.id not in customer_map:
            customer_map[cust.id] = {
                "customer_id": cust.id,
                "customer_name": cust.name,
                "customer_code": cust.code,
                "phone": cust.phone,
                "city": cust.city,
                "state": cust.state,
                "current": Decimal("0.00"),
                "1_30_days": Decimal("0.00"),
                "31_60_days": Decimal("0.00"),
                "61_90_days": Decimal("0.00"),
                "above_90_days": Decimal("0.00"),
                "total_outstanding": Decimal("0.00"),
                "is_overdue": False
            }

        customer_map[cust.id][bucket] += outstanding
        customer_map[cust.id]["total_outstanding"] += outstanding
        if bucket != "current":
            customer_map[cust.id]["is_overdue"] = True

        invoice_list.append({
            "receivable_id": rec.id,
            "invoice_id": inv.id,
            "invoice_number": inv.invoice_number,
            "invoice_date": inv.invoice_date.strftime("%Y-%m-%d"),
            "due_date": due_date_only.strftime("%Y-%m-%d"),
            "days_overdue": max(0, delta_days),
            "customer_id": cust.id,
            "customer_name": cust.name,
            "invoice_total": float(rec.invoice_total),
            "paid_amount": float(rec.paid_amount),
            "outstanding_amount": float(rec.outstanding_amount),
            "payment_status": rec.payment_status,
            "bucket": bucket
        })

    # Prepare customer summary list
    customer_list = []
    for c_data in customer_map.values():
        customer_list.append({
            "customer_id": c_data["customer_id"],
            "customer_name": c_data["customer_name"],
            "customer_code": c_data["customer_code"],
            "phone": c_data["phone"],
            "city": c_data["city"],
            "state": c_data["state"],
            "current": float(c_data["current"]),
            "1_30_days": float(c_data["1_30_days"]),
            "31_60_days": float(c_data["31_60_days"]),
            "61_90_days": float(c_data["61_90_days"]),
            "above_90_days": float(c_data["above_90_days"]),
            "total_outstanding": float(c_data["total_outstanding"]),
            "is_overdue": c_data["is_overdue"]
        })

    overdue_customers = [c for c in customer_list if c["is_overdue"]]

    return {
        "as_of_date": as_of.strftime("%Y-%m-%d"),
        "overall_summary": {
            "current": float(summary_buckets["current"]),
            "1_30_days": float(summary_buckets["1_30_days"]),
            "31_60_days": float(summary_buckets["31_60_days"]),
            "61_90_days": float(summary_buckets["61_90_days"]),
            "above_90_days": float(summary_buckets["above_90_days"]),
            "total_outstanding": float(summary_buckets["total_outstanding"])
        },
        "customer_ageing": customer_list,
        "overdue_customers": overdue_customers,
        "invoice_ageing": invoice_list
    }


# ------------------------------------------------------------
# 7. Customer Ledger & Reconciliation Engine
# ------------------------------------------------------------

def get_customer_ledger_service(db: Session, customer_id: int) -> Dict[str, Any]:
    """
    Computes reconciled customer account ledger with running balance.
    Debit entries = Invoices (Goods sold on credit).
    Credit entries = Payments received.
    Reconciles with sum of outstanding invoices - unallocated advances.
    """
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    # Invoices (Debit)
    invoices = (
        db.query(SalesInvoice)
        .filter(SalesInvoice.customer_id == customer_id, SalesInvoice.status != "cancelled")
        .order_by(asc(SalesInvoice.invoice_date), asc(SalesInvoice.id))
        .all()
    )

    # Payments (Credit)
    payments = (
        db.query(CustomerPayment)
        .filter(CustomerPayment.customer_id == customer_id, CustomerPayment.status == "posted")
        .order_by(asc(CustomerPayment.payment_date), asc(CustomerPayment.id))
        .all()
    )

    # Combine into chronological ledger
    transactions = []
    for inv in invoices:
        transactions.append({
            "type": "INVOICE",
            "date": inv.invoice_date,
            "reference": inv.invoice_number,
            "description": f"Tax Invoice issued for order #{inv.order.order_number if inv.order else ''}",
            "debit": inv.total_amount,
            "credit": Decimal("0.00"),
            "sort_key": inv.invoice_date.timestamp() if isinstance(inv.invoice_date, datetime) else 0
        })

    for p in payments:
        transactions.append({
            "type": "PAYMENT",
            "date": p.payment_date,
            "reference": p.receipt_number,
            "description": f"Payment received via {p.payment_method.upper()} Ref: {p.transaction_reference or 'N/A'}",
            "debit": Decimal("0.00"),
            "credit": p.amount_received,
            "sort_key": p.payment_date.timestamp() if isinstance(p.payment_date, datetime) else 0
        })

    # Account for any direct legacy payments on receivables (e.g. from Phase 4 prior to Phase 5 engine)
    total_allocated_in_payments = (
        db.query(func.coalesce(func.sum(PaymentAllocation.allocated_amount), Decimal("0.00")))
        .join(CustomerPayment, PaymentAllocation.payment_id == CustomerPayment.id)
        .filter(CustomerPayment.customer_id == customer_id, CustomerPayment.status == "posted")
        .scalar()
    )
    total_paid_in_receivables = (
        db.query(func.coalesce(func.sum(CustomerReceivable.paid_amount), Decimal("0.00")))
        .filter(CustomerReceivable.customer_id == customer_id)
        .scalar()
    )
    legacy_diff = total_paid_in_receivables - total_allocated_in_payments
    if legacy_diff > Decimal("0.00"):
        transactions.append({
            "type": "PAYMENT",
            "date": customer.created_at,
            "reference": "LEGACY-SETTLE",
            "description": "Historical direct settlement",
            "debit": Decimal("0.00"),
            "credit": legacy_diff,
            "sort_key": (customer.created_at.timestamp() if isinstance(customer.created_at, datetime) else 0) + 1
        })

    # Sort chronologically
    transactions.sort(key=lambda t: t["sort_key"])

    running_bal = Decimal("0.00")
    ledger_entries = []
    total_debit = Decimal("0.00")
    total_credit = Decimal("0.00")

    for t in transactions:
        running_bal += (t["debit"] - t["credit"])
        total_debit += t["debit"]
        total_credit += t["credit"]

        ledger_entries.append({
            "date": t["date"].strftime("%Y-%m-%d %H:%M") if isinstance(t["date"], datetime) else str(t["date"]),
            "entry_type": t["type"],
            "reference": t["reference"],
            "description": t["description"],
            "debit": float(t["debit"]),
            "credit": float(t["credit"]),
            "running_balance": float(running_bal)
        })

    # Reconciliation calculations
    receivables = db.query(CustomerReceivable).filter(CustomerReceivable.customer_id == customer_id).all()
    sum_outstanding_invoices = sum(r.outstanding_amount for r in receivables)
    
    # Clean/ensure accurate unallocated advances for posted payments
    unallocated_advances = Decimal("0.00")
    for p in payments:
        # Reconcile payment allocation sum
        actual_alloc_sum = sum(a.allocated_amount for a in p.allocations)
        if p.allocated_amount != actual_alloc_sum:
            p.allocated_amount = actual_alloc_sum
            p.unallocated_amount = max(Decimal("0.00"), p.amount_received - actual_alloc_sum)
        unallocated_advances += p.unallocated_amount

    # Net customer balance from accounting equation:
    # Net Balance = Total Invoiced - Total Paid = Outstanding Invoices - Unallocated Advances
    reconciled_balance = sum_outstanding_invoices - unallocated_advances
    is_reconciled = (abs(running_bal - reconciled_balance) < Decimal("0.01"))

    return {
        "customer": {
            "id": customer.id,
            "name": customer.name,
            "code": customer.code,
            "gstin": customer.gstin,
            "city": customer.city,
            "state": customer.state,
            "phone": customer.phone
        },
        "summary": {
            "total_debit": float(total_debit),
            "total_credit": float(total_credit),
            "closing_balance": float(running_bal),
            "outstanding_invoices_total": float(sum_outstanding_invoices),
            "unallocated_advances": float(unallocated_advances),
            "is_reconciled": is_reconciled
        },
        "entries": ledger_entries
    }


# ------------------------------------------------------------
# 8. Payment Reminders
# ------------------------------------------------------------

def record_payment_reminder_service(
    db: Session,
    payload: Dict[str, Any],
    current_user: User
) -> PaymentReminder:
    """Records a payment reminder call, email, whatsapp, or in-person visit."""
    if current_user.role.name not in ["owner", "admin", "accountant", "salesman"]:
        raise HTTPException(status_code=403, detail="Not authorized to record payment reminders")

    customer_id = payload.get("customer_id")
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    invoice_id = payload.get("invoice_id")
    if invoice_id:
        invoice = db.query(SalesInvoice).filter(SalesInvoice.id == invoice_id).first()
        if not invoice:
            raise HTTPException(status_code=404, detail="Invoice not found")

    channel = str(payload.get("reminder_channel", "phone")).lower()
    valid_channels = ["phone", "email", "whatsapp", "in_person"]
    if channel not in valid_channels:
        raise HTTPException(status_code=400, detail=f"Invalid channel. Must be one of: {', '.join(valid_channels)}")

    now = datetime.now(timezone.utc).replace(tzinfo=None)

    promised_date = None
    if payload.get("promised_payment_date"):
        try:
            promised_date = datetime.fromisoformat(payload["promised_payment_date"].replace("Z", "+00:00")).replace(tzinfo=None)
        except Exception:
            promised_date = None

    reminder = PaymentReminder(
        customer_id=customer.id,
        invoice_id=invoice_id,
        reminder_date=now,
        reminder_channel=channel,
        contact_person=str(payload.get("contact_person", customer.contact_person or "")),
        contact_phone_or_email=str(payload.get("contact_phone_or_email", customer.phone or customer.email or "")),
        notes=str(payload.get("notes", "")),
        response_status=str(payload.get("response_status", "follow_up_needed")),
        promised_payment_date=promised_date,
        recorded_by=current_user.id
    )
    db.add(reminder)
    db.flush()

    record_audit(
        db=db,
        user_id=current_user.id,
        action="RECORD_PAYMENT_REMINDER",
        entity_type="payment_reminder",
        entity_id=reminder.id,
        details={
            "customer_id": customer.id,
            "invoice_id": invoice_id,
            "channel": channel,
            "status": reminder.response_status
        }
    )

    db.commit()
    db.refresh(reminder)
    return reminder
