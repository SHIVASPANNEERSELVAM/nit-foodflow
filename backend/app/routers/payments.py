"""Phase 5 API Endpoints: Payments, Allocations, Receivables, Ledger & Reminders."""

from datetime import datetime, date, timezone
from decimal import Decimal
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    User,
    Customer,
    CustomerPayment,
    PaymentAllocation,
    CustomerReceivable,
    SalesInvoice,
    PaymentReminder
)
from app.schemas import (
    PaymentCreate,
    PaymentUpdate,
    PaymentAllocationCreate,
    CustomerPaymentResponse,
    PaymentAllocationResponse,
    CustomerReceivableResponse,
    ReceivablesSummaryResponse,
    ReceivablesAgeingResponse,
    CustomerLedgerResponse,
    PaymentReminderCreate,
    PaymentReminderResponse
)
from app.dependencies import get_current_user, require_roles
from app.services.payments import (
    record_customer_payment_service,
    allocate_customer_payment_service,
    reverse_payment_allocation_service,
    get_receivables_summary_metrics,
    get_receivables_ageing_report,
    get_customer_ledger_service,
    record_payment_reminder_service
)

router = APIRouter(tags=["Payments & Receivables"])


# ------------------------------------------------------------
# Role Permission Helpers
# ------------------------------------------------------------

def check_financial_access(user: User):
    """Enforce financial view and operational permissions."""
    role = user.role.name if hasattr(user, "role") and hasattr(user.role, "name") else ""
    if role == "production":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Production supervisors do not have access to financial operations"
        )
    return role


def check_payment_write_access(user: User):
    """Enforce payment recording and allocation permissions."""
    role = check_financial_access(user)
    if role not in ["owner", "admin", "accountant"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Owner, Admin, or Accountant can record or allocate customer payments"
        )
    return role


# ------------------------------------------------------------
# 1. Customer Payments Endpoints
# ------------------------------------------------------------

@router.get("/api/payments", response_model=List[CustomerPaymentResponse])
def list_customer_payments(
    customer_id: Optional[int] = Query(None),
    status_filter: Optional[str] = Query(None),
    payment_method: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    check_financial_access(current_user)
    q = db.query(CustomerPayment).join(Customer, CustomerPayment.customer_id == Customer.id)

    if customer_id:
        q = q.filter(CustomerPayment.customer_id == customer_id)
    if status_filter and status_filter != "all":
        q = q.filter(CustomerPayment.status == status_filter)
    if payment_method and payment_method != "all":
        q = q.filter(CustomerPayment.payment_method == payment_method)
    if search:
        search_pattern = f"%{search}%"
        q = q.filter(
            (CustomerPayment.receipt_number.ilike(search_pattern)) |
            (CustomerPayment.transaction_reference.ilike(search_pattern)) |
            (Customer.name.ilike(search_pattern))
        )

    payments = q.order_by(desc(CustomerPayment.payment_date), desc(CustomerPayment.id)).limit(limit).all()

    result = []
    for p in payments:
        alloc_list = []
        for a in p.allocations:
            alloc_list.append(PaymentAllocationResponse(
                id=a.id,
                payment_id=a.payment_id,
                invoice_id=a.invoice_id,
                invoice_number=a.invoice.invoice_number if a.invoice else None,
                receivable_id=a.receivable_id,
                allocated_amount=a.allocated_amount,
                allocation_date=a.allocation_date,
                notes=a.notes
            ))

        result.append(CustomerPaymentResponse(
            id=p.id,
            receipt_number=p.receipt_number,
            customer_id=p.customer_id,
            customer_name=p.customer.name if p.customer else None,
            customer_code=p.customer.code if p.customer else None,
            payment_date=p.payment_date,
            amount_received=p.amount_received,
            allocated_amount=p.allocated_amount,
            unallocated_amount=p.unallocated_amount,
            payment_method=p.payment_method,
            transaction_reference=p.transaction_reference,
            bank_details=p.bank_details,
            notes=p.notes,
            status=p.status,
            pdf_path=p.pdf_path,
            created_at=p.created_at,
            allocations=alloc_list
        ))
    return result


@router.post("/api/payments", response_model=CustomerPaymentResponse, status_code=status.HTTP_201_CREATED)
def record_payment_endpoint(
    payload: PaymentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    check_payment_write_access(current_user)
    payment = record_customer_payment_service(db, payload.model_dump(), current_user)

    alloc_list = [
        PaymentAllocationResponse(
            id=a.id,
            payment_id=a.payment_id,
            invoice_id=a.invoice_id,
            invoice_number=a.invoice.invoice_number if a.invoice else None,
            receivable_id=a.receivable_id,
            allocated_amount=a.allocated_amount,
            allocation_date=a.allocation_date,
            notes=a.notes
        )
        for a in payment.allocations
    ]

    return CustomerPaymentResponse(
        id=payment.id,
        receipt_number=payment.receipt_number,
        customer_id=payment.customer_id,
        customer_name=payment.customer.name if payment.customer else None,
        customer_code=payment.customer.code if payment.customer else None,
        payment_date=payment.payment_date,
        amount_received=payment.amount_received,
        allocated_amount=payment.allocated_amount,
        unallocated_amount=payment.unallocated_amount,
        payment_method=payment.payment_method,
        transaction_reference=payment.transaction_reference,
        bank_details=payment.bank_details,
        notes=payment.notes,
        status=payment.status,
        pdf_path=payment.pdf_path,
        created_at=payment.created_at,
        allocations=alloc_list
    )


@router.get("/api/payments/{payment_id}", response_model=CustomerPaymentResponse)
def get_payment_details(
    payment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    check_financial_access(current_user)
    payment = db.query(CustomerPayment).filter(CustomerPayment.id == payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment record not found")

    alloc_list = [
        PaymentAllocationResponse(
            id=a.id,
            payment_id=a.payment_id,
            invoice_id=a.invoice_id,
            invoice_number=a.invoice.invoice_number if a.invoice else None,
            receivable_id=a.receivable_id,
            allocated_amount=a.allocated_amount,
            allocation_date=a.allocation_date,
            notes=a.notes
        )
        for a in payment.allocations
    ]

    return CustomerPaymentResponse(
        id=payment.id,
        receipt_number=payment.receipt_number,
        customer_id=payment.customer_id,
        customer_name=payment.customer.name if payment.customer else None,
        customer_code=payment.customer.code if payment.customer else None,
        payment_date=payment.payment_date,
        amount_received=payment.amount_received,
        allocated_amount=payment.allocated_amount,
        unallocated_amount=payment.unallocated_amount,
        payment_method=payment.payment_method,
        transaction_reference=payment.transaction_reference,
        bank_details=payment.bank_details,
        notes=payment.notes,
        status=payment.status,
        pdf_path=payment.pdf_path,
        created_at=payment.created_at,
        allocations=alloc_list
    )


@router.put("/api/payments/{payment_id}", response_model=CustomerPaymentResponse)
def update_payment_endpoint(
    payment_id: int,
    payload: PaymentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    check_payment_write_access(current_user)
    payment = db.query(CustomerPayment).filter(CustomerPayment.id == payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment record not found")

    if payload.transaction_reference is not None:
        payment.transaction_reference = payload.transaction_reference
    if payload.bank_details is not None:
        payment.bank_details = payload.bank_details
    if payload.notes is not None:
        payment.notes = payload.notes

    payment.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    db.refresh(payment)

    alloc_list = [
        PaymentAllocationResponse(
            id=a.id,
            payment_id=a.payment_id,
            invoice_id=a.invoice_id,
            invoice_number=a.invoice.invoice_number if a.invoice else None,
            receivable_id=a.receivable_id,
            allocated_amount=a.allocated_amount,
            allocation_date=a.allocation_date,
            notes=a.notes
        )
        for a in payment.allocations
    ]

    return CustomerPaymentResponse(
        id=payment.id,
        receipt_number=payment.receipt_number,
        customer_id=payment.customer_id,
        customer_name=payment.customer.name if payment.customer else None,
        customer_code=payment.customer.code if payment.customer else None,
        payment_date=payment.payment_date,
        amount_received=payment.amount_received,
        allocated_amount=payment.allocated_amount,
        unallocated_amount=payment.unallocated_amount,
        payment_method=payment.payment_method,
        transaction_reference=payment.transaction_reference,
        bank_details=payment.bank_details,
        notes=payment.notes,
        status=payment.status,
        pdf_path=payment.pdf_path,
        created_at=payment.created_at,
        allocations=alloc_list
    )


@router.get("/api/payments/{payment_id}/receipt")
def download_payment_receipt(
    payment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    check_financial_access(current_user)
    payment = db.query(CustomerPayment).filter(CustomerPayment.id == payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment record not found")

    if not payment.pdf_path or not Path(payment.pdf_path).exists():
        # Re-generate if missing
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

        from app.services.pdf_receipt import generate_receipt_pdf
        from app.services.gst import number_to_words_inr
        pdf_data = {
            "receipt_number": payment.receipt_number,
            "payment_date": payment.payment_date.strftime("%Y-%m-%d"),
            "customer_name": payment.customer.name if payment.customer else "Customer",
            "customer_gstin": payment.customer.gstin if payment.customer else "",
            "customer_address": payment.customer.address or f"{payment.customer.city}, {payment.customer.state}" if payment.customer else "",
            "customer_phone": payment.customer.phone if payment.customer else "",
            "amount_received": float(payment.amount_received),
            "amount_in_words": number_to_words_inr(payment.amount_received),
            "payment_method": payment.payment_method,
            "transaction_reference": payment.transaction_reference,
            "status": payment.status,
            "notes": payment.notes,
            "bank_details": payment.bank_details or "State Bank of India | A/C: 39820019482 | IFSC: SBIN0001234",
            "allocations": pdf_allocations
        }
        payment.pdf_path = generate_receipt_pdf(pdf_data)
        db.commit()

    return FileResponse(
        path=payment.pdf_path,
        media_type="application/pdf",
        filename=f"{payment.receipt_number}.pdf"
    )


# ------------------------------------------------------------
# 2. Payment Allocations Endpoints
# ------------------------------------------------------------

@router.post("/api/payments/{payment_id}/allocations", response_model=CustomerPaymentResponse)
def allocate_payment_endpoint(
    payment_id: int,
    payload: PaymentAllocationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    check_payment_write_access(current_user)
    allocations_data = [item.model_dump() for item in payload.allocations]
    payment = allocate_customer_payment_service(db, payment_id, allocations_data, current_user)

    alloc_list = [
        PaymentAllocationResponse(
            id=a.id,
            payment_id=a.payment_id,
            invoice_id=a.invoice_id,
            invoice_number=a.invoice.invoice_number if a.invoice else None,
            receivable_id=a.receivable_id,
            allocated_amount=a.allocated_amount,
            allocation_date=a.allocation_date,
            notes=a.notes
        )
        for a in payment.allocations
    ]

    return CustomerPaymentResponse(
        id=payment.id,
        receipt_number=payment.receipt_number,
        customer_id=payment.customer_id,
        customer_name=payment.customer.name if payment.customer else None,
        customer_code=payment.customer.code if payment.customer else None,
        payment_date=payment.payment_date,
        amount_received=payment.amount_received,
        allocated_amount=payment.allocated_amount,
        unallocated_amount=payment.unallocated_amount,
        payment_method=payment.payment_method,
        transaction_reference=payment.transaction_reference,
        bank_details=payment.bank_details,
        notes=payment.notes,
        status=payment.status,
        pdf_path=payment.pdf_path,
        created_at=payment.created_at,
        allocations=alloc_list
    )


@router.get("/api/payments/{payment_id}/allocations", response_model=List[PaymentAllocationResponse])
def get_payment_allocations(
    payment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    check_financial_access(current_user)
    allocations = (
        db.query(PaymentAllocation)
        .filter(PaymentAllocation.payment_id == payment_id)
        .order_by(PaymentAllocation.id)
        .all()
    )
    return [
        PaymentAllocationResponse(
            id=a.id,
            payment_id=a.payment_id,
            invoice_id=a.invoice_id,
            invoice_number=a.invoice.invoice_number if a.invoice else None,
            receivable_id=a.receivable_id,
            allocated_amount=a.allocated_amount,
            allocation_date=a.allocation_date,
            notes=a.notes
        )
        for a in allocations
    ]


@router.delete("/api/payments/{payment_id}/allocations/{allocation_id}", response_model=CustomerPaymentResponse)
def reverse_payment_allocation_endpoint(
    payment_id: int,
    allocation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    payment = reverse_payment_allocation_service(db, payment_id, allocation_id, current_user)

    alloc_list = [
        PaymentAllocationResponse(
            id=a.id,
            payment_id=a.payment_id,
            invoice_id=a.invoice_id,
            invoice_number=a.invoice.invoice_number if a.invoice else None,
            receivable_id=a.receivable_id,
            allocated_amount=a.allocated_amount,
            allocation_date=a.allocation_date,
            notes=a.notes
        )
        for a in payment.allocations
    ]

    return CustomerPaymentResponse(
        id=payment.id,
        receipt_number=payment.receipt_number,
        customer_id=payment.customer_id,
        customer_name=payment.customer.name if payment.customer else None,
        customer_code=payment.customer.code if payment.customer else None,
        payment_date=payment.payment_date,
        amount_received=payment.amount_received,
        allocated_amount=payment.allocated_amount,
        unallocated_amount=payment.unallocated_amount,
        payment_method=payment.payment_method,
        transaction_reference=payment.transaction_reference,
        bank_details=payment.bank_details,
        notes=payment.notes,
        status=payment.status,
        pdf_path=payment.pdf_path,
        created_at=payment.created_at,
        allocations=alloc_list
    )


# ------------------------------------------------------------
# 3. Customer Receivables & Ageing Endpoints
# ------------------------------------------------------------

@router.get("/api/receivables", response_model=List[CustomerReceivableResponse])
def list_receivables(
    status_filter: Optional[str] = Query(None),
    customer_id: Optional[int] = Query(None),
    overdue_only: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    check_financial_access(current_user)
    q = (
        db.query(CustomerReceivable)
        .join(Customer, CustomerReceivable.customer_id == Customer.id)
        .join(SalesInvoice, CustomerReceivable.invoice_id == SalesInvoice.id)
    )

    if customer_id:
        q = q.filter(CustomerReceivable.customer_id == customer_id)
    if status_filter and status_filter != "all":
        q = q.filter(CustomerReceivable.payment_status == status_filter)
    if overdue_only:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        q = q.filter(
            CustomerReceivable.outstanding_amount > Decimal("0.00"),
            CustomerReceivable.due_date < now
        )

    receivables = q.order_by(CustomerReceivable.due_date.asc(), CustomerReceivable.id.desc()).all()

    return [
        CustomerReceivableResponse(
            id=r.id,
            customer_id=r.customer_id,
            customer_name=r.customer.name if r.customer else None,
            invoice_id=r.invoice_id,
            sales_invoice_id=r.invoice_id,
            invoice_number=r.invoice.invoice_number if r.invoice else None,
            invoice_total=r.invoice_total,
            paid_amount=r.paid_amount,
            outstanding_amount=r.outstanding_amount,
            payment_status=r.payment_status,
            due_date=r.due_date,
            created_at=r.created_at
        )
        for r in receivables
    ]


@router.get("/api/receivables/summary", response_model=ReceivablesSummaryResponse)
def get_receivables_summary_endpoint(
    customer_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    check_financial_access(current_user)
    return get_receivables_summary_metrics(db, customer_id=customer_id)


@router.get("/api/receivables/ageing", response_model=ReceivablesAgeingResponse)
def get_receivables_ageing_endpoint(
    as_of_date: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    check_financial_access(current_user)
    target_date = None
    if as_of_date:
        try:
            target_date = datetime.strptime(as_of_date, "%Y-%m-%d").date()
        except Exception:
            target_date = None
    return get_receivables_ageing_report(db, as_of=target_date)


@router.get("/api/receivables/customers/{customer_id}")
def get_customer_receivables_summary(
    customer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    check_financial_access(current_user)
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    metrics = get_receivables_summary_metrics(db, customer_id=customer_id)
    unpaid_receivables = (
        db.query(CustomerReceivable)
        .filter(CustomerReceivable.customer_id == customer_id, CustomerReceivable.outstanding_amount > Decimal("0.00"))
        .order_by(CustomerReceivable.due_date.asc())
        .all()
    )

    unallocated_payments = (
        db.query(CustomerPayment)
        .filter(CustomerPayment.customer_id == customer_id, CustomerPayment.unallocated_amount > Decimal("0.00"), CustomerPayment.status == "posted")
        .order_by(CustomerPayment.payment_date.asc())
        .all()
    )

    return {
        "customer": {
            "id": customer.id,
            "name": customer.name,
            "code": customer.code,
            "phone": customer.phone,
            "email": customer.email,
            "gstin": customer.gstin,
            "city": customer.city,
            "state": customer.state
        },
        "metrics": metrics,
        "pending_invoices": [
            {
                "receivable_id": r.id,
                "invoice_id": r.invoice_id,
                "invoice_number": r.invoice.invoice_number if r.invoice else "",
                "invoice_date": r.invoice.invoice_date.strftime("%Y-%m-%d") if r.invoice else "",
                "due_date": r.due_date.strftime("%Y-%m-%d"),
                "invoice_total": float(r.invoice_total),
                "paid_amount": float(r.paid_amount),
                "outstanding_amount": float(r.outstanding_amount),
                "payment_status": r.payment_status
            }
            for r in unpaid_receivables
        ],
        "available_advances": [
            {
                "payment_id": p.id,
                "receipt_number": p.receipt_number,
                "payment_date": p.payment_date.strftime("%Y-%m-%d"),
                "amount_received": float(p.amount_received),
                "unallocated_amount": float(p.unallocated_amount),
                "payment_method": p.payment_method
            }
            for p in unallocated_payments
        ]
    }


@router.get("/api/receivables/customers/{customer_id}/ledger", response_model=CustomerLedgerResponse)
def get_customer_ledger_endpoint(
    customer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    check_financial_access(current_user)
    return get_customer_ledger_service(db, customer_id)


# ------------------------------------------------------------
# 4. Payment Reminders Endpoints
# ------------------------------------------------------------

@router.get("/api/payment-reminders", response_model=List[PaymentReminderResponse])
def list_payment_reminders(
    customer_id: Optional[int] = Query(None),
    invoice_id: Optional[int] = Query(None),
    status_filter: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    check_financial_access(current_user)
    q = db.query(PaymentReminder).join(Customer, PaymentReminder.customer_id == Customer.id)

    if customer_id:
        q = q.filter(PaymentReminder.customer_id == customer_id)
    if invoice_id:
        q = q.filter(PaymentReminder.invoice_id == invoice_id)
    if status_filter and status_filter != "all":
        q = q.filter(PaymentReminder.response_status == status_filter)

    reminders = q.order_by(desc(PaymentReminder.reminder_date), desc(PaymentReminder.id)).limit(limit).all()

    return [
        PaymentReminderResponse(
            id=r.id,
            customer_id=r.customer_id,
            customer_name=r.customer.name if r.customer else None,
            invoice_id=r.invoice_id,
            invoice_number=r.invoice.invoice_number if r.invoice else None,
            reminder_date=r.reminder_date,
            reminder_channel=r.reminder_channel,
            contact_person=r.contact_person,
            contact_phone_or_email=r.contact_phone_or_email,
            notes=r.notes,
            response_status=r.response_status,
            promised_payment_date=r.promised_payment_date,
            created_at=r.created_at
        )
        for r in reminders
    ]


@router.post("/api/payment-reminders", response_model=PaymentReminderResponse, status_code=status.HTTP_201_CREATED)
def record_payment_reminder_endpoint(
    payload: PaymentReminderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    check_financial_access(current_user)
    reminder = record_payment_reminder_service(db, payload.model_dump(), current_user)

    return PaymentReminderResponse(
        id=reminder.id,
        customer_id=reminder.customer_id,
        customer_name=reminder.customer.name if reminder.customer else None,
        invoice_id=reminder.invoice_id,
        invoice_number=reminder.invoice.invoice_number if reminder.invoice else None,
        reminder_date=reminder.reminder_date,
        reminder_channel=reminder.reminder_channel,
        contact_person=reminder.contact_person,
        contact_phone_or_email=reminder.contact_phone_or_email,
        notes=reminder.notes,
        response_status=reminder.response_status,
        promised_payment_date=reminder.promised_payment_date,
        created_at=reminder.created_at
    )
