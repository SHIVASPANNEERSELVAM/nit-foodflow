"""Phase 8: Operating Expenses & Supplier Accounts Payable (AP) Service."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional
from fastapi import HTTPException
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from app.models import (
    User,
    Supplier,
    Purchase,
    OperatingExpense,
    SupplierInvoice,
    SupplierPayment,
    SupplierPaymentAllocation,
)
from app.services.audit import record_audit


def _q2(val: Any) -> Decimal:
    return Decimal(str(val or "0")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _parse_dt(val: Any) -> datetime:
    if isinstance(val, datetime):
        return val.replace(tzinfo=None) if val.tzinfo else val
    if val:
        try:
            dt = datetime.fromisoformat(str(val).replace("Z", "+00:00"))
            return dt.replace(tzinfo=None) if dt.tzinfo else dt
        except Exception:
            pass
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ============================================================
# A. OPERATING EXPENSES
# ============================================================

VALID_EXPENSE_CATEGORIES = {
    "labour", "electricity", "gas", "transportation", "maintenance", "packaging", "rent", "other"
}


def create_operating_expense(db: Session, payload: Dict[str, Any], current_user: User) -> OperatingExpense:
    if current_user.role.name not in {"owner", "admin", "accountant"}:
        raise HTTPException(status_code=403, detail="Not authorized to record operating expenses")

    cat = str(payload.get("category", "other")).lower()
    if cat not in VALID_EXPENSE_CATEGORIES:
        raise HTTPException(status_code=400, detail=f"Invalid expense category. Valid: {', '.join(sorted(VALID_EXPENSE_CATEGORIES))}")

    amt = _q2(payload.get("amount", 0))
    tax = _q2(payload.get("tax_amount", 0))
    if amt <= Decimal("0.00"):
        raise HTTPException(status_code=400, detail="Expense amount must be greater than zero")

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    exp_dt = _parse_dt(payload.get("expense_date"))
    last = db.query(OperatingExpense).order_by(desc(OperatingExpense.id)).first()
    seq = (last.id + 1) if last else 1
    exp_no = f"EXP-{now.strftime('%Y%m')}-{seq:04d}"

    exp = OperatingExpense(
        expense_number=exp_no,
        expense_date=exp_dt,
        category=cat,
        description=str(payload.get("description", "")),
        amount=amt,
        tax_amount=tax,
        total_amount=_q2(amt + tax),
        payment_method=str(payload.get("payment_method", "bank_transfer")),
        supplier_id=payload.get("supplier_id"),
        payee_name=str(payload.get("payee_name", "")),
        reference_document=str(payload.get("reference_document", "")),
        approval_status="pending_approval" if payload.get("submit_for_approval") else "draft",
        created_by=current_user.id,
    )
    db.add(exp)
    db.flush()
    record_audit(
        db=db, user_id=current_user.id, action="CREATE_OPERATING_EXPENSE", entity_type="operating_expense",
        entity_id=exp.id, details={"expense_number": exp_no, "category": cat, "total_amount": str(exp.total_amount)},
    )
    db.commit()
    db.refresh(exp)
    return exp


def approve_or_reject_expense(db: Session, expense_id: int, approve: bool, current_user: User) -> OperatingExpense:
    if current_user.role.name not in {"owner", "accountant"}:
        raise HTTPException(status_code=403, detail="Only Owner or Accountant can approve/reject operating expenses")

    exp = db.query(OperatingExpense).filter(OperatingExpense.id == expense_id).first()
    if not exp:
        raise HTTPException(status_code=404, detail="Operating expense not found")
    if exp.approval_status not in {"draft", "pending_approval"}:
        raise HTTPException(status_code=400, detail=f"Expense is already '{exp.approval_status}'")

    prev_status = exp.approval_status
    exp.approval_status = "approved" if approve else "rejected"
    exp.approved_by = current_user.id
    exp.approved_at = datetime.now(timezone.utc).replace(tzinfo=None)

    record_audit(
        db=db, user_id=current_user.id, action="EXPENSE_APPROVAL", entity_type="operating_expense",
        entity_id=exp.id, details={"expense_number": exp.expense_number, "previous_values": {"status": prev_status}, "new_values": {"status": exp.approval_status}},
    )
    db.commit()
    db.refresh(exp)
    return exp


def mark_expense_paid(db: Session, expense_id: int, current_user: User) -> OperatingExpense:
    if current_user.role.name not in {"owner", "accountant"}:
        raise HTTPException(status_code=403, detail="Only Owner or Accountant can mark expenses paid")
    exp = db.query(OperatingExpense).filter(OperatingExpense.id == expense_id).first()
    if not exp:
        raise HTTPException(status_code=404, detail="Operating expense not found")
    if exp.approval_status != "approved":
        raise HTTPException(status_code=400, detail="Expense must be approved before marking as paid")

    exp.approval_status = "paid"
    db.commit()
    db.refresh(exp)
    return exp


# ============================================================
# B. SUPPLIER ACCOUNTS PAYABLE (INVOICES, PAYMENTS, AGEING)
# ============================================================

def create_supplier_invoice(db: Session, payload: Dict[str, Any], current_user: User) -> SupplierInvoice:
    if current_user.role.name not in {"owner", "admin", "accountant"}:
        raise HTTPException(status_code=403, detail="Not authorized to record supplier invoices")

    sup = db.query(Supplier).filter(Supplier.id == payload["supplier_id"]).first()
    if not sup:
        raise HTTPException(status_code=404, detail="Supplier not found")

    inv_no = str(payload.get("invoice_number", "")).strip()
    if not inv_no:
        raise HTTPException(status_code=400, detail="Supplier invoice number is required")
    if db.query(SupplierInvoice).filter(SupplierInvoice.invoice_number == inv_no).first():
        raise HTTPException(status_code=409, detail=f"Supplier invoice '{inv_no}' already exists")

    taxable = _q2(payload.get("taxable_amount", 0))
    tax = _q2(payload.get("tax_amount", 0))
    total = _q2(taxable + tax)
    if total <= Decimal("0.00"):
        raise HTTPException(status_code=400, detail="Invoice total must be greater than zero")

    inv_dt = _parse_dt(payload.get("invoice_date"))
    due_dt = _parse_dt(payload.get("due_date")) if payload.get("due_date") else (inv_dt + timedelta(days=30))

    inv = SupplierInvoice(
        invoice_number=inv_no,
        supplier_id=sup.id,
        purchase_id=payload.get("purchase_id"),
        invoice_date=inv_dt,
        due_date=due_dt,
        taxable_amount=taxable,
        tax_amount=tax,
        total_amount=total,
        paid_amount=Decimal("0.00"),
        outstanding_amount=total,
        status="unpaid",
        notes=str(payload.get("notes", "")),
        created_by=current_user.id,
    )
    db.add(inv)
    db.flush()
    record_audit(
        db=db, user_id=current_user.id, action="SUPPLIER_INVOICE_CREATED", entity_type="supplier_invoice",
        entity_id=inv.id, details={"invoice_number": inv_no, "supplier_id": sup.id, "total_amount": str(total)},
    )
    db.commit()
    db.refresh(inv)
    return inv


def record_supplier_payment(db: Session, payload: Dict[str, Any], current_user: User) -> SupplierPayment:
    if current_user.role.name not in {"owner", "accountant"}:
        raise HTTPException(status_code=403, detail="Only Owner or Accountant can record supplier payments")

    sup = db.query(Supplier).filter(Supplier.id == payload["supplier_id"]).first()
    if not sup:
        raise HTTPException(status_code=404, detail="Supplier not found")

    amt_paid = _q2(payload.get("amount_paid", 0))
    if amt_paid <= Decimal("0.00"):
        raise HTTPException(status_code=400, detail="Amount paid must be greater than zero")

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    last = db.query(SupplierPayment).order_by(desc(SupplierPayment.id)).first()
    seq = (last.id + 1) if last else 1
    pay_no = f"SPAY-{now.strftime('%Y%m')}-{seq:04d}"

    pay = SupplierPayment(
        payment_number=pay_no,
        supplier_id=sup.id,
        payment_date=_parse_dt(payload.get("payment_date")),
        amount_paid=amt_paid,
        allocated_amount=Decimal("0.00"),
        unallocated_amount=amt_paid,
        payment_method=str(payload.get("payment_method", "bank_transfer")),
        transaction_reference=str(payload.get("transaction_reference", "")),
        notes=str(payload.get("notes", "")),
        recorded_by=current_user.id,
    )
    db.add(pay)
    db.flush()

    allocations = payload.get("allocations", [])
    seen_inv_ids = set()
    for al in allocations:
        inv_id = al["supplier_invoice_id"]
        if inv_id in seen_inv_ids:
            raise HTTPException(status_code=400, detail=f"Duplicate allocation for supplier invoice #{inv_id} in same payment")
        seen_inv_ids.add(inv_id)

        alloc_amt = _q2(al["allocated_amount"])
        if alloc_amt <= Decimal("0.00"):
            raise HTTPException(status_code=400, detail="Allocation amount must be positive")
        if alloc_amt > pay.unallocated_amount:
            raise HTTPException(status_code=400, detail=f"Over-allocation blocked: remaining unallocated is {pay.unallocated_amount}")

        inv = db.query(SupplierInvoice).filter(SupplierInvoice.id == inv_id).first()
        if not inv:
            raise HTTPException(status_code=404, detail=f"Supplier invoice #{inv_id} not found")
        if inv.supplier_id != sup.id:
            raise HTTPException(status_code=400, detail="Cannot allocate payment to a different supplier's invoice")
        if alloc_amt > inv.outstanding_amount:
            raise HTTPException(status_code=400, detail=f"Overpayment blocked: invoice {inv.invoice_number} outstanding is {inv.outstanding_amount}")

        inv.paid_amount = _q2(inv.paid_amount + alloc_amt)
        inv.outstanding_amount = _q2(inv.total_amount - inv.paid_amount)
        inv.status = "paid" if inv.outstanding_amount == Decimal("0.00") else "partially_paid"

        pay.allocated_amount = _q2(pay.allocated_amount + alloc_amt)
        pay.unallocated_amount = _q2(pay.amount_paid - pay.allocated_amount)

        db.add(SupplierPaymentAllocation(
            payment_id=pay.id,
            supplier_invoice_id=inv.id,
            allocated_amount=alloc_amt,
        ))

    record_audit(
        db=db, user_id=current_user.id, action="SUPPLIER_PAYMENT", entity_type="supplier_payment",
        entity_id=pay.id, details={"payment_number": pay_no, "supplier_id": sup.id, "amount_paid": str(amt_paid)},
    )
    db.commit()
    db.refresh(pay)
    return pay


def get_supplier_ap_ageing(db: Session) -> Dict[str, Any]:
    now = datetime.now(timezone.utc).replace(tzinfo=None).date()
    invs = (
        db.query(SupplierInvoice)
        .options(joinedload(SupplierInvoice.supplier))
        .filter(SupplierInvoice.outstanding_amount > Decimal("0.00"))
        .all()
    )
    buckets = {"current": Decimal("0.00"), "1_30_days": Decimal("0.00"), "31_60_days": Decimal("0.00"), "61_90_days": Decimal("0.00"), "above_90_days": Decimal("0.00")}
    rows = []

    for inv in invs:
        days_over = (now - inv.due_date.date()).days
        if days_over <= 0:
            b = "current"
        elif days_over <= 30:
            b = "1_30_days"
        elif days_over <= 60:
            b = "31_60_days"
        elif days_over <= 90:
            b = "61_90_days"
        else:
            b = "above_90_days"
        buckets[b] += inv.outstanding_amount
        rows.append({
            "id": inv.id,
            "invoice_number": inv.invoice_number,
            "supplier_id": inv.supplier_id,
            "supplier_name": inv.supplier.name if inv.supplier else "",
            "due_date": inv.due_date.isoformat(),
            "days_overdue": max(0, days_over),
            "bucket": b,
            "total_amount": float(inv.total_amount),
            "paid_amount": float(inv.paid_amount),
            "outstanding_amount": float(inv.outstanding_amount),
            "status": inv.status,
        })

    return {
        "summary": {k: float(_q2(v)) for k, v in buckets.items()},
        "total_outstanding": float(_q2(sum(buckets.values(), Decimal("0")))),
        "invoices": rows,
    }
