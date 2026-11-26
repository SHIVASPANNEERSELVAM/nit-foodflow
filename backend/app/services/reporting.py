"""Phase 6: Centralized GST, Financial, Operational & Audit Reporting Engine."""

import json
from datetime import datetime, date, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import desc, asc
from sqlalchemy.orm import Session, joinedload

from app.models import (
    User,
    Role,
    Customer,
    Supplier,
    Product,
    InventoryItem,
    StockBalance,
    StockLedger,
    Purchase,
    PurchaseItem,
    ProductionWorkOrder,
    ProductionRun,
    ProductionMaterialIssue,
    ProductionMaterialConsumption,
    ProductionExpense,
    ProductionFinishedGoodsReceipt,
    ProductionVariance,
    ProductionCostSummary,
    SalesOrder,
    SalesOrderItem,
    SalesInvoice,
    SalesInvoiceItem,
    Dispatch,
    CustomerReceivable,
    CustomerPayment,
    PaymentAllocation,
    AuditLog,
)
from app.services.gst import SELLER_STATE_CODE
from app.services.payments import get_receivables_summary_metrics, get_receivables_ageing_report


SENSITIVE_KEYS = {"password", "password_hash", "token", "access_token", "secret", "jwt"}


def _q2(val: Any) -> Decimal:
    return Decimal(str(val or "0")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _q3(val: Any) -> Decimal:
    return Decimal(str(val or "0")).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def _q4(val: Any) -> Decimal:
    return Decimal(str(val or "0")).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def resolve_date_range(
    date_preset: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Tuple[Optional[datetime], Optional[datetime], str]:
    """
    Resolves date preset or custom ISO dates into naive UTC start/end datetimes
    and a human-readable period label.
    """
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    today = now.date()
    preset = (date_preset or "").strip().lower()

    def _bounds(d1: date, d2: date) -> Tuple[datetime, datetime]:
        return (
            datetime(d1.year, d1.month, d1.day, 0, 0, 0),
            datetime(d2.year, d2.month, d2.day, 23, 59, 59, 999999),
        )

    if preset == "today":
        s, e = _bounds(today, today)
        return s, e, f"Today ({today.isoformat()})"

    if preset == "yesterday":
        y = today - timedelta(days=1)
        s, e = _bounds(y, y)
        return s, e, f"Yesterday ({y.isoformat()})"

    if preset == "this_week":
        start_w = today - timedelta(days=today.weekday())
        s, e = _bounds(start_w, today)
        return s, e, f"This Week ({start_w.isoformat()} to {today.isoformat()})"

    if preset == "this_month":
        start_m = date(today.year, today.month, 1)
        s, e = _bounds(start_m, today)
        return s, e, f"This Month ({start_m.isoformat()} to {today.isoformat()})"

    if preset == "previous_month":
        first_this = date(today.year, today.month, 1)
        last_prev = first_this - timedelta(days=1)
        first_prev = date(last_prev.year, last_prev.month, 1)
        s, e = _bounds(first_prev, last_prev)
        return s, e, f"Previous Month ({first_prev.isoformat()} to {last_prev.isoformat()})"

    if preset == "this_financial_year":
        fy_year = today.year if today.month >= 4 else today.year - 1
        fy_start = date(fy_year, 4, 1)
        fy_end = date(fy_year + 1, 3, 31)
        s, e = _bounds(fy_start, min(today, fy_end))
        return s, e, f"FY {fy_year}-{str(fy_year + 1)[-2:]} ({fy_start.isoformat()} to {min(today, fy_end).isoformat()})"

    if preset == "previous_financial_year":
        fy_year = (today.year if today.month >= 4 else today.year - 1) - 1
        fy_start = date(fy_year, 4, 1)
        fy_end = date(fy_year + 1, 3, 31)
        s, e = _bounds(fy_start, fy_end)
        return s, e, f"Previous FY {fy_year}-{str(fy_year + 1)[-2:]} ({fy_start.isoformat()} to {fy_end.isoformat()})"

    # Custom or explicit start/end dates
    s_dt: Optional[datetime] = None
    e_dt: Optional[datetime] = None
    if start_date:
        try:
            d1 = date.fromisoformat(start_date[:10])
            s_dt = datetime(d1.year, d1.month, d1.day, 0, 0, 0)
        except ValueError:
            pass
    if end_date:
        try:
            d2 = date.fromisoformat(end_date[:10])
            e_dt = datetime(d2.year, d2.month, d2.day, 23, 59, 59, 999999)
        except ValueError:
            pass

    if s_dt or e_dt:
        lbl = f"{s_dt.date().isoformat() if s_dt else 'Beginning'} to {e_dt.date().isoformat() if e_dt else 'Present'}"
        return s_dt, e_dt, lbl

    return None, None, "All Time"


def _paginate(items: List[Any], page: int = 1, page_size: int = 50) -> Dict[str, Any]:
    total = len(items)
    page = max(1, page)
    page_size = max(1, min(500, page_size))
    start = (page - 1) * page_size
    end = start + page_size
    return {
        "items": items[start:end],
        "total_count": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }


def _apply_date_filter(query, column, s_dt: Optional[datetime], e_dt: Optional[datetime]):
    if s_dt:
        query = query.filter(column >= s_dt)
    if e_dt:
        query = query.filter(column <= e_dt)
    return query


# ============================================================
# 1. GST REPORTING ENGINE
# ============================================================

def get_gst_outward_report(
    db: Session,
    date_preset: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    customer_id: Optional[int] = None,
    gst_type: Optional[str] = None,  # intra, inter
    invoice_status: Optional[str] = None,
    page: int = 1,
    page_size: int = 100,
) -> Dict[str, Any]:
    s_dt, e_dt, period_label = resolve_date_range(date_preset, start_date, end_date)
    query = (
        db.query(SalesInvoice)
        .options(joinedload(SalesInvoice.customer), joinedload(SalesInvoice.items))
        .filter(SalesInvoice.status != "cancelled")
    )
    query = _apply_date_filter(query, SalesInvoice.invoice_date, s_dt, e_dt)
    if customer_id:
        query = query.filter(SalesInvoice.customer_id == customer_id)
    if gst_type == "intra":
        query = query.filter(SalesInvoice.is_interstate.is_(False))
    elif gst_type == "inter":
        query = query.filter(SalesInvoice.is_interstate.is_(True))
    if invoice_status:
        query = query.filter(SalesInvoice.status == invoice_status)

    invoices = query.order_by(desc(SalesInvoice.invoice_date), desc(SalesInvoice.id)).all()

    rows: List[Dict[str, Any]] = []
    intra_totals = {"taxable": Decimal("0"), "cgst": Decimal("0"), "sgst": Decimal("0"), "igst": Decimal("0"), "total": Decimal("0"), "count": 0}
    inter_totals = {"taxable": Decimal("0"), "cgst": Decimal("0"), "sgst": Decimal("0"), "igst": Decimal("0"), "total": Decimal("0"), "count": 0}
    b2b_registered = {"taxable": Decimal("0"), "tax": Decimal("0"), "total": Decimal("0"), "count": 0}
    b2c_unregistered = {"taxable": Decimal("0"), "tax": Decimal("0"), "total": Decimal("0"), "count": 0}
    rate_wise: Dict[str, Dict[str, Any]] = {}
    customer_wise: Dict[int, Dict[str, Any]] = {}
    hsn_wise: Dict[str, Dict[str, Any]] = {}
    missing_gstin_customers: set = set()

    for inv in invoices:
        cust = inv.customer
        cust_gstin = (inv.buyer_gstin or (cust.gstin if cust else None) or "").strip() or None
        if not cust_gstin:
            missing_gstin_customers.add(inv.buyer_name)

        bucket = inter_totals if inv.is_interstate else intra_totals
        bucket["taxable"] += inv.taxable_amount
        bucket["cgst"] += inv.cgst_amount
        bucket["sgst"] += inv.sgst_amount
        bucket["igst"] += inv.igst_amount
        bucket["total"] += inv.total_amount
        bucket["count"] += 1

        reg_bucket = b2b_registered if cust_gstin else b2c_unregistered
        reg_bucket["taxable"] += inv.taxable_amount
        reg_bucket["tax"] += inv.gst_amount
        reg_bucket["total"] += inv.total_amount
        reg_bucket["count"] += 1

        if inv.customer_id not in customer_wise:
            customer_wise[inv.customer_id] = {
                "customer_id": inv.customer_id,
                "customer_name": inv.buyer_name,
                "gstin": cust_gstin or "Unregistered",
                "state": inv.place_of_supply,
                "invoice_count": 0,
                "taxable_value": Decimal("0"),
                "cgst": Decimal("0"),
                "sgst": Decimal("0"),
                "igst": Decimal("0"),
                "total": Decimal("0"),
            }
        cw = customer_wise[inv.customer_id]
        cw["invoice_count"] += 1
        cw["taxable_value"] += inv.taxable_amount
        cw["cgst"] += inv.cgst_amount
        cw["sgst"] += inv.sgst_amount
        cw["igst"] += inv.igst_amount
        cw["total"] += inv.total_amount

        for item in inv.items:
            rows.append({
                "invoice_id": inv.id,
                "invoice_number": inv.invoice_number,
                "invoice_date": inv.invoice_date.isoformat(),
                "customer_id": inv.customer_id,
                "customer_name": inv.buyer_name,
                "customer_gstin": cust_gstin,
                "customer_state": cust.state if cust else inv.place_of_supply,
                "place_of_supply": f"{inv.place_of_supply} ({inv.place_of_supply_state_code})",
                "supply_type": "Inter-State" if inv.is_interstate else "Intra-State",
                "hsn_code": item.hsn_code,
                "product_name": item.product_name,
                "quantity": float(item.quantity),
                "taxable_value": float(_q2(item.taxable_amount)),
                "gst_rate": float(_q2(item.gst_rate)),
                "cgst": float(_q2(item.cgst_amount)),
                "sgst": float(_q2(item.sgst_amount)),
                "igst": float(_q2(item.igst_amount)),
                "invoice_total": float(_q2(item.line_total)),
                "invoice_status": inv.status,
            })

            rk = f"{_q2(item.gst_rate)}%"
            if rk not in rate_wise:
                rate_wise[rk] = {"gst_rate": rk, "taxable_value": Decimal("0"), "cgst": Decimal("0"), "sgst": Decimal("0"), "igst": Decimal("0"), "total_tax": Decimal("0")}
            rate_wise[rk]["taxable_value"] += item.taxable_amount
            rate_wise[rk]["cgst"] += item.cgst_amount
            rate_wise[rk]["sgst"] += item.sgst_amount
            rate_wise[rk]["igst"] += item.igst_amount
            rate_wise[rk]["total_tax"] += item.tax_amount

            hk = item.hsn_code or "UNSPECIFIED"
            if hk not in hsn_wise:
                hsn_wise[hk] = {"hsn_code": hk, "total_quantity": Decimal("0"), "taxable_value": Decimal("0"), "cgst": Decimal("0"), "sgst": Decimal("0"), "igst": Decimal("0"), "total_tax": Decimal("0"), "total_value": Decimal("0")}
            hsn_wise[hk]["total_quantity"] += item.quantity
            hsn_wise[hk]["taxable_value"] += item.taxable_amount
            hsn_wise[hk]["cgst"] += item.cgst_amount
            hsn_wise[hk]["sgst"] += item.sgst_amount
            hsn_wise[hk]["igst"] += item.igst_amount
            hsn_wise[hk]["total_tax"] += item.tax_amount
            hsn_wise[hk]["total_value"] += item.line_total

    paged = _paginate(rows, page, page_size)
    return {
        "report_name": "Outward Supply & GSTR-1 Support Summary",
        "disclaimer": "Management and GST compliance-support report only. Not an officially filed GST return.",
        "period": period_label,
        "summary": {
            "total_invoices": len(invoices),
            "total_taxable_value": float(_q2(intra_totals["taxable"] + inter_totals["taxable"])),
            "total_cgst": float(_q2(intra_totals["cgst"] + inter_totals["cgst"])),
            "total_sgst": float(_q2(intra_totals["sgst"] + inter_totals["sgst"])),
            "total_igst": float(_q2(intra_totals["igst"] + inter_totals["igst"])),
            "total_output_gst": float(_q2(intra_totals["cgst"] + intra_totals["sgst"] + inter_totals["igst"])),
            "grand_total": float(_q2(intra_totals["total"] + inter_totals["total"])),
        },
        "intra_vs_inter": {
            "intra_state": {k: float(_q2(v)) if isinstance(v, Decimal) else v for k, v in intra_totals.items()},
            "inter_state": {k: float(_q2(v)) if isinstance(v, Decimal) else v for k, v in inter_totals.items()},
        },
        "gstr1_style": {
            "registered_b2b": {k: float(_q2(v)) if isinstance(v, Decimal) else v for k, v in b2b_registered.items()},
            "unregistered_b2c": {k: float(_q2(v)) if isinstance(v, Decimal) else v for k, v in b2c_unregistered.items()},
            "credit_notes_count": 0,
            "credit_notes_value": 0.0,
            "missing_gstin_customers": sorted(list(missing_gstin_customers)),
        },
        "tax_rate_wise": [
            {k: float(_q2(v)) if isinstance(v, Decimal) else v for k, v in r.items()}
            for r in rate_wise.values()
        ],
        "customer_wise": [
            {k: float(_q2(v)) if isinstance(v, Decimal) else v for k, v in c.items()}
            for c in customer_wise.values()
        ],
        "hsn_wise": [
            {k: float(_q2(v)) if isinstance(v, Decimal) else v for k, v in h.items()}
            for h in hsn_wise.values()
        ],
        **paged,
    }


def get_gst_inward_report(
    db: Session,
    date_preset: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    supplier_id: Optional[int] = None,
    page: int = 1,
    page_size: int = 100,
) -> Dict[str, Any]:
    s_dt, e_dt, period_label = resolve_date_range(date_preset, start_date, end_date)
    query = (
        db.query(Purchase)
        .options(joinedload(Purchase.supplier), joinedload(Purchase.items))
        .filter(Purchase.status == "confirmed")
    )
    query = _apply_date_filter(query, Purchase.purchase_date, s_dt, e_dt)
    if supplier_id:
        query = query.filter(Purchase.supplier_id == supplier_id)

    purchases = query.order_by(desc(Purchase.purchase_date), desc(Purchase.id)).all()

    rows: List[Dict[str, Any]] = []
    total_taxable = Decimal("0")
    total_cgst = Decimal("0")
    total_sgst = Decimal("0")
    total_igst = Decimal("0")
    total_recorded_tax = Decimal("0")
    total_purchase_value = Decimal("0")
    warnings: List[str] = []
    missing_gstin_count = 0

    for p in purchases:
        sup = p.supplier
        sup_gstin = (sup.gstin if sup else None) or None
        if not sup_gstin:
            missing_gstin_count += 1

        # Determine intra vs inter-state based on supplier GSTIN prefix or state
        sup_state = (sup.state if sup else "") or ""
        is_inter = False
        if sup_gstin and len(sup_gstin) >= 2:
            is_inter = sup_gstin[:2] != SELLER_STATE_CODE
        elif sup_state and sup_state.strip().lower() != "tamil nadu":
            is_inter = True

        if is_inter:
            in_cgst = Decimal("0.00")
            in_sgst = Decimal("0.00")
            in_igst = _q2(p.tax_amount)
        else:
            in_cgst = _q2(p.tax_amount / Decimal("2"))
            in_sgst = _q2(p.tax_amount - in_cgst)
            in_igst = Decimal("0.00")

        total_taxable += p.subtotal
        total_cgst += in_cgst
        total_sgst += in_sgst
        total_igst += in_igst
        total_recorded_tax += p.tax_amount
        total_purchase_value += p.total_amount

        rows.append({
            "purchase_id": p.id,
            "purchase_number": p.purchase_number,
            "supplier_invoice_no": p.supplier_invoice_no or "N/A",
            "purchase_date": p.purchase_date.isoformat(),
            "supplier_id": p.supplier_id,
            "supplier_name": sup.name if sup else "Unknown",
            "supplier_gstin": sup_gstin,
            "supplier_state": sup_state or "Unspecified",
            "supply_type": "Inter-State" if is_inter else "Intra-State",
            "taxable_value": float(_q2(p.subtotal)),
            "input_cgst": float(in_cgst),
            "input_sgst": float(in_sgst),
            "input_igst": float(in_igst),
            "recorded_tax_amount": float(_q2(p.tax_amount)),
            "total_amount": float(_q2(p.total_amount)),
            "itc_eligibility_note": "GSTIN Missing — ITC Verification Required" if not sup_gstin else "Recorded Tax (Verify GSTR-2B for ITC)",
        })

    if missing_gstin_count > 0:
        warnings.append(f"{missing_gstin_count} confirmed purchase(s) are from suppliers without a recorded GSTIN; ITC eligibility cannot be assumed.")

    paged = _paginate(rows, page, page_size)
    return {
        "report_name": "Inward Purchase & Recorded Input Tax Summary",
        "disclaimer": "Recorded input tax is based on supplier purchase entries and does NOT represent verified/eligible Input Tax Credit (ITC) without GSTR-2B matching.",
        "period": period_label,
        "summary": {
            "total_confirmed_purchases": len(purchases),
            "taxable_purchase_value": float(_q2(total_taxable)),
            "input_cgst": float(_q2(total_cgst)),
            "input_sgst": float(_q2(total_sgst)),
            "input_igst": float(_q2(total_igst)),
            "recorded_input_tax": float(_q2(total_recorded_tax)),
            "eligible_itc_verified": 0.0,
            "total_purchase_value": float(_q2(total_purchase_value)),
        },
        "warnings": warnings,
        **paged,
    }


def get_gst_liability_report(
    db: Session,
    date_preset: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Dict[str, Any]:
    outward = get_gst_outward_report(db, date_preset=date_preset, start_date=start_date, end_date=end_date, page=1, page_size=500)
    return {
        "report_name": "GST Output Liability Summary",
        "disclaimer": outward["disclaimer"],
        "period": outward["period"],
        "output_cgst": outward["summary"]["total_cgst"],
        "output_sgst": outward["summary"]["total_sgst"],
        "output_igst": outward["summary"]["total_igst"],
        "total_output_gst": outward["summary"]["total_output_gst"],
        "total_taxable_outward": outward["summary"]["total_taxable_value"],
        "tax_rate_wise": outward["tax_rate_wise"],
    }


def get_gst_hsn_summary(
    db: Session,
    date_preset: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Dict[str, Any]:
    outward = get_gst_outward_report(db, date_preset=date_preset, start_date=start_date, end_date=end_date, page=1, page_size=500)
    return {
        "report_name": "HSN-Wise Outward Supply Summary",
        "period": outward["period"],
        "items": outward["hsn_wise"],
        "total_count": len(outward["hsn_wise"]),
    }


def get_gst_reconciliation(
    db: Session,
    date_preset: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Dict[str, Any]:
    s_dt, e_dt, period_label = resolve_date_range(date_preset, start_date, end_date)
    outward = get_gst_outward_report(db, date_preset=date_preset, start_date=start_date, end_date=end_date, page=1, page_size=500)
    inward = get_gst_inward_report(db, date_preset=date_preset, start_date=start_date, end_date=end_date, page=1, page_size=500)

    out_tax = _q2(outward["summary"]["total_output_gst"])
    in_tax = _q2(inward["summary"]["recorded_input_tax"])
    net_position = _q2(out_tax - in_tax)

    # Check invoice component discrepancies
    inv_q = db.query(SalesInvoice).filter(SalesInvoice.status != "cancelled")
    inv_q = _apply_date_filter(inv_q, SalesInvoice.invoice_date, s_dt, e_dt)
    discrepancies: List[Dict[str, Any]] = []
    for inv in inv_q.all():
        comp_sum = _q2(inv.taxable_amount + inv.cgst_amount + inv.sgst_amount + inv.igst_amount)
        diff = _q2(inv.total_amount - comp_sum)
        if diff != Decimal("0.00"):
            discrepancies.append({
                "invoice_number": inv.invoice_number,
                "invoice_total": float(inv.total_amount),
                "component_sum": float(comp_sum),
                "difference": float(diff),
            })

    warnings = list(inward["warnings"])
    if outward["gstr1_style"]["missing_gstin_customers"]:
        warnings.append(
            f"{len(outward['gstr1_style']['missing_gstin_customers'])} customer(s) in outward invoices do not have a GSTIN recorded (treated as B2C/Unregistered)."
        )
    if discrepancies:
        warnings.append(f"{len(discrepancies)} invoice(s) have a mismatch between total_amount and taxable+tax components.")

    return {
        "report_name": "GST Tax Reconciliation Summary",
        "disclaimer": "Indicative management reconciliation comparing Output GST against Recorded Purchase Input Tax. Not an official GST return or verified ITC ledger.",
        "period": period_label,
        "output_tax": {
            "cgst": outward["summary"]["total_cgst"],
            "sgst": outward["summary"]["total_sgst"],
            "igst": outward["summary"]["total_igst"],
            "total": float(out_tax),
        },
        "recorded_input_tax": {
            "cgst": inward["summary"]["input_cgst"],
            "sgst": inward["summary"]["input_sgst"],
            "igst": inward["summary"]["input_igst"],
            "total": float(in_tax),
        },
        "potential_net_tax_position": float(net_position),
        "missing_tax_info": {
            "customers_without_gstin": outward["gstr1_style"]["missing_gstin_customers"],
            "purchases_without_gstin_count": sum(1 for r in inward["items"] if not r["supplier_gstin"]),
        },
        "invoice_component_discrepancies": discrepancies,
        "warnings": warnings,
    }


# ============================================================
# 2. SALES REGISTER ENGINE
# ============================================================

def get_sales_register(
    db: Session,
    date_preset: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    customer_id: Optional[int] = None,
    product_id: Optional[int] = None,
    invoice_status: Optional[str] = None,
    payment_status: Optional[str] = None,
    gst_type: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 50,
) -> Dict[str, Any]:
    s_dt, e_dt, period_label = resolve_date_range(date_preset, start_date, end_date)
    query = (
        db.query(SalesInvoice)
        .options(
            joinedload(SalesInvoice.customer),
            joinedload(SalesInvoice.order).joinedload(SalesOrder.salesman),
            joinedload(SalesInvoice.items),
            joinedload(SalesInvoice.receivable),
        )
        .filter(SalesInvoice.status != "cancelled")
    )
    query = _apply_date_filter(query, SalesInvoice.invoice_date, s_dt, e_dt)
    if customer_id:
        query = query.filter(SalesInvoice.customer_id == customer_id)
    if invoice_status:
        query = query.filter(SalesInvoice.status == invoice_status)
    if gst_type == "intra":
        query = query.filter(SalesInvoice.is_interstate.is_(False))
    elif gst_type == "inter":
        query = query.filter(SalesInvoice.is_interstate.is_(True))

    invoices = query.order_by(desc(SalesInvoice.invoice_date), desc(SalesInvoice.id)).all()

    rows: List[Dict[str, Any]] = []
    seen_inv_ids: set = set()
    totals = {
        "quantity": Decimal("0"),
        "discount": Decimal("0"),
        "taxable_amount": Decimal("0"),
        "cgst": Decimal("0"),
        "sgst": Decimal("0"),
        "igst": Decimal("0"),
        "invoice_total": Decimal("0"),
        "paid_amount": Decimal("0"),
        "outstanding_amount": Decimal("0"),
    }

    for inv in invoices:
        rec = inv.receivable
        pay_status = rec.payment_status if rec else "unpaid"
        if payment_status and pay_status != payment_status:
            continue

        order = inv.order
        salesman_name = order.salesman.full_name if (order and order.salesman) else "System"
        dispatch_status = order.status if order else "pending"

        inv_paid = rec.paid_amount if rec else Decimal("0.00")
        inv_outstanding = rec.outstanding_amount if rec else inv.total_amount

        for item in inv.items:
            if product_id and item.product_id != product_id:
                continue
            if search:
                s = search.strip().lower()
                haystack = f"{inv.invoice_number} {order.order_number if order else ''} {inv.buyer_name} {item.product_name} {salesman_name}".lower()
                if s not in haystack:
                    continue

            rows.append({
                "invoice_id": inv.id,
                "invoice_number": inv.invoice_number,
                "invoice_date": inv.invoice_date.isoformat(),
                "order_number": order.order_number if order else "N/A",
                "customer_id": inv.customer_id,
                "customer_name": inv.buyer_name,
                "salesman": salesman_name,
                "product_id": item.product_id,
                "product_name": item.product_name,
                "hsn_code": item.hsn_code,
                "quantity": float(item.quantity),
                "unit_selling_price": float(_q2(item.unit_price)),
                "discount": float(_q2(item.discount)),
                "taxable_amount": float(_q2(item.taxable_amount)),
                "cgst": float(_q2(item.cgst_amount)),
                "sgst": float(_q2(item.sgst_amount)),
                "igst": float(_q2(item.igst_amount)),
                "line_total": float(_q2(item.line_total)),
                "invoice_total": float(_q2(inv.total_amount)),
                "paid_amount": float(_q2(inv_paid)),
                "outstanding_amount": float(_q2(inv_outstanding)),
                "invoice_status": inv.status,
                "payment_status": pay_status,
                "dispatch_status": dispatch_status,
            })

            totals["quantity"] += item.quantity
            totals["discount"] += item.discount
            totals["taxable_amount"] += item.taxable_amount
            totals["cgst"] += item.cgst_amount
            totals["sgst"] += item.sgst_amount
            totals["igst"] += item.igst_amount

            if inv.id not in seen_inv_ids:
                seen_inv_ids.add(inv.id)
                totals["invoice_total"] += inv.total_amount
                totals["paid_amount"] += inv_paid
                totals["outstanding_amount"] += inv_outstanding

    paged = _paginate(rows, page, page_size)
    return {
        "report_name": "Sales Register (Invoiced Sales)",
        "period": period_label,
        "totals": {k: float(_q2(v)) for k, v in totals.items()},
        "invoice_count": len(seen_inv_ids),
        **paged,
    }


def get_sales_summary(
    db: Session,
    date_preset: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    customer_id: Optional[int] = None,
) -> Dict[str, Any]:
    s_dt, e_dt, period_label = resolve_date_range(date_preset, start_date, end_date)
    inv_q = (
        db.query(SalesInvoice)
        .options(joinedload(SalesInvoice.order).joinedload(SalesOrder.salesman), joinedload(SalesInvoice.items), joinedload(SalesInvoice.receivable))
        .filter(SalesInvoice.status != "cancelled")
    )
    inv_q = _apply_date_filter(inv_q, SalesInvoice.invoice_date, s_dt, e_dt)
    if customer_id:
        inv_q = inv_q.filter(SalesInvoice.customer_id == customer_id)

    invoices = inv_q.order_by(asc(SalesInvoice.invoice_date)).all()

    monthly: Dict[str, Dict[str, Any]] = {}
    daily: Dict[str, Dict[str, Any]] = {}
    salesman_wise: Dict[str, Dict[str, Any]] = {}
    customer_wise: Dict[int, Dict[str, Any]] = {}
    product_wise: Dict[int, Dict[str, Any]] = {}
    tax_rate_wise: Dict[str, Dict[str, Any]] = {}

    total_invoiced = Decimal("0")
    total_taxable = Decimal("0")
    total_gst = Decimal("0")
    total_collected = Decimal("0")
    total_outstanding = Decimal("0")

    for inv in invoices:
        total_invoiced += inv.total_amount
        total_taxable += inv.taxable_amount
        total_gst += inv.gst_amount
        paid = inv.receivable.paid_amount if inv.receivable else Decimal("0.00")
        outst = inv.receivable.outstanding_amount if inv.receivable else inv.total_amount
        total_collected += paid
        total_outstanding += outst

        m_key = inv.invoice_date.strftime("%Y-%m")
        if m_key not in monthly:
            monthly[m_key] = {"month": m_key, "invoiced": Decimal("0"), "taxable": Decimal("0"), "gst": Decimal("0"), "invoices": 0}
        monthly[m_key]["invoiced"] += inv.total_amount
        monthly[m_key]["taxable"] += inv.taxable_amount
        monthly[m_key]["gst"] += inv.gst_amount
        monthly[m_key]["invoices"] += 1

        d_key = inv.invoice_date.strftime("%Y-%m-%d")
        if d_key not in daily:
            daily[d_key] = {"date": d_key, "invoiced": Decimal("0"), "invoices": 0}
        daily[d_key]["invoiced"] += inv.total_amount
        daily[d_key]["invoices"] += 1

        sm = inv.order.salesman.full_name if (inv.order and inv.order.salesman) else "Direct / Admin"
        if sm not in salesman_wise:
            salesman_wise[sm] = {"salesman": sm, "invoices": 0, "taxable": Decimal("0"), "total": Decimal("0")}
        salesman_wise[sm]["invoices"] += 1
        salesman_wise[sm]["taxable"] += inv.taxable_amount
        salesman_wise[sm]["total"] += inv.total_amount

        if inv.customer_id not in customer_wise:
            customer_wise[inv.customer_id] = {"customer_id": inv.customer_id, "customer_name": inv.buyer_name, "invoices": 0, "taxable": Decimal("0"), "gst": Decimal("0"), "total": Decimal("0"), "paid": Decimal("0"), "outstanding": Decimal("0")}
        cw = customer_wise[inv.customer_id]
        cw["invoices"] += 1
        cw["taxable"] += inv.taxable_amount
        cw["gst"] += inv.gst_amount
        cw["total"] += inv.total_amount
        cw["paid"] += paid
        cw["outstanding"] += outst

        for it in inv.items:
            if it.product_id not in product_wise:
                product_wise[it.product_id] = {"product_id": it.product_id, "product_name": it.product_name, "sku": it.product_sku, "quantity": Decimal("0"), "taxable": Decimal("0"), "gst": Decimal("0"), "total": Decimal("0")}
            pw = product_wise[it.product_id]
            pw["quantity"] += it.quantity
            pw["taxable"] += it.taxable_amount
            pw["gst"] += it.tax_amount
            pw["total"] += it.line_total

            rk = f"{_q2(it.gst_rate)}%"
            if rk not in tax_rate_wise:
                tax_rate_wise[rk] = {"gst_rate": rk, "taxable": Decimal("0"), "gst": Decimal("0"), "total": Decimal("0")}
            tax_rate_wise[rk]["taxable"] += it.taxable_amount
            tax_rate_wise[rk]["gst"] += it.tax_amount
            tax_rate_wise[rk]["total"] += it.line_total

    # Separate order & dispatch aggregates (non-draft orders)
    ord_q = db.query(SalesOrder).filter(SalesOrder.status.notin_(["draft", "rejected", "cancelled"]))
    ord_q = _apply_date_filter(ord_q, SalesOrder.order_date, s_dt, e_dt)
    orders_total = sum((o.grand_total for o in ord_q.all()), Decimal("0"))

    def _conv(d_list):
        return [{k: float(_q2(v)) if isinstance(v, Decimal) else v for k, v in row.items()} for row in d_list]

    top_customers = sorted(_conv(customer_wise.values()), key=lambda x: x["total"], reverse=True)
    top_products = sorted(_conv(product_wise.values()), key=lambda x: x["total"], reverse=True)

    return {
        "report_name": "Sales Analytics & Summary",
        "period": period_label,
        "kpis": {
            "approved_orders_value": float(_q2(orders_total)),
            "invoiced_sales_total": float(_q2(total_invoiced)),
            "taxable_sales": float(_q2(total_taxable)),
            "output_gst": float(_q2(total_gst)),
            "collected_against_invoices": float(_q2(total_collected)),
            "outstanding_against_invoices": float(_q2(total_outstanding)),
            "invoice_count": len(invoices),
        },
        "monthly_trend": _conv(monthly.values()),
        "daily_sales": _conv(daily.values()),
        "salesman_wise": _conv(salesman_wise.values()),
        "top_customers": top_customers,
        "top_products": top_products,
        "tax_rate_wise": _conv(tax_rate_wise.values()),
    }


# ============================================================
# 3. PURCHASE REGISTER ENGINE
# ============================================================

def get_purchase_register(
    db: Session,
    date_preset: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    supplier_id: Optional[int] = None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 50,
) -> Dict[str, Any]:
    s_dt, e_dt, period_label = resolve_date_range(date_preset, start_date, end_date)
    query = (
        db.query(Purchase)
        .options(joinedload(Purchase.supplier), joinedload(Purchase.items).joinedload(PurchaseItem.inventory_item))
        .filter(Purchase.status == "confirmed")
    )
    query = _apply_date_filter(query, Purchase.purchase_date, s_dt, e_dt)
    if supplier_id:
        query = query.filter(Purchase.supplier_id == supplier_id)

    purchases = query.order_by(desc(Purchase.purchase_date), desc(Purchase.id)).all()

    rows: List[Dict[str, Any]] = []
    totals = {"quantity": Decimal("0"), "taxable_value": Decimal("0"), "cgst": Decimal("0"), "sgst": Decimal("0"), "igst": Decimal("0"), "total_value": Decimal("0")}

    for p in purchases:
        sup = p.supplier
        sup_gstin = (sup.gstin if sup else None) or None
        sup_state = (sup.state if sup else "") or ""
        is_inter = False
        if sup_gstin and len(sup_gstin) >= 2:
            is_inter = sup_gstin[:2] != SELLER_STATE_CODE
        elif sup_state and sup_state.strip().lower() != "tamil nadu":
            is_inter = True

        for it in p.items:
            item_name = it.inventory_item.name if it.inventory_item else f"Item #{it.inventory_item_id}"
            if search:
                s = search.strip().lower()
                if s not in f"{p.purchase_number} {p.supplier_invoice_no} {sup.name if sup else ''} {item_name}".lower():
                    continue

            if is_inter:
                cgst, sgst, igst = Decimal("0.00"), Decimal("0.00"), _q2(it.line_tax)
            else:
                cgst = _q2(it.line_tax / Decimal("2"))
                sgst = _q2(it.line_tax - cgst)
                igst = Decimal("0.00")

            rows.append({
                "purchase_id": p.id,
                "purchase_number": p.purchase_number,
                "supplier_invoice_no": p.supplier_invoice_no or "N/A",
                "supplier_id": p.supplier_id,
                "supplier_name": sup.name if sup else "Unknown",
                "purchase_date": p.purchase_date.isoformat(),
                "item_code": it.inventory_item.code if it.inventory_item else "",
                "item_name": item_name,
                "quantity": float(it.quantity),
                "unit": it.unit,
                "unit_price": float(_q2(it.unit_rate)),
                "taxable_value": float(_q2(it.line_subtotal)),
                "cgst": float(cgst),
                "sgst": float(sgst),
                "igst": float(igst),
                "total_purchase_value": float(_q2(it.line_total)),
                "payment_status": "Not Tracked (No Supplier AP Module)",
            })

            totals["quantity"] += it.quantity
            totals["taxable_value"] += it.line_subtotal
            totals["cgst"] += cgst
            totals["sgst"] += sgst
            totals["igst"] += igst
            totals["total_value"] += it.line_total

    paged = _paginate(rows, page, page_size)
    return {
        "report_name": "Confirmed Purchase Register",
        "period": period_label,
        "totals": {k: float(_q2(v)) for k, v in totals.items()},
        "purchase_count": len(purchases),
        **paged,
    }


def get_purchase_summary(
    db: Session,
    date_preset: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Dict[str, Any]:
    s_dt, e_dt, period_label = resolve_date_range(date_preset, start_date, end_date)
    purchases = _apply_date_filter(
        db.query(Purchase).options(joinedload(Purchase.supplier), joinedload(Purchase.items).joinedload(PurchaseItem.inventory_item)).filter(Purchase.status == "confirmed"),
        Purchase.purchase_date,
        s_dt,
        e_dt,
    ).order_by(asc(Purchase.purchase_date)).all()

    monthly: Dict[str, Dict[str, Any]] = {}
    supplier_wise: Dict[int, Dict[str, Any]] = {}
    item_wise: Dict[int, Dict[str, Any]] = {}
    total_taxable = Decimal("0")
    total_tax = Decimal("0")
    total_val = Decimal("0")

    for p in purchases:
        total_taxable += p.subtotal
        total_tax += p.tax_amount
        total_val += p.total_amount

        mk = p.purchase_date.strftime("%Y-%m")
        if mk not in monthly:
            monthly[mk] = {"month": mk, "taxable": Decimal("0"), "tax": Decimal("0"), "total": Decimal("0"), "count": 0}
        monthly[mk]["taxable"] += p.subtotal
        monthly[mk]["tax"] += p.tax_amount
        monthly[mk]["total"] += p.total_amount
        monthly[mk]["count"] += 1

        if p.supplier_id not in supplier_wise:
            supplier_wise[p.supplier_id] = {"supplier_id": p.supplier_id, "supplier_name": p.supplier.name if p.supplier else "Unknown", "gstin": p.supplier.gstin if p.supplier else None, "purchase_count": 0, "taxable": Decimal("0"), "tax": Decimal("0"), "total": Decimal("0")}
        sw = supplier_wise[p.supplier_id]
        sw["purchase_count"] += 1
        sw["taxable"] += p.subtotal
        sw["tax"] += p.tax_amount
        sw["total"] += p.total_amount

        for it in p.items:
            if it.inventory_item_id not in item_wise:
                item_wise[it.inventory_item_id] = {"item_id": it.inventory_item_id, "item_name": it.inventory_item.name if it.inventory_item else "", "unit": it.unit, "quantity": Decimal("0"), "taxable": Decimal("0"), "total": Decimal("0"), "min_rate": it.unit_rate, "max_rate": it.unit_rate}
            iw = item_wise[it.inventory_item_id]
            iw["quantity"] += it.quantity
            iw["taxable"] += it.line_subtotal
            iw["total"] += it.line_total
            iw["min_rate"] = min(iw["min_rate"], it.unit_rate)
            iw["max_rate"] = max(iw["max_rate"], it.unit_rate)

    def _conv(lst):
        return [{k: float(_q2(v)) if isinstance(v, Decimal) else v for k, v in r.items()} for r in lst]

    return {
        "report_name": "Purchase Analytics & Supplier Summary",
        "period": period_label,
        "kpis": {
            "confirmed_purchases_count": len(purchases),
            "taxable_purchases": float(_q2(total_taxable)),
            "recorded_input_tax": float(_q2(total_tax)),
            "total_purchases": float(_q2(total_val)),
        },
        "monthly_trend": _conv(monthly.values()),
        "supplier_wise": sorted(_conv(supplier_wise.values()), key=lambda x: x["total"], reverse=True),
        "item_wise": sorted(_conv(item_wise.values()), key=lambda x: x["total"], reverse=True),
    }


# ============================================================
# 4. INVENTORY REPORTING ENGINE
# ============================================================

def get_inventory_summary(
    db: Session,
    date_preset: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    category: Optional[str] = None,
) -> Dict[str, Any]:
    s_dt, e_dt, period_label = resolve_date_range(date_preset, start_date, end_date)
    item_q = db.query(InventoryItem)
    if category:
        item_q = item_q.filter(InventoryItem.category == category)
    items = item_q.order_by(InventoryItem.category, InventoryItem.name).all()

    balances = {b.inventory_item_id: b for b in db.query(StockBalance).all()}
    ledgers = db.query(StockLedger).order_by(asc(StockLedger.created_at), asc(StockLedger.id)).all()

    ledgers_by_item: Dict[int, List[StockLedger]] = {}
    for l in ledgers:
        ledgers_by_item.setdefault(l.inventory_item_id, []).append(l)

    rows: List[Dict[str, Any]] = []
    total_value = Decimal("0")

    for it in items:
        item_ledgers = ledgers_by_item.get(it.id, [])
        opening_qty = Decimal("0")
        inward = Decimal("0")
        outward = Decimal("0")
        adjustments = Decimal("0")

        for l in item_ledgers:
            if s_dt and l.created_at < s_dt:
                opening_qty += l.quantity_delta
                continue
            if e_dt and l.created_at > e_dt:
                continue

            if l.source_type == "opening_balance" and not s_dt:
                opening_qty += l.quantity_delta
            elif l.source_type == "adjustment" or l.movement_type == "adjustment":
                adjustments += l.quantity_delta
            elif l.quantity_delta > 0:
                inward += l.quantity_delta
            else:
                outward += abs(l.quantity_delta)

        closing_qty = _q3(opening_qty + inward - outward + adjustments)
        bal = balances.get(it.id)
        avg_cost = bal.avg_cost if (bal and bal.avg_cost > 0) else (it.opening_unit_cost or Decimal("0"))
        stock_val = _q2(closing_qty * avg_cost)
        total_value += stock_val

        rows.append({
            "inventory_item_id": it.id,
            "item_code": it.code,
            "item_name": it.name,
            "category": it.category,
            "unit": it.base_unit,
            "opening_quantity": float(_q3(opening_qty)),
            "total_inward": float(_q3(inward)),
            "total_outward": float(_q3(outward)),
            "adjustments": float(_q3(adjustments)),
            "closing_quantity": float(closing_qty),
            "avg_unit_cost": float(_q4(avg_cost)),
            "stock_value": float(stock_val),
            "reorder_level": float(_q3(it.reorder_level)),
            "is_low_stock": closing_qty <= it.reorder_level,
        })

    return {
        "report_name": "Inventory Stock Summary",
        "period": period_label,
        "total_stock_value": float(_q2(total_value)),
        "items": rows,
        "total_count": len(rows),
    }


def get_inventory_ledger(
    db: Session,
    date_preset: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    inventory_item_id: Optional[int] = None,
    transaction_type: Optional[str] = None,
    page: int = 1,
    page_size: int = 100,
) -> Dict[str, Any]:
    s_dt, e_dt, period_label = resolve_date_range(date_preset, start_date, end_date)
    query = db.query(StockLedger).options(joinedload(StockLedger.inventory_item))
    if inventory_item_id:
        query = query.filter(StockLedger.inventory_item_id == inventory_item_id)
    if transaction_type:
        query = query.filter(StockLedger.movement_type == transaction_type)

    all_entries = query.order_by(asc(StockLedger.created_at), asc(StockLedger.id)).all()
    users = {u.id: u.full_name for u in db.query(User).all()}

    running: Dict[int, Decimal] = {}
    rows: List[Dict[str, Any]] = []

    for l in all_entries:
        running[l.inventory_item_id] = _q3(running.get(l.inventory_item_id, Decimal("0")) + l.quantity_delta)
        if s_dt and l.created_at < s_dt:
            continue
        if e_dt and l.created_at > e_dt:
            continue

        inward = l.quantity_delta if l.quantity_delta > 0 else Decimal("0")
        outward = abs(l.quantity_delta) if l.quantity_delta < 0 else Decimal("0")
        ucost = l.unit_cost or Decimal("0")
        tx_val = _q2(abs(l.quantity_delta) * ucost)

        rows.append({
            "id": l.id,
            "date": l.created_at.isoformat(),
            "reference_number": l.source_id,
            "transaction_type": l.movement_type,
            "source_document": l.source_type,
            "item_id": l.inventory_item_id,
            "item_code": l.inventory_item.code if l.inventory_item else "",
            "item_name": l.inventory_item.name if l.inventory_item else "",
            "unit": l.inventory_item.base_unit if l.inventory_item else "",
            "inward_quantity": float(_q3(inward)),
            "outward_quantity": float(_q3(outward)),
            "running_balance": float(running[l.inventory_item_id]),
            "unit_cost": float(_q4(ucost)),
            "transaction_value": float(tx_val),
            "created_by": users.get(l.created_by, "System"),
            "notes": l.notes,
        })

    rows.reverse()  # newest first for display
    paged = _paginate(rows, page, page_size)
    return {
        "report_name": "Chronological Stock Ledger",
        "period": period_label,
        **paged,
    }


def get_inventory_valuation_report(db: Session) -> Dict[str, Any]:
    balances = (
        db.query(StockBalance, InventoryItem)
        .join(InventoryItem, StockBalance.inventory_item_id == InventoryItem.id)
        .order_by(InventoryItem.category, InventoryItem.name)
        .all()
    )
    items: List[Dict[str, Any]] = []
    by_category: Dict[str, Decimal] = {}
    total_val = Decimal("0")

    for bal, it in balances:
        avg_cost = bal.avg_cost if bal.avg_cost > 0 else (it.opening_unit_cost or Decimal("0"))
        val = _q2(bal.quantity * avg_cost)
        total_val += val
        by_category[it.category] = by_category.get(it.category, Decimal("0")) + val
        items.append({
            "item_id": it.id,
            "item_code": it.code,
            "item_name": it.name,
            "category": it.category,
            "unit": it.base_unit,
            "quantity_on_hand": float(_q3(bal.quantity)),
            "avg_unit_cost": float(_q4(avg_cost)),
            "total_valuation": float(val),
        })

    return {
        "report_name": "Weighted-Average Inventory Valuation",
        "total_valuation": float(_q2(total_val)),
        "by_category": [{"category": k, "valuation": float(_q2(v))} for k, v in by_category.items()],
        "items": items,
    }


def get_inventory_reconciliation(db: Session) -> Dict[str, Any]:
    from app.services.stock_ledger import get_detailed_stock_reconciliation
    return get_detailed_stock_reconciliation(db)


def get_inventory_movement(
    db: Session,
    date_preset: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Dict[str, Any]:
    s_dt, e_dt, period_label = resolve_date_range(date_preset, start_date, end_date)
    q = _apply_date_filter(db.query(StockLedger).options(joinedload(StockLedger.inventory_item)), StockLedger.created_at, s_dt, e_dt)
    entries = q.all()

    by_source: Dict[str, Dict[str, Any]] = {}
    for l in entries:
        st = l.source_type or "other"
        if st not in by_source:
            by_source[st] = {"source_type": st, "transaction_count": 0, "total_inward": Decimal("0"), "total_outward": Decimal("0")}
        by_source[st]["transaction_count"] += 1
        if l.quantity_delta > 0:
            by_source[st]["total_inward"] += l.quantity_delta
        else:
            by_source[st]["total_outward"] += abs(l.quantity_delta)

    return {
        "report_name": "Stock Movement by Transaction Source",
        "period": period_label,
        "movements": [
            {
                "source_type": v["source_type"],
                "transaction_count": v["transaction_count"],
                "total_inward": float(_q3(v["total_inward"])),
                "total_outward": float(_q3(v["total_outward"])),
            }
            for v in by_source.values()
        ],
    }


# ============================================================
# 5. PRODUCTION REPORTING ENGINE
# ============================================================

def get_production_reports(
    db: Session,
    date_preset: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    product_id: Optional[int] = None,
) -> Dict[str, Any]:
    s_dt, e_dt, period_label = resolve_date_range(date_preset, start_date, end_date)
    wo_q = (
        db.query(ProductionWorkOrder)
        .options(
            joinedload(ProductionWorkOrder.product),
            joinedload(ProductionWorkOrder.runs),
            joinedload(ProductionWorkOrder.consumptions).joinedload(ProductionMaterialConsumption.inventory_item),
            joinedload(ProductionWorkOrder.cost_summary),
            joinedload(ProductionWorkOrder.variances).joinedload(ProductionVariance.inventory_item),
            joinedload(ProductionWorkOrder.expenses),
        )
    )
    wo_q = _apply_date_filter(wo_q, ProductionWorkOrder.planned_production_date, s_dt, e_dt)
    if product_id:
        wo_q = wo_q.filter(ProductionWorkOrder.product_id == product_id)

    work_orders = wo_q.order_by(desc(ProductionWorkOrder.planned_production_date)).all()

    run_register: List[Dict[str, Any]] = []
    variance_rows: List[Dict[str, Any]] = []
    yield_rows: List[Dict[str, Any]] = []
    costing_rows: List[Dict[str, Any]] = []
    warnings: List[str] = []

    total_good = Decimal("0")
    total_rejected = Decimal("0")
    total_damaged_pkg = Decimal("0")
    total_cost = Decimal("0")
    total_mat_cost = Decimal("0")
    total_labour = Decimal("0")
    total_utilities = Decimal("0")

    for wo in work_orders:
        cs = wo.cost_summary
        good_qty = sum((r.good_quantity for r in wo.runs), Decimal("0"))
        rej_qty = sum((r.rejected_quantity for r in wo.runs), Decimal("0"))
        dmg_pkg = sum((r.damaged_packaging_quantity for r in wo.runs), Decimal("0"))
        total_good += good_qty
        total_rejected += rej_qty
        total_damaged_pkg += dmg_pkg

        if cs:
            total_cost += cs.total_production_cost
            total_mat_cost += cs.material_cost
            total_labour += cs.labour_cost
            total_utilities += cs.utility_cost
            costing_rows.append({
                "work_order_number": wo.work_order_number,
                "product_name": wo.product.name if wo.product else "",
                "status": wo.status,
                "material_cost": float(_q2(cs.material_cost)),
                "labour_cost": float(_q2(cs.labour_cost)),
                "utility_cost": float(_q2(cs.utility_cost)),
                "total_production_cost": float(_q2(cs.total_production_cost)),
                "good_output": float(_q2(cs.good_output)),
                "cost_per_packet": float(_q2(cs.cost_per_packet)),
            })

            yield_pct = ((cs.good_output - cs.planned_output) / cs.planned_output * Decimal("100")) if cs.planned_output > 0 else Decimal("0")
            yield_rows.append({
                "work_order_number": wo.work_order_number,
                "product_name": wo.product.name if wo.product else "",
                "planned_output": float(_q2(cs.planned_output)),
                "actual_good_output": float(_q2(cs.good_output)),
                "rejected_quantity": float(_q2(rej_qty)),
                "yield_variance_pct": float(_q2(yield_pct)),
            })

        # Packaging capacity check (20 packets per carton standard)
        for c in wo.consumptions:
            item_name = c.inventory_item.name if c.inventory_item else ""
            if "carton" in item_name.lower() and good_qty > 0:
                capacity = c.actual_quantity_consumed * Decimal("20")
                if good_qty > capacity:
                    warnings.append(
                        f"Packaging Validation Warning ({wo.work_order_number}): {good_qty} good packets produced using {c.actual_quantity_consumed} cartons (capacity {capacity} pkts @ 20 pkts/carton; discrepancy of {good_qty - capacity} pkts). Inventory balances remain unchanged."
                    )

        for v in wo.variances:
            variance_rows.append({
                "work_order_number": wo.work_order_number,
                "product_name": wo.product.name if wo.product else "",
                "variance_type": v.variance_type,
                "item_name": v.inventory_item.name if v.inventory_item else "Finished Output",
                "planned_quantity": float(_q3(v.planned_quantity)),
                "actual_quantity": float(_q3(v.actual_quantity)),
                "quantity_variance": float(_q3(v.quantity_variance)),
                "percentage_variance": float(_q2(v.percentage_variance)),
                "status": v.status,
            })

        run_register.append({
            "work_order_id": wo.id,
            "work_order_number": wo.work_order_number,
            "product_name": wo.product.name if wo.product else "",
            "production_date": (wo.actual_production_date or wo.planned_production_date).isoformat(),
            "status": wo.status,
            "planned_output": float(_q2(wo.planned_output_quantity)),
            "good_output": float(_q2(good_qty)),
            "rejected_quantity": float(_q2(rej_qty)),
            "damaged_packaging": float(_q2(dmg_pkg)),
            "total_cost": float(_q2(cs.total_production_cost)) if cs else 0.0,
            "cost_per_packet": float(_q2(cs.cost_per_packet)) if cs else 0.0,
        })

    return {
        "report_name": "Production, Costing & Variance Reports",
        "period": period_label,
        "kpis": {
            "work_orders_count": len(work_orders),
            "total_good_output": float(_q2(total_good)),
            "total_rejected_quantity": float(_q2(total_rejected)),
            "total_damaged_packaging": float(_q2(total_damaged_pkg)),
            "total_material_cost": float(_q2(total_mat_cost)),
            "total_labour_cost": float(_q2(total_labour)),
            "total_utility_cost": float(_q2(total_utilities)),
            "total_production_cost": float(_q2(total_cost)),
            "avg_cost_per_packet": float(_q2(total_cost / total_good)) if total_good > 0 else 0.0,
        },
        "run_register": run_register,
        "variances": variance_rows,
        "yield_analysis": yield_rows,
        "costing_summary": costing_rows,
        "warnings": warnings,
    }


# ============================================================
# 6. RECEIVABLES & COLLECTION REPORTS (REUSING PHASE 5)
# ============================================================

def get_receivables_collections_report(
    db: Session,
    date_preset: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    customer_id: Optional[int] = None,
) -> Dict[str, Any]:
    s_dt, e_dt, period_label = resolve_date_range(date_preset, start_date, end_date)
    pay_q = db.query(CustomerPayment).options(joinedload(CustomerPayment.customer), joinedload(CustomerPayment.allocations)).filter(CustomerPayment.status == "posted")
    pay_q = _apply_date_filter(pay_q, CustomerPayment.payment_date, s_dt, e_dt)
    if customer_id:
        pay_q = pay_q.filter(CustomerPayment.customer_id == customer_id)

    payments = pay_q.order_by(asc(CustomerPayment.payment_date)).all()

    trend: Dict[str, Dict[str, Any]] = {}
    customer_perf: Dict[int, Dict[str, Any]] = {}
    total_received = Decimal("0")
    total_allocated = Decimal("0")
    total_unallocated = Decimal("0")

    for p in payments:
        total_received += p.amount_received
        total_allocated += p.allocated_amount
        total_unallocated += p.unallocated_amount

        mk = p.payment_date.strftime("%Y-%m")
        if mk not in trend:
            trend[mk] = {"month": mk, "collected": Decimal("0"), "count": 0}
        trend[mk]["collected"] += p.amount_received
        trend[mk]["count"] += 1

        if p.customer_id not in customer_perf:
            customer_perf[p.customer_id] = {
                "customer_id": p.customer_id,
                "customer_name": p.customer.name if p.customer else "Unknown",
                "payments_count": 0,
                "total_received": Decimal("0"),
                "allocated": Decimal("0"),
                "unallocated_advance": Decimal("0"),
            }
        cp = customer_perf[p.customer_id]
        cp["payments_count"] += 1
        cp["total_received"] += p.amount_received
        cp["allocated"] += p.allocated_amount
        cp["unallocated_advance"] += p.unallocated_amount

    return {
        "report_name": "Customer Collections & Advance Report",
        "period": period_label,
        "summary": {
            "payment_count": len(payments),
            "total_received": float(_q2(total_received)),
            "total_allocated": float(_q2(total_allocated)),
            "total_unallocated_advances": float(_q2(total_unallocated)),
        },
        "collection_trend": [{"month": v["month"], "collected": float(_q2(v["collected"])), "count": v["count"]} for v in trend.values()],
        "customer_performance": [
            {k: float(_q2(v)) if isinstance(v, Decimal) else v for k, v in r.items()}
            for r in customer_perf.values()
        ],
        "payments": [
            {
                "id": p.id,
                "receipt_number": p.receipt_number,
                "payment_date": p.payment_date.isoformat(),
                "customer_name": p.customer.name if p.customer else "",
                "payment_method": p.payment_method,
                "transaction_reference": p.transaction_reference,
                "amount_received": float(_q2(p.amount_received)),
                "allocated_amount": float(_q2(p.allocated_amount)),
                "unallocated_amount": float(_q2(p.unallocated_amount)),
            }
            for p in reversed(payments)
        ],
    }


# ============================================================
# 7. FINANCIAL SUMMARY ENGINE
# ============================================================

def get_financial_summary(
    db: Session,
    date_preset: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Dict[str, Any]:
    s_dt, e_dt, period_label = resolve_date_range(date_preset, start_date, end_date)
    sales = get_sales_summary(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    prod = get_production_reports(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    rec_metrics = get_receivables_summary_metrics(db)

    inv_q = db.query(SalesInvoice).filter(SalesInvoice.status != "cancelled")
    inv_q = _apply_date_filter(inv_q, SalesInvoice.invoice_date, s_dt, e_dt)
    invoices = inv_q.all()
    gross_sales = sum((i.subtotal for i in invoices), Decimal("0"))
    discounts = sum((i.discount for i in invoices), Decimal("0"))
    taxable_sales = sum((i.taxable_amount for i in invoices), Decimal("0"))
    output_gst = sum((i.gst_amount for i in invoices), Decimal("0"))

    # Raw material vs packaging cost breakdown from ProductionMaterialConsumption
    cons_q = db.query(ProductionMaterialConsumption).options(joinedload(ProductionMaterialConsumption.inventory_item))
    if s_dt or e_dt:
        cons_q = cons_q.join(ProductionWorkOrder, ProductionMaterialConsumption.work_order_id == ProductionWorkOrder.id)
        cons_q = _apply_date_filter(cons_q, ProductionWorkOrder.planned_production_date, s_dt, e_dt)
    rm_cost = Decimal("0")
    pkg_cost = Decimal("0")
    for c in cons_q.all():
        cat = c.inventory_item.category if c.inventory_item else "raw_material"
        if cat == "packaging":
            pkg_cost += c.total_cost
        else:
            rm_cost += c.total_cost

    prod_cost_total = Decimal(str(prod["kpis"]["total_production_cost"]))
    gross_contribution = _q2(taxable_sales - prod_cost_total)

    return {
        "report_name": "Operational Financial Summary",
        "disclaimer": "Operational management summary only. Does not include general administrative/overhead expenses and must not be treated as an audited Profit & Loss statement.",
        "period": period_label,
        "revenue_summary": {
            "gross_invoiced_sales": float(_q2(gross_sales)),
            "discounts": float(_q2(discounts)),
            "net_sales_before_gst": float(_q2(taxable_sales)),
            "output_gst": float(_q2(output_gst)),
            "total_invoiced_including_gst": float(_q2(taxable_sales + output_gst)),
        },
        "collection_summary": {
            "total_payments_received": float(_q2(rec_metrics["total_received"])),
            "allocated_payments": float(_q2(rec_metrics["total_received"] - rec_metrics["unallocated_advances"])),
            "unallocated_advances": float(_q2(rec_metrics["unallocated_advances"])),
            "outstanding_receivables": float(_q2(rec_metrics["total_outstanding"])),
        },
        "production_cost_summary": {
            "raw_material_cost": float(_q2(rm_cost)),
            "packaging_cost": float(_q2(pkg_cost)),
            "labour_cost": prod["kpis"]["total_labour_cost"],
            "utilities_cost": prod["kpis"]["total_utility_cost"],
            "total_recorded_production_cost": prod["kpis"]["total_production_cost"],
            "cost_per_good_packet": prod["kpis"]["avg_cost_per_packet"],
        },
        "expense_summary": {
            "recorded_production_expenses": float(_q2(Decimal(str(prod["kpis"]["total_labour_cost"])) + Decimal(str(prod["kpis"]["total_utility_cost"])))),
            "general_operating_expenses": None,
            "missing_categories_note": "Unavailable — General Operating Expenses (Rent, Admin, Marketing, Freight) are not tracked in Phases 1–5. Complete P&L requires an Accounting/GL module.",
        },
        "profitability_overview": {
            "net_sales_before_gst": float(_q2(taxable_sales)),
            "recorded_production_cost": float(_q2(prod_cost_total)),
            "estimated_gross_contribution": float(gross_contribution),
            "production_cost_per_unit": prod["kpis"]["avg_cost_per_packet"],
            "note": "Estimated operational contribution comparing invoiced net sales against recorded production costs in the selected period.",
        },
    }


# ============================================================
# 8. AUDIT REPORTING ENGINE
# ============================================================

def _sanitize_audit_details(raw_details: str) -> Dict[str, Any]:
    if not raw_details:
        return {"summary": "", "previous_values": None, "new_values": None}
    try:
        parsed = json.loads(raw_details)
        if isinstance(parsed, dict):
            cleaned = {
                k: ("***REDACTED***" if k.lower() in SENSITIVE_KEYS else v)
                for k, v in parsed.items()
            }
            return {
                "summary": json.dumps(cleaned),
                "previous_values": cleaned.get("previous") or cleaned.get("old_values"),
                "new_values": cleaned.get("new") or cleaned.get("new_values") or cleaned,
            }
    except Exception:
        pass
    return {"summary": raw_details, "previous_values": None, "new_values": None}


def get_audit_report(
    db: Session,
    date_preset: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    user_id: Optional[int] = None,
    role_name: Optional[str] = None,
    module: Optional[str] = None,
    action: Optional[str] = None,
    page: int = 1,
    page_size: int = 50,
) -> Dict[str, Any]:
    s_dt, e_dt, period_label = resolve_date_range(date_preset, start_date, end_date)
    query = db.query(AuditLog).options(joinedload(AuditLog.user).joinedload(User.role))
    query = _apply_date_filter(query, AuditLog.created_at, s_dt, e_dt)
    if user_id:
        query = query.filter(AuditLog.user_id == user_id)
    if module:
        query = query.filter(AuditLog.entity_type == module)
    if action:
        query = query.filter(AuditLog.action.ilike(f"%{action.strip()}%"))

    logs = query.order_by(desc(AuditLog.created_at), desc(AuditLog.id)).all()

    rows: List[Dict[str, Any]] = []
    for log in logs:
        u_role = log.user.role.name if (log.user and log.user.role) else "system"
        if role_name and u_role != role_name:
            continue
        parsed = _sanitize_audit_details(log.details)
        rows.append({
            "id": log.id,
            "user_name": log.user.full_name if log.user else "System",
            "role": u_role,
            "action": log.action,
            "module": log.entity_type,
            "source_record": log.entity_id,
            "timestamp": log.created_at.isoformat(),
            "previous_values": parsed["previous_values"],
            "new_values": parsed["new_values"],
            "details": parsed["summary"],
            "ip_address": "Not Captured",
            "action_result": "Success",
        })

    paged = _paginate(rows, page, page_size)
    return {
        "report_name": "System Audit & Transaction Trail",
        "period": period_label,
        **paged,
    }


# ============================================================
# 9. CONSOLIDATED OWNER REPORTING DASHBOARD
# ============================================================

def get_consolidated_dashboard(
    db: Session,
    date_preset: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Dict[str, Any]:
    sales = get_sales_summary(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    purchases = get_purchase_summary(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    collections = get_receivables_collections_report(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    rec_metrics = get_receivables_summary_metrics(db)
    ageing = get_receivables_ageing_report(db)
    valuation = get_inventory_valuation_report(db)
    inv_summary = get_inventory_summary(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    production = get_production_reports(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    gst_liability = get_gst_liability_report(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    recent_purchases = get_purchase_register(db, date_preset=date_preset, start_date=start_date, end_date=end_date, page=1, page_size=5)

    stock_alerts = [it for it in inv_summary["items"] if it["is_low_stock"]]
    variance_alerts = [v for v in production["variances"] if v["status"] in ("overconsumption", "underconsumption") or abs(v["percentage_variance"]) > 2]

    return {
        "period": sales["period"],
        "kpis": {
            "total_sales": sales["kpis"]["invoiced_sales_total"],
            "total_purchases": purchases["kpis"]["total_purchases"],
            "total_collections": collections["summary"]["total_received"],
            "outstanding_receivables": float(_q2(rec_metrics["total_outstanding"])),
            "output_gst": gst_liability["total_output_gst"],
            "recorded_input_gst": purchases["kpis"]["recorded_input_tax"],
            "inventory_valuation": valuation["total_valuation"],
            "production_cost": production["kpis"]["total_production_cost"],
        },
        "charts": {
            "monthly_sales_trend": sales["monthly_trend"],
            "monthly_purchase_trend": purchases["monthly_trend"],
            "collections_trend": collections["collection_trend"],
            "gst_liability_breakdown": [
                {"name": "Output CGST", "value": gst_liability["output_cgst"]},
                {"name": "Output SGST", "value": gst_liability["output_sgst"]},
                {"name": "Output IGST", "value": gst_liability["output_igst"]},
            ],
            "inventory_value_by_category": valuation["by_category"],
            "production_output_trend": production["run_register"][:10],
            "material_consumption_variance": [v for v in production["variances"] if v["variance_type"] == "material_consumption"],
            "receivables_ageing_distribution": [
                {"bucket": k.replace("_", " ").title(), "amount": float(v)}
                for k, v in ageing["overall_summary"].items()
                if k != "total_outstanding"
            ],
        },
        "tables": {
            "top_customers": sales["top_customers"][:5],
            "top_products": sales["top_products"][:5],
            "outstanding_invoices": ageing["invoice_ageing"][:8],
            "recent_purchases": recent_purchases["items"],
            "stock_alerts": stock_alerts[:8],
            "production_variance_alerts": variance_alerts[:8],
        },
        "warnings": production["warnings"],
    }
