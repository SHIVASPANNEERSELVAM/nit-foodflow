"""Sales Orders, GST Invoicing, Dispatch & Receivables Endpoints for FOODFLOW ERP."""

from decimal import Decimal
from typing import List, Optional
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import (
    User, Customer, Product, SalesOrder, SalesOrderItem, SalesOrderApproval,
    SalesInvoice, SalesInvoiceItem, Dispatch, DispatchItem, CustomerReceivable
)
from app.schemas import (
    SalesOrderCreate, SalesOrderUpdate, SalesOrderResponse,
    SalesOrderApprovalRequest, SalesOrderRejectRequest,
    SalesInvoiceResponse, DispatchCreate, DispatchResponse,
    CustomerReceivableResponse, PaymentRecordRequest,
    SalesDashboardResponse
)
from app.dependencies import require_roles
from app.services.sales import (
    create_sales_order, submit_sales_order, approve_sales_order,
    reject_sales_order, check_stock_availability_for_order,
    generate_sales_invoice, create_and_confirm_dispatch,
    record_customer_payment, get_sales_dashboard_metrics
)

router = APIRouter(prefix="/api/sales", tags=["Sales & Invoicing"])


# ------------------------------------------------------------
# Helper: Format Sales Order Response
# ------------------------------------------------------------

def _format_sales_order(order: SalesOrder) -> dict:
    is_interstate = order.place_of_supply_state_code != "33"
    return {
        "id": order.id,
        "order_number": order.order_number,
        "customer_id": order.customer_id,
        "customer_name": order.customer.name if order.customer else None,
        "salesman_id": order.salesman_id,
        "salesman_name": order.salesman.full_name if order.salesman else None,
        "status": order.status,
        "order_date": order.order_date,
        "billing_address": order.customer_billing_address,
        "shipping_address": order.customer_shipping_address,
        "place_of_supply": order.place_of_supply,
        "payment_terms": "Net 30",
        "subtotal": order.subtotal,
        "discount_amount": order.discount,
        "taxable_amount": order.taxable_amount,
        "cgst_amount": order.cgst_amount,
        "sgst_amount": order.sgst_amount,
        "igst_amount": order.igst_amount,
        "grand_total": order.grand_total,
        "notes": order.notes,
        "items": [
            {
                "id": it.id,
                "sales_order_id": it.sales_order_id,
                "product_id": it.product_id,
                "product_sku": it.product_sku,
                "product_name": it.product_name,
                "hsn_code": it.hsn_code,
                "ordered_quantity": it.ordered_quantity,
                "dispatched_quantity": it.dispatched_quantity,
                "unit_selling_price": it.unit_selling_price,
                "discount_percent": Decimal("0.00"),
                "discount_amount": it.discount,
                "taxable_amount": it.taxable_amount,
                "gst_rate": it.gst_rate,
                "cgst_rate": Decimal("0.00") if is_interstate else Decimal("2.50"),
                "cgst_amount": it.cgst_amount,
                "sgst_rate": Decimal("0.00") if is_interstate else Decimal("2.50"),
                "sgst_amount": it.sgst_amount,
                "igst_rate": Decimal("5.00") if is_interstate else Decimal("0.00"),
                "igst_amount": it.igst_amount,
                "total_amount": it.line_total
            } for it in order.items
        ],
        "approvals": [
            {
                "id": ap.id,
                "action": ap.action,
                "performed_by_id": ap.approved_by,
                "performed_at": ap.created_at,
                "notes": ap.notes
            } for ap in order.approvals
        ]
    }


def _format_invoice(invoice: SalesInvoice) -> dict:
    return {
        "id": invoice.id,
        "invoice_number": invoice.invoice_number,
        "sales_order_id": invoice.sales_order_id,
        "order_number": invoice.order.order_number if invoice.order else None,
        "customer_id": invoice.customer_id,
        "buyer_name": invoice.buyer_name,
        "buyer_gstin": invoice.buyer_gstin,
        "buyer_billing_address": invoice.buyer_billing_address,
        "buyer_shipping_address": invoice.buyer_shipping_address,
        "place_of_supply": invoice.place_of_supply,
        "invoice_date": invoice.invoice_date,
        "status": invoice.status,
        "seller_name": invoice.seller_name,
        "seller_gstin": invoice.seller_gstin,
        "seller_state": invoice.seller_state,
        "seller_state_code": invoice.seller_state_code,
        "taxable_amount": invoice.taxable_amount,
        "cgst_amount": invoice.cgst_amount,
        "sgst_amount": invoice.sgst_amount,
        "igst_amount": invoice.igst_amount,
        "grand_total": invoice.total_amount,
        "amount_in_words": invoice.amount_in_words,
        "pdf_path": invoice.pdf_path,
        "items": [
            {
                "id": it.id,
                "invoice_id": it.invoice_id,
                "product_id": it.product_id,
                "product_sku": it.product_sku,
                "product_name": it.product_name,
                "hsn_code": it.hsn_code,
                "quantity": it.quantity,
                "unit_price": it.unit_price,
                "taxable_amount": it.taxable_amount,
                "gst_rate": it.gst_rate,
                "cgst_amount": it.cgst_amount,
                "sgst_amount": it.sgst_amount,
                "igst_amount": it.igst_amount,
                "total_amount": it.line_total
            } for it in invoice.items
        ]
    }


def _format_dispatch(dsp: Dispatch) -> dict:
    return {
        "id": dsp.id,
        "dispatch_number": dsp.dispatch_number,
        "sales_order_id": dsp.sales_order_id,
        "order_number": dsp.order.order_number if dsp.order else None,
        "sales_invoice_id": dsp.invoice_id,
        "invoice_number": dsp.invoice.invoice_number if dsp.invoice else None,
        "customer_id": dsp.customer_id,
        "customer_name": dsp.customer.name if dsp.customer else None,
        "dispatch_date": dsp.dispatch_date,
        "vehicle_number": dsp.vehicle_number,
        "transporter_name": dsp.transporter,
        "delivery_reference": dsp.delivery_reference,
        "status": dsp.status,
        "notes": dsp.notes,
        "items": [
            {
                "id": it.id,
                "dispatch_id": it.dispatch_id,
                "product_id": it.product_id,
                "product_sku": it.product.sku if it.product else None,
                "product_name": it.product.name if it.product else None,
                "quantity": it.quantity,
                "unit_cost": it.unit_cost,
                "total_cost": (it.quantity * it.unit_cost).quantize(Decimal("0.01"))
            } for it in dsp.items
        ]
    }


# ------------------------------------------------------------
# 1. Sales Orders Endpoints
# ------------------------------------------------------------

@router.get("/orders", response_model=List[SalesOrderResponse])
def list_sales_orders(
    status: Optional[str] = None,
    customer_id: Optional[int] = None,
    current_user: User = Depends(require_roles("owner", "admin", "salesman", "accountant", "production")),
    db: Session = Depends(get_db)
):
    query = db.query(SalesOrder).options(
        joinedload(SalesOrder.customer),
        joinedload(SalesOrder.salesman),
        joinedload(SalesOrder.items),
        joinedload(SalesOrder.approvals)
    ).order_by(SalesOrder.id.desc())

    # If salesman, allow viewing their own or all (typically salesmen focus on their orders)
    if current_user.role.name == "salesman":
        query = query.filter(SalesOrder.salesman_id == current_user.id)
    if status:
        query = query.filter(SalesOrder.status == status)
    if customer_id:
        query = query.filter(SalesOrder.customer_id == customer_id)

    orders = query.all()
    return [_format_sales_order(o) for o in orders]


@router.post("/orders", response_model=SalesOrderResponse, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: SalesOrderCreate,
    current_user: User = Depends(require_roles("owner", "admin", "salesman")),
    db: Session = Depends(get_db)
):
    order = create_sales_order(db, payload.model_dump(), current_user)
    return _format_sales_order(order)


@router.get("/orders/{order_id}", response_model=SalesOrderResponse)
def get_order_by_id(
    order_id: int,
    current_user: User = Depends(require_roles("owner", "admin", "salesman", "accountant", "production")),
    db: Session = Depends(get_db)
):
    order = db.query(SalesOrder).options(
        joinedload(SalesOrder.customer),
        joinedload(SalesOrder.salesman),
        joinedload(SalesOrder.items),
        joinedload(SalesOrder.approvals)
    ).filter(SalesOrder.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Sales order not found")
    if current_user.role.name == "salesman" and order.salesman_id != current_user.id:
        raise HTTPException(status_code=403, detail="Salesman can only view their own orders")
    return _format_sales_order(order)


@router.post("/orders/{order_id}/submit", response_model=SalesOrderResponse)
def submit_order(
    order_id: int,
    current_user: User = Depends(require_roles("owner", "admin", "salesman")),
    db: Session = Depends(get_db)
):
    order = submit_sales_order(db, order_id, current_user)
    return _format_sales_order(order)


@router.post("/orders/{order_id}/approve", response_model=SalesOrderResponse)
def approve_order(
    order_id: int,
    payload: SalesOrderApprovalRequest = SalesOrderApprovalRequest(),
    current_user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db)
):
    order = approve_sales_order(db, order_id, current_user, payload.notes)
    return _format_sales_order(order)


@router.post("/orders/{order_id}/reject", response_model=SalesOrderResponse)
def reject_order(
    order_id: int,
    payload: SalesOrderRejectRequest,
    current_user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db)
):
    order = reject_sales_order(db, order_id, current_user, payload.reason)
    return _format_sales_order(order)


@router.get("/orders/{order_id}/stock-check")
def check_order_stock_availability(
    order_id: int,
    current_user: User = Depends(require_roles("owner", "admin", "salesman", "production")),
    db: Session = Depends(get_db)
):
    order = db.query(SalesOrder).filter(SalesOrder.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Sales order not found")
    if current_user.role.name == "salesman" and order.salesman_id != current_user.id:
        raise HTTPException(status_code=403, detail="Salesman can only view their own orders")
    return check_stock_availability_for_order(db, order)


# ------------------------------------------------------------
# 2. GST Tax Invoices Endpoints
# ------------------------------------------------------------

@router.get("/invoices", response_model=List[SalesInvoiceResponse])
def list_sales_invoices(
    customer_id: Optional[int] = None,
    current_user: User = Depends(require_roles("owner", "admin", "accountant", "salesman")),
    db: Session = Depends(get_db)
):
    query = db.query(SalesInvoice).options(
        joinedload(SalesInvoice.order),
        joinedload(SalesInvoice.customer),
        joinedload(SalesInvoice.items)
    ).order_by(SalesInvoice.id.desc())

    if current_user.role.name == "salesman":
        query = query.join(SalesOrder, SalesInvoice.sales_order_id == SalesOrder.id).filter(
            SalesOrder.salesman_id == current_user.id
        )
    if customer_id:
        query = query.filter(SalesInvoice.customer_id == customer_id)
    invoices = query.all()
    return [_format_invoice(inv) for inv in invoices]


@router.post("/orders/{order_id}/invoice", response_model=SalesInvoiceResponse, status_code=status.HTTP_201_CREATED)
def create_invoice_for_order(
    order_id: int,
    current_user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db)
):
    invoice = generate_sales_invoice(db, order_id, current_user)
    return _format_invoice(invoice)


@router.get("/invoices/{invoice_id}", response_model=SalesInvoiceResponse)
def get_invoice_by_id(
    invoice_id: int,
    current_user: User = Depends(require_roles("owner", "admin", "accountant", "salesman")),
    db: Session = Depends(get_db)
):
    inv = db.query(SalesInvoice).options(
        joinedload(SalesInvoice.order),
        joinedload(SalesInvoice.customer),
        joinedload(SalesInvoice.items)
    ).filter(SalesInvoice.id == invoice_id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")
    if current_user.role.name == "salesman" and inv.order and inv.order.salesman_id != current_user.id:
        raise HTTPException(status_code=403, detail="Salesman can only view their own invoices")
    return _format_invoice(inv)


@router.get("/invoices/{invoice_id}/pdf")
def download_invoice_pdf(
    invoice_id: int,
    current_user: User = Depends(require_roles("owner", "admin", "accountant", "salesman")),
    db: Session = Depends(get_db)
):
    inv = db.query(SalesInvoice).options(joinedload(SalesInvoice.order)).filter(SalesInvoice.id == invoice_id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")
    if current_user.role.name == "salesman" and inv.order and inv.order.salesman_id != current_user.id:
        raise HTTPException(status_code=403, detail="Salesman can only download their own invoices")

    pdf_path = inv.pdf_path
    if not pdf_path or not Path(pdf_path).exists():
        # Re-generate PDF if missing
        items_payload = [
            {
                "product_sku": it.product_sku,
                "product_name": it.product_name,
                "hsn_code": it.hsn_code,
                "quantity": float(it.quantity),
                "unit_price": float(it.unit_price),
                "taxable_amount": float(it.taxable_amount),
                "cgst_amount": float(it.cgst_amount),
                "sgst_amount": float(it.sgst_amount),
                "igst_amount": float(it.igst_amount),
                "total_amount": float(it.line_total)
            } for it in inv.items
        ]
        pdf_data = {
            "invoice_number": inv.invoice_number,
            "invoice_date": inv.invoice_date.strftime("%Y-%m-%d"),
            "order_number": inv.order.order_number if inv.order else "",
            "buyer_name": inv.buyer_name,
            "buyer_billing_address": inv.buyer_billing_address,
            "buyer_gstin": inv.buyer_gstin,
            "place_of_supply": inv.place_of_supply,
            "taxable_amount": inv.taxable_amount,
            "cgst_amount": inv.cgst_amount,
            "sgst_amount": inv.sgst_amount,
            "igst_amount": inv.igst_amount,
            "grand_total": inv.total_amount,
            "amount_in_words": inv.amount_in_words,
            "items": items_payload
        }
        from app.services.pdf_invoice import generate_invoice_pdf
        pdf_path = generate_invoice_pdf(pdf_data)
        inv.pdf_path = pdf_path
        db.commit()

    return FileResponse(
        path=pdf_path,
        media_type="application/pdf",
        filename=f"{inv.invoice_number}.pdf",
        headers={"Content-Disposition": f'inline; filename="{inv.invoice_number}.pdf"'}
    )


# ------------------------------------------------------------
# 3. Dispatch Management Endpoints
# ------------------------------------------------------------

@router.get("/dispatches", response_model=List[DispatchResponse])
def list_dispatches(
    order_id: Optional[int] = None,
    current_user: User = Depends(require_roles("owner", "admin", "production", "accountant", "salesman")),
    db: Session = Depends(get_db)
):
    query = db.query(Dispatch).options(
        joinedload(Dispatch.order),
        joinedload(Dispatch.invoice),
        joinedload(Dispatch.customer),
        joinedload(Dispatch.items).joinedload(DispatchItem.product)
    ).order_by(Dispatch.id.desc())

    if current_user.role.name == "salesman":
        query = query.join(SalesOrder, Dispatch.sales_order_id == SalesOrder.id).filter(
            SalesOrder.salesman_id == current_user.id
        )
    if order_id:
        query = query.filter(Dispatch.sales_order_id == order_id)
    dispatches = query.all()
    return [_format_dispatch(d) for d in dispatches]


@router.post("/orders/{order_id}/dispatch", response_model=DispatchResponse, status_code=status.HTTP_201_CREATED)
def execute_order_dispatch(
    order_id: int,
    payload: DispatchCreate,
    current_user: User = Depends(require_roles("owner", "admin", "production")),
    db: Session = Depends(get_db)
):
    dispatch = create_and_confirm_dispatch(db, order_id, payload.model_dump(), current_user)
    return _format_dispatch(dispatch)


# ------------------------------------------------------------
# 4. Receivables & Payments Endpoints
# ------------------------------------------------------------

@router.get("/receivables", response_model=List[CustomerReceivableResponse])
def list_customer_receivables(
    customer_id: Optional[int] = None,
    payment_status: Optional[str] = None,
    current_user: User = Depends(require_roles("owner", "admin", "accountant")),
    db: Session = Depends(get_db)
):
    query = db.query(CustomerReceivable).options(
        joinedload(CustomerReceivable.customer),
        joinedload(CustomerReceivable.invoice)
    ).order_by(CustomerReceivable.id.desc())

    if customer_id:
        query = query.filter(CustomerReceivable.customer_id == customer_id)
    if payment_status:
        query = query.filter(CustomerReceivable.payment_status == payment_status)

    recs = query.all()
    return [
        {
            "id": r.id,
            "customer_id": r.customer_id,
            "customer_name": r.customer.name if r.customer else None,
            "invoice_id": r.invoice_id,
            "sales_invoice_id": r.invoice_id,
            "invoice_number": r.invoice.invoice_number if r.invoice else None,
            "invoice_total": r.invoice_total,
            "paid_amount": r.paid_amount,
            "outstanding_amount": r.outstanding_amount,
            "payment_status": r.payment_status,
            "due_date": r.due_date,
            "created_at": r.created_at
        } for r in recs
    ]


@router.post("/receivables/{receivable_id}/pay", response_model=CustomerReceivableResponse)
def collect_payment(
    receivable_id: int,
    payload: PaymentRecordRequest,
    current_user: User = Depends(require_roles("owner", "admin", "accountant")),
    db: Session = Depends(get_db)
):
    rec = record_customer_payment(
        db, receivable_id, payload.amount, payload.payment_mode, payload.reference_note, current_user
    )
    return {
        "id": rec.id,
        "customer_id": rec.customer_id,
        "customer_name": rec.customer.name if rec.customer else None,
        "invoice_id": rec.invoice_id,
        "sales_invoice_id": rec.invoice_id,
        "invoice_number": rec.invoice.invoice_number if rec.invoice else None,
        "invoice_total": rec.invoice_total,
        "paid_amount": rec.paid_amount,
        "outstanding_amount": rec.outstanding_amount,
        "payment_status": rec.payment_status,
        "due_date": rec.due_date,
        "created_at": rec.created_at
    }


# ------------------------------------------------------------
# 5. Sales Dashboard & Analytics
# ------------------------------------------------------------

@router.get("/dashboard", response_model=SalesDashboardResponse)
def get_sales_dashboard(
    current_user: User = Depends(require_roles("owner", "admin", "salesman", "accountant")),
    db: Session = Depends(get_db)
):
    return get_sales_dashboard_metrics(db)
