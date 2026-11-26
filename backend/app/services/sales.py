"""Sales Orders, GST Invoicing, Dispatch & Receivables Service for FOODFLOW ERP."""

from datetime import datetime, timezone, timedelta
from decimal import Decimal
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import func
from fastapi import HTTPException, status

from app.models import (
    User, Customer, Product, InventoryItem, StockLedger, StockBalance,
    SalesOrder, SalesOrderItem, SalesOrderApproval,
    SalesInvoice, SalesInvoiceItem, Dispatch, DispatchItem, CustomerReceivable
)
from app.services.gst import (
    SELLER_NAME, SELLER_GSTIN, SELLER_ADDRESS, SELLER_STATE, SELLER_STATE_CODE,
    calculate_line_gst, number_to_words_inr, is_interstate_supply
)
from app.services.pdf_invoice import generate_invoice_pdf
from app.services.stock_ledger import post_stock_movement


# ------------------------------------------------------------
# Sequence Number Generators
# ------------------------------------------------------------

def generate_order_number(db: Session) -> str:
    now = datetime.now(timezone.utc)
    prefix = f"SO-{now.strftime('%Y%m')}"
    count = db.query(func.count(SalesOrder.id)).filter(
        SalesOrder.order_number.like(f"{prefix}%")
    ).scalar() or 0
    return f"{prefix}-{count + 1:04d}"


def generate_invoice_number(db: Session) -> str:
    now = datetime.now(timezone.utc)
    prefix = f"INV-{now.strftime('%Y%m')}"
    count = db.query(func.count(SalesInvoice.id)).filter(
        SalesInvoice.invoice_number.like(f"{prefix}%")
    ).scalar() or 0
    return f"{prefix}-{count + 1:04d}"


def generate_dispatch_number(db: Session) -> str:
    now = datetime.now(timezone.utc)
    prefix = f"DSP-{now.strftime('%Y%m')}"
    count = db.query(func.count(Dispatch.id)).filter(
        Dispatch.dispatch_number.like(f"{prefix}%")
    ).scalar() or 0
    return f"{prefix}-{count + 1:04d}"


# ------------------------------------------------------------
# Helper: Find Finished Goods Inventory Item for a Product
# ------------------------------------------------------------

def get_finished_goods_inventory_item(db: Session, product: Product) -> Optional[InventoryItem]:
    """Finds the corresponding finished goods InventoryItem for a sales Product."""
    item = db.query(InventoryItem).filter(
        InventoryItem.category == "finished_goods",
        InventoryItem.code.in_([f"{product.sku}-FG", product.sku])
    ).first()
    if not item:
        # Fallback to code starting with product sku
        item = db.query(InventoryItem).filter(
            InventoryItem.category == "finished_goods",
            InventoryItem.code.like(f"{product.sku}%")
        ).first()
    return item


# ------------------------------------------------------------
# Sales Order Operations
# ------------------------------------------------------------

def create_sales_order(db: Session, payload: Dict[str, Any], current_user: User) -> SalesOrder:
    customer_id = payload.get("customer_id")
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    if not customer.is_active:
        raise HTTPException(status_code=400, detail="Cannot create sales order for inactive customer")

    items_data = payload.get("items", [])
    if not items_data:
        raise HTTPException(status_code=400, detail="Sales order must contain at least one item")

    order_num = generate_order_number(db)
    pos = payload.get("place_of_supply") or f"{customer.state} ({customer.state_code})"
    customer_state_code = customer.state_code or "33"
    now = datetime.now(timezone.utc)

    order = SalesOrder(
        order_number=order_num,
        customer_id=customer.id,
        salesman_id=current_user.id,
        order_date=now,
        status="draft",
        customer_billing_address=payload.get("billing_address") or customer.billing_address or customer.address or "",
        customer_shipping_address=payload.get("shipping_address") or customer.shipping_address or customer.address or "",
        place_of_supply=pos,
        place_of_supply_state_code=customer_state_code,
        notes=payload.get("notes") or "",
        subtotal=Decimal("0.00"),
        discount=Decimal("0.00"),
        taxable_amount=Decimal("0.00"),
        cgst_amount=Decimal("0.00"),
        sgst_amount=Decimal("0.00"),
        igst_amount=Decimal("0.00"),
        gst_amount=Decimal("0.00"),
        grand_total=Decimal("0.00")
    )
    db.add(order)
    db.flush()

    subtotal = Decimal("0.00")
    total_discount = Decimal("0.00")
    total_taxable = Decimal("0.00")
    total_cgst = Decimal("0.00")
    total_sgst = Decimal("0.00")
    total_igst = Decimal("0.00")
    total_grand = Decimal("0.00")

    for item_in in items_data:
        prod_id = item_in.get("product_id")
        product = db.query(Product).filter(Product.id == prod_id).first()
        if not product:
            raise HTTPException(status_code=404, detail=f"Product ID {prod_id} not found")
        if not product.is_active:
            raise HTTPException(status_code=400, detail=f"Product {product.sku} is inactive")

        ordered_qty = Decimal(str(item_in.get("ordered_quantity", 1)))
        if ordered_qty <= 0:
            raise HTTPException(status_code=400, detail="Ordered quantity must be greater than zero")

        unit_price = Decimal(str(item_in.get("unit_selling_price") or product.selling_price))
        disc_pct = Decimal(str(item_in.get("discount_percent", 0)))
        line_gross = (ordered_qty * unit_price).quantize(Decimal("0.01"))
        line_disc = (line_gross * disc_pct / Decimal("100.00")).quantize(Decimal("0.01"))
        line_taxable = line_gross - line_disc

        gst_rate = Decimal(str(item_in.get("gst_rate") or product.gst_rate or Decimal("5.00")))
        tax_res = calculate_line_gst(
            quantity=ordered_qty,
            unit_price=unit_price,
            discount=line_disc,
            gst_rate=gst_rate,
            customer_state_code=customer_state_code
        )

        line_item = SalesOrderItem(
            sales_order_id=order.id,
            product_id=product.id,
            product_sku=product.sku,
            product_name=product.name,
            description=product.name,
            hsn_code=product.hsn_code or "1905",
            ordered_quantity=ordered_qty,
            dispatched_quantity=Decimal("0.000"),
            unit=product.unit or "Packet",
            unit_selling_price=unit_price,
            discount=line_disc,
            gst_rate=gst_rate,
            taxable_amount=line_taxable,
            cgst_amount=tax_res["cgst_amount"],
            sgst_amount=tax_res["sgst_amount"],
            igst_amount=tax_res["igst_amount"],
            tax_amount=tax_res["tax_amount"],
            line_total=tax_res["line_total"]
        )
        db.add(line_item)

        subtotal += line_gross
        total_discount += line_disc
        total_taxable += line_taxable
        total_cgst += tax_res["cgst_amount"]
        total_sgst += tax_res["sgst_amount"]
        total_igst += tax_res["igst_amount"]
        total_grand += tax_res["line_total"]

    order.subtotal = subtotal
    order.discount = total_discount
    order.taxable_amount = total_taxable
    order.cgst_amount = total_cgst
    order.sgst_amount = total_sgst
    order.igst_amount = total_igst
    order.gst_amount = total_cgst + total_sgst + total_igst
    order.grand_total = total_grand

    db.commit()
    db.refresh(order)
    return order


def submit_sales_order(db: Session, order_id: int, current_user: User) -> SalesOrder:
    order = db.query(SalesOrder).filter(SalesOrder.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Sales order not found")
    if order.status != "draft":
        raise HTTPException(status_code=400, detail=f"Only draft orders can be submitted (current status: {order.status})")

    if current_user.role.name == "salesman" and order.salesman_id != current_user.id:
        raise HTTPException(status_code=403, detail="Salesman can only submit their own orders")

    order.status = "submitted"
    db.commit()
    db.refresh(order)
    return order


def check_stock_availability_for_order(db: Session, order: SalesOrder) -> Dict[str, Any]:
    stock_status = []
    has_shortage = False

    for item in order.items:
        prod = db.query(Product).filter(Product.id == item.product_id).first()
        fg_item = get_finished_goods_inventory_item(db, prod) if prod else None
        
        available = Decimal("0.000")
        if fg_item:
            bal = db.query(StockBalance).filter(StockBalance.inventory_item_id == fg_item.id).with_for_update().first()
            if bal:
                available = Decimal(str(bal.quantity))

        needed = item.ordered_quantity - item.dispatched_quantity
        shortage = max(Decimal("0.000"), needed - available)
        if shortage > 0:
            has_shortage = True

        stock_status.append({
            "product_id": item.product_id,
            "sku": item.product_sku,
            "product_name": item.product_name,
            "ordered_quantity": float(item.ordered_quantity),
            "dispatched_quantity": float(item.dispatched_quantity),
            "needed_quantity": float(needed),
            "available_quantity": float(available),
            "shortage": float(shortage),
            "status": "in_stock" if shortage == 0 else "shortage"
        })

    return {
        "order_id": order.id,
        "order_number": order.order_number,
        "has_shortage": has_shortage,
        "items": stock_status
    }


def approve_sales_order(db: Session, order_id: int, current_user: User, notes: Optional[str] = None) -> SalesOrder:
    if current_user.role.name not in ["owner", "admin"]:
        raise HTTPException(status_code=403, detail="Only Admin or Owner can approve sales orders")

    order = db.query(SalesOrder).filter(SalesOrder.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Sales order not found")
    if order.status not in ["draft", "submitted", "under_review"]:
        raise HTTPException(status_code=400, detail=f"Cannot approve order in '{order.status}' status")

    now = datetime.now(timezone.utc)
    order.status = "approved"
    order.approved_by = current_user.id
    order.approved_at = now

    approval = SalesOrderApproval(
        sales_order_id=order.id,
        approved_by=current_user.id,
        action="approved",
        notes=notes or "Order approved for invoicing and dispatch",
        created_at=now
    )
    db.add(approval)
    db.commit()
    db.refresh(order)
    return order


def reject_sales_order(db: Session, order_id: int, current_user: User, reason: str) -> SalesOrder:
    if current_user.role.name not in ["owner", "admin"]:
        raise HTTPException(status_code=403, detail="Only Admin or Owner can reject sales orders")

    order = db.query(SalesOrder).filter(SalesOrder.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Sales order not found")
    if order.status not in ["draft", "submitted", "under_review"]:
        raise HTTPException(status_code=400, detail=f"Cannot reject order in '{order.status}' status")

    now = datetime.now(timezone.utc)
    order.status = "rejected"
    order.rejection_reason = reason

    approval = SalesOrderApproval(
        sales_order_id=order.id,
        approved_by=current_user.id,
        action="rejected",
        notes=reason,
        created_at=now
    )
    db.add(approval)
    db.commit()
    db.refresh(order)
    return order


# ------------------------------------------------------------
# GST Invoicing & Receivables
# ------------------------------------------------------------

def generate_sales_invoice(db: Session, order_id: int, current_user: User) -> SalesInvoice:
    if current_user.role.name not in ["owner", "admin"]:
        raise HTTPException(status_code=403, detail="Only Admin or Owner can generate GST tax invoices")

    order = db.query(SalesOrder).filter(SalesOrder.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Sales order not found")
    if order.status not in ["approved", "partially_dispatched", "dispatched"]:
        raise HTTPException(status_code=400, detail=f"Cannot generate invoice for order with status '{order.status}'. Order must be approved first.")

    existing_invoice = db.query(SalesInvoice).filter(SalesInvoice.sales_order_id == order.id).first()
    if existing_invoice:
        return existing_invoice

    customer = order.customer
    inv_num = generate_invoice_number(db)
    now = datetime.now(timezone.utc)
    amount_words = number_to_words_inr(order.grand_total)
    is_interstate = is_interstate_supply(customer.state_code)

    invoice = SalesInvoice(
        invoice_number=inv_num,
        sales_order_id=order.id,
        customer_id=customer.id,
        invoice_date=now,
        status="issued",
        seller_name=SELLER_NAME,
        seller_gstin=SELLER_GSTIN,
        seller_address=SELLER_ADDRESS,
        seller_state=SELLER_STATE,
        seller_state_code=SELLER_STATE_CODE,
        buyer_name=customer.name,
        buyer_gstin=customer.gstin,
        buyer_billing_address=order.customer_billing_address,
        buyer_shipping_address=order.customer_shipping_address,
        place_of_supply=order.place_of_supply,
        place_of_supply_state_code=order.place_of_supply_state_code,
        is_interstate=is_interstate,
        subtotal=order.subtotal,
        discount=order.discount,
        taxable_amount=order.taxable_amount,
        cgst_amount=order.cgst_amount,
        sgst_amount=order.sgst_amount,
        igst_amount=order.igst_amount,
        gst_amount=order.gst_amount,
        total_amount=order.grand_total,
        amount_in_words=amount_words,
        payment_terms="Immediate / Net 15",
        pdf_path="",
        created_by=current_user.id,
        created_at=now
    )
    db.add(invoice)
    db.flush()

    invoice_items_payload = []
    for item in order.items:
        inv_item = SalesInvoiceItem(
            invoice_id=invoice.id,
            product_id=item.product_id,
            product_sku=item.product_sku,
            product_name=item.product_name,
            description=item.description,
            hsn_code=item.hsn_code,
            quantity=item.ordered_quantity,
            unit=item.unit,
            unit_price=item.unit_selling_price,
            discount=item.discount,
            taxable_amount=item.taxable_amount,
            gst_rate=item.gst_rate,
            cgst_rate=Decimal("2.50") if not is_interstate else Decimal("0.00"),
            cgst_amount=item.cgst_amount,
            sgst_rate=Decimal("2.50") if not is_interstate else Decimal("0.00"),
            sgst_amount=item.sgst_amount,
            igst_rate=Decimal("5.00") if is_interstate else Decimal("0.00"),
            igst_amount=item.igst_amount,
            tax_amount=item.tax_amount,
            line_total=item.line_total
        )
        db.add(inv_item)
        invoice_items_payload.append({
            "product_sku": item.product_sku,
            "product_name": item.product_name,
            "hsn_code": item.hsn_code,
            "quantity": float(item.ordered_quantity),
            "unit_price": float(item.unit_selling_price),
            "taxable_amount": float(item.taxable_amount),
            "cgst_amount": float(item.cgst_amount),
            "sgst_amount": float(item.sgst_amount),
            "igst_amount": float(item.igst_amount),
            "total_amount": float(item.line_total)
        })

    # Generate PDF
    pdf_data = {
        "invoice_number": inv_num,
        "invoice_date": now.strftime("%Y-%m-%d"),
        "order_number": order.order_number,
        "buyer_name": customer.name,
        "buyer_billing_address": order.customer_billing_address,
        "buyer_gstin": customer.gstin,
        "place_of_supply": order.place_of_supply,
        "taxable_amount": invoice.taxable_amount,
        "cgst_amount": invoice.cgst_amount,
        "sgst_amount": invoice.sgst_amount,
        "igst_amount": invoice.igst_amount,
        "grand_total": invoice.total_amount,
        "amount_in_words": amount_words,
        "items": invoice_items_payload
    }
    pdf_path = generate_invoice_pdf(pdf_data)
    invoice.pdf_path = pdf_path

    # Create Customer Receivable record
    due_days = 30
    due_date = now + timedelta(days=due_days)
    receivable = CustomerReceivable(
        customer_id=customer.id,
        invoice_id=invoice.id,
        invoice_total=invoice.total_amount,
        paid_amount=Decimal("0.00"),
        outstanding_amount=invoice.total_amount,
        payment_status="unpaid",
        due_date=due_date
    )
    db.add(receivable)

    db.commit()
    db.refresh(invoice)
    return invoice


# ------------------------------------------------------------
# Dispatch Management & Real-Time Stock Ledger Deduction
# ------------------------------------------------------------

def create_and_confirm_dispatch(
    db: Session,
    sales_order_id: int,
    dispatch_payload: Dict[str, Any],
    current_user: User
) -> Dispatch:
    if current_user.role.name not in ["owner", "admin", "production"]:
        raise HTTPException(status_code=403, detail="Not authorized to dispatch sales goods")

    order = db.query(SalesOrder).filter(SalesOrder.id == sales_order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Sales order not found")
    if order.status not in ["approved", "partially_dispatched"]:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot dispatch order in '{order.status}' status. Order must be 'approved' or 'partially_dispatched'."
        )

    invoice = db.query(SalesInvoice).filter(SalesInvoice.sales_order_id == order.id).first()

    dsp_num = generate_dispatch_number(db)
    now = datetime.now(timezone.utc)

    dispatch = Dispatch(
        dispatch_number=dsp_num,
        sales_order_id=order.id,
        invoice_id=invoice.id if invoice else None,
        customer_id=order.customer_id,
        dispatch_date=now,
        vehicle_number=dispatch_payload.get("vehicle_number") or "",
        transporter=dispatch_payload.get("transporter_name") or dispatch_payload.get("transporter") or "",
        delivery_reference=dispatch_payload.get("delivery_reference") or "",
        dispatched_by=current_user.id,
        status="confirmed",
        notes=dispatch_payload.get("notes") or "",
        created_at=now
    )
    db.add(dispatch)
    db.flush()

    items_to_dispatch = dispatch_payload.get("items", [])
    if not items_to_dispatch:
        items_to_dispatch = [
            {"product_id": it.product_id, "quantity": float(it.ordered_quantity - it.dispatched_quantity)}
            for it in order.items if (it.ordered_quantity - it.dispatched_quantity) > 0
        ]

    for item_data in items_to_dispatch:
        prod_id = item_data.get("product_id")
        qty_to_dispatch = Decimal(str(item_data.get("quantity", 0)))
        if qty_to_dispatch <= 0:
            continue

        order_item = next((it for it in order.items if it.product_id == prod_id), None)
        if not order_item:
            raise HTTPException(status_code=400, detail=f"Product ID {prod_id} is not in this sales order")

        remaining_ordered = order_item.ordered_quantity - order_item.dispatched_quantity
        if qty_to_dispatch > remaining_ordered:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot dispatch {qty_to_dispatch} units for {order_item.product_name}. Remaining order quantity is {remaining_ordered}."
            )

        product = db.query(Product).filter(Product.id == prod_id).first()
        fg_item = get_finished_goods_inventory_item(db, product)
        if not fg_item:
            raise HTTPException(status_code=400, detail=f"No Finished Goods inventory item linked for product {product.sku}")

        bal = db.query(StockBalance).filter(StockBalance.inventory_item_id == fg_item.id).with_for_update().first()
        current_stock = Decimal(str(bal.quantity)) if bal else Decimal("0.000")

        if qty_to_dispatch > current_stock:
            shortage = qty_to_dispatch - current_stock
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient inventory for {product.name} ({product.sku}). Available stock: {current_stock:g}, Requested: {qty_to_dispatch:g}, Shortage: {shortage:g}. Please reduce dispatch quantity or execute a production run."
            )

        unit_cost = (bal.avg_cost if bal and bal.avg_cost > 0 else (fg_item.opening_unit_cost or Decimal("0.00"))).quantize(Decimal("0.01"))

        disp_item = DispatchItem(
            dispatch_id=dispatch.id,
            product_id=product.id,
            inventory_item_id=fg_item.id,
            quantity=qty_to_dispatch,
            unit=product.unit or "Packet",
            unit_cost=unit_cost,
            notes=dispatch_payload.get("notes") or ""
        )
        db.add(disp_item)

        # Post to StockLedger (OUT) with duplicate-posting guard
        post_stock_movement(
            db,
            inventory_item_id=fg_item.id,
            movement_type="OUT",
            quantity_delta=-qty_to_dispatch,
            unit_cost=unit_cost,
            source_type="sales_dispatch",
            source_id=str(dispatch.id),
            notes=dispatch.dispatch_number,
            created_by=current_user.id,
            allow_duplicate=False,
        )

        # Update StockBalance
        if not bal:
            bal = StockBalance(
                inventory_item_id=fg_item.id,
                quantity=Decimal("0.000"),
                avg_cost=unit_cost,
                updated_at=now
            )
            db.add(bal)
        bal.quantity -= qty_to_dispatch
        bal.updated_at = now

        order_item.dispatched_quantity += qty_to_dispatch

    all_dispatched = all(
        (it.dispatched_quantity >= it.ordered_quantity) for it in order.items
    )
    if all_dispatched:
        order.status = "dispatched"
    else:
        order.status = "partially_dispatched"

    db.commit()
    db.refresh(dispatch)
    db.refresh(order)
    return dispatch


# ------------------------------------------------------------
# Receivables & Payment Collections
# ------------------------------------------------------------

def record_customer_payment(
    db: Session,
    receivable_id: int,
    payment_amount: Decimal,
    payment_mode: str,
    reference_note: Optional[str],
    current_user: User
) -> CustomerReceivable:
    if current_user.role.name not in ["owner", "admin", "accountant"]:
        raise HTTPException(status_code=403, detail="Not authorized to record customer payments")

    rec = db.query(CustomerReceivable).filter(CustomerReceivable.id == receivable_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Customer receivable record not found")

    if payment_amount <= 0:
        raise HTTPException(status_code=400, detail="Payment amount must be greater than zero")

    if payment_amount > rec.outstanding_amount:
        raise HTTPException(
            status_code=400,
            detail=f"Payment amount (INR {payment_amount}) exceeds outstanding amount (INR {rec.outstanding_amount})"
        )

    rec.paid_amount += payment_amount
    rec.outstanding_amount -= payment_amount

    if rec.outstanding_amount <= Decimal("0.00"):
        rec.payment_status = "paid"
    else:
        rec.payment_status = "partially_paid"

    db.commit()
    db.refresh(rec)
    return rec


# ------------------------------------------------------------
# Sales Analytics & Dashboard Metrics
# ------------------------------------------------------------

def get_sales_dashboard_metrics(db: Session) -> Dict[str, Any]:
    today = datetime.now(timezone.utc).date()
    start_of_month = today.replace(day=1)

    total_sales = db.query(func.coalesce(func.sum(SalesInvoice.total_amount), Decimal("0.00"))).scalar()
    month_sales = db.query(func.coalesce(func.sum(SalesInvoice.total_amount), Decimal("0.00"))).filter(
        func.date(SalesInvoice.invoice_date) >= start_of_month
    ).scalar()

    orders = db.query(SalesOrder).all()
    order_counts = {
        "total": len(orders),
        "draft": sum(1 for o in orders if o.status == "draft"),
        "submitted": sum(1 for o in orders if o.status == "submitted"),
        "approved": sum(1 for o in orders if o.status == "approved"),
        "partially_dispatched": sum(1 for o in orders if o.status == "partially_dispatched"),
        "dispatched": sum(1 for o in orders if o.status == "dispatched"),
        "rejected": sum(1 for o in orders if o.status == "rejected"),
    }

    total_receivable = db.query(func.coalesce(func.sum(CustomerReceivable.outstanding_amount), Decimal("0.00"))).scalar()
    total_collected = db.query(func.coalesce(func.sum(CustomerReceivable.paid_amount), Decimal("0.00"))).scalar()

    intra_tax = db.query(
        func.coalesce(func.sum(SalesInvoice.cgst_amount + SalesInvoice.sgst_amount), Decimal("0.00"))
    ).scalar()
    inter_tax = db.query(
        func.coalesce(func.sum(SalesInvoice.igst_amount), Decimal("0.00"))
    ).scalar()

    top_items = db.query(
        SalesOrderItem.product_name,
        func.sum(SalesOrderItem.ordered_quantity).label("total_qty"),
        func.sum(SalesOrderItem.line_total).label("total_revenue")
    ).group_by(SalesOrderItem.product_name).order_by(func.sum(SalesOrderItem.line_total).desc()).limit(5).all()

    top_products_list = [
        {"name": row[0], "quantity": float(row[1]), "revenue": float(row[2])}
        for row in top_items
    ]

    return {
        "total_sales_revenue": float(total_sales),
        "month_sales_revenue": float(month_sales),
        "total_receivables_outstanding": float(total_receivable),
        "total_receivables_collected": float(total_collected),
        "order_counts": order_counts,
        "tax_breakdown": {
            "intra_state_gst": float(intra_tax),
            "inter_state_igst": float(inter_tax)
        },
        "top_selling_products": top_products_list
    }
