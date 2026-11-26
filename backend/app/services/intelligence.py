"""Phase 7: Owner Intelligence, Sales/Inventory/Production/Finance Analytics & Thresholds Service."""

from datetime import datetime, date, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional, Tuple
from fastapi import HTTPException
from sqlalchemy import desc, asc
from sqlalchemy.orm import Session, joinedload

from app.models import (
    User,
    Customer,
    Supplier,
    Product,
    InventoryItem,
    StockBalance,
    StockLedger,
    InventoryThreshold,
    Purchase,
    ProductionWorkOrder,
    ProductionRun,
    ProductionMaterialConsumption,
    ProductionVariance,
    ProductionCostSummary,
    SalesOrder,
    SalesOrderItem,
    SalesInvoice,
    SalesInvoiceItem,
    CustomerReceivable,
    CustomerPayment,
    PaymentAllocation,
    BusinessAlert,
)
from app.services import reporting
from app.services.payments import get_receivables_summary_metrics, get_receivables_ageing_report
from app.services.stock_ledger import get_detailed_stock_reconciliation
from app.services.audit import record_audit


def _q2(val: Any) -> Decimal:
    return Decimal(str(val or "0")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _q3(val: Any) -> Decimal:
    return Decimal(str(val or "0")).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def resolve_intel_period(
    date_preset: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Tuple[Optional[datetime], Optional[datetime], Optional[datetime], Optional[datetime], str]:
    """
    Resolves current period [s_dt, e_dt] and previous equivalent period [ps_dt, pe_dt].
    Supports: today, this_week, this_month, last_month, this_quarter, this_year, custom, all.
    """
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    today = now.date()
    preset = (date_preset or "").strip().lower()

    def _bounds(d1: date, d2: date) -> Tuple[datetime, datetime]:
        return (
            datetime(d1.year, d1.month, d1.day, 0, 0, 0),
            datetime(d2.year, d2.month, d2.day, 23, 59, 59, 999999),
        )

    s_dt: Optional[datetime] = None
    e_dt: Optional[datetime] = None
    label = "All Time"

    if preset == "today":
        s_dt, e_dt = _bounds(today, today)
        label = f"Today ({today.isoformat()})"
    elif preset == "this_week":
        start_w = today - timedelta(days=today.weekday())
        s_dt, e_dt = _bounds(start_w, today)
        label = f"This Week ({start_w.isoformat()} to {today.isoformat()})"
    elif preset == "this_month":
        start_m = date(today.year, today.month, 1)
        s_dt, e_dt = _bounds(start_m, today)
        label = f"This Month ({start_m.isoformat()} to {today.isoformat()})"
    elif preset == "last_month":
        first_this = date(today.year, today.month, 1)
        last_prev = first_this - timedelta(days=1)
        first_prev = date(last_prev.year, last_prev.month, 1)
        s_dt, e_dt = _bounds(first_prev, last_prev)
        label = f"Last Month ({first_prev.isoformat()} to {last_prev.isoformat()})"
    elif preset == "this_quarter":
        q_month = ((today.month - 1) // 3) * 3 + 1
        start_q = date(today.year, q_month, 1)
        s_dt, e_dt = _bounds(start_q, today)
        label = f"This Quarter ({start_q.isoformat()} to {today.isoformat()})"
    elif preset == "this_year":
        fy_year = today.year if today.month >= 4 else today.year - 1
        start_y = date(fy_year, 4, 1)
        s_dt, e_dt = _bounds(start_y, today)
        label = f"FY {fy_year}-{str(fy_year + 1)[-2:]}"
    elif preset in {"custom", ""} and (start_date or end_date):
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
            label = f"{s_dt.date().isoformat() if s_dt else 'Start'} to {e_dt.date().isoformat() if e_dt else 'Now'}"

    ps_dt: Optional[datetime] = None
    pe_dt: Optional[datetime] = None
    if s_dt and e_dt:
        span_days = max(1, (e_dt.date() - s_dt.date()).days + 1)
        pe_date = s_dt.date() - timedelta(days=1)
        ps_date = pe_date - timedelta(days=span_days - 1)
        ps_dt, pe_dt = _bounds(ps_date, pe_date)

    return s_dt, e_dt, ps_dt, pe_dt, label


def _calc_kpi_comparison(curr: Decimal, prev: Optional[Decimal], tooltip: str, drilldown: str, unit: str = "currency") -> Dict[str, Any]:
    curr_f = float(_q2(curr))
    if prev is None:
        return {
            "value": curr_f,
            "previous_value": None,
            "change_pct": None,
            "trend": "flat",
            "tooltip": tooltip,
            "drilldown": drilldown,
            "unit": unit,
        }
    prev_f = float(_q2(prev))
    if prev == Decimal("0"):
        change_pct = 100.0 if curr > 0 else 0.0
    else:
        change_pct = float(_q2(((curr - prev) / abs(prev)) * Decimal("100")))
    trend = "up" if curr > prev else ("down" if curr < prev else "flat")
    return {
        "value": curr_f,
        "previous_value": prev_f,
        "change_pct": change_pct,
        "trend": trend,
        "tooltip": tooltip,
        "drilldown": drilldown,
        "unit": unit,
    }


def _filter_dt(q, col, s: Optional[datetime], e: Optional[datetime]):
    if s:
        q = q.filter(col >= s)
    if e:
        q = q.filter(col <= e)
    return q


# ============================================================
# 1. OWNER EXECUTIVE DASHBOARD
# ============================================================

def get_executive_dashboard(
    db: Session,
    date_preset: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Dict[str, Any]:
    s_dt, e_dt, ps_dt, pe_dt, period_label = resolve_intel_period(date_preset, start_date, end_date)
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    # 1. Invoiced Sales (Current vs Previous)
    curr_inv = _filter_dt(db.query(SalesInvoice).filter(SalesInvoice.status != "cancelled"), SalesInvoice.invoice_date, s_dt, e_dt).all()
    curr_sales = sum((i.total_amount for i in curr_inv), Decimal("0"))
    prev_sales: Optional[Decimal] = None
    if ps_dt and pe_dt:
        prev_inv = _filter_dt(db.query(SalesInvoice).filter(SalesInvoice.status != "cancelled"), SalesInvoice.invoice_date, ps_dt, pe_dt).all()
        prev_sales = sum((i.total_amount for i in prev_inv), Decimal("0"))

    # 2. Collected Payments (Actual Cash Received)
    curr_pay = _filter_dt(db.query(CustomerPayment).filter(CustomerPayment.status == "posted"), CustomerPayment.payment_date, s_dt, e_dt).all()
    curr_coll = sum((p.amount_received for p in curr_pay), Decimal("0"))
    prev_coll: Optional[Decimal] = None
    if ps_dt and pe_dt:
        prev_pay = _filter_dt(db.query(CustomerPayment).filter(CustomerPayment.status == "posted"), CustomerPayment.payment_date, ps_dt, pe_dt).all()
        prev_coll = sum((p.amount_received for p in prev_pay), Decimal("0"))

    # 3. Outstanding Receivables (Snapshot from CustomerReceivable)
    rec_metrics = get_receivables_summary_metrics(db)
    total_outstanding = _q2(rec_metrics["total_outstanding"])

    # 4. Production Output & 7. Production Yield
    curr_wos = _filter_dt(
        db.query(ProductionWorkOrder).options(joinedload(ProductionWorkOrder.runs)),
        ProductionWorkOrder.planned_production_date,
        s_dt,
        e_dt,
    ).all()
    curr_good = sum((sum((r.good_quantity for r in w.runs), Decimal("0")) for w in curr_wos), Decimal("0"))
    curr_planned = sum((w.planned_output_quantity for w in curr_wos if w.runs), Decimal("0"))
    curr_yield = (curr_good / curr_planned * Decimal("100")) if curr_planned > 0 else Decimal("0")

    prev_good: Optional[Decimal] = None
    prev_yield: Optional[Decimal] = None
    if ps_dt and pe_dt:
        prev_wos = _filter_dt(
            db.query(ProductionWorkOrder).options(joinedload(ProductionWorkOrder.runs)),
            ProductionWorkOrder.planned_production_date,
            ps_dt,
            pe_dt,
        ).all()
        prev_good = sum((sum((r.good_quantity for r in w.runs), Decimal("0")) for w in prev_wos), Decimal("0"))
        prev_planned = sum((w.planned_output_quantity for w in prev_wos if w.runs), Decimal("0"))
        prev_yield = (prev_good / prev_planned * Decimal("100")) if prev_planned > 0 else Decimal("0")

    # 5. Finished Goods Stock & 6. Low Stock Items
    balances = db.query(StockBalance, InventoryItem).join(InventoryItem, StockBalance.inventory_item_id == InventoryItem.id).all()
    thresholds = {t.inventory_item_id: t for t in db.query(InventoryThreshold).all()}
    fg_stock = Decimal("0")
    low_stock_count = 0
    for bal, it in balances:
        if it.category == "finished_goods":
            fg_stock += bal.quantity
        th = thresholds.get(it.id)
        reorder_lvl = th.reorder_level if (th and th.reorder_level > 0) else it.reorder_level
        if bal.quantity <= reorder_lvl:
            low_stock_count += 1

    # 8. Overdue Invoices
    overdue_recs = (
        db.query(CustomerReceivable)
        .filter(CustomerReceivable.outstanding_amount > Decimal("0"), CustomerReceivable.due_date < now)
        .all()
    )
    overdue_count = len(overdue_recs)
    overdue_amount = sum((r.outstanding_amount for r in overdue_recs), Decimal("0"))

    # Active alerts count
    active_alerts_count = db.query(BusinessAlert).filter(BusinessAlert.status.in_(["active", "acknowledged"])).count()
    critical_alerts_count = db.query(BusinessAlert).filter(BusinessAlert.status.in_(["active", "acknowledged"]), BusinessAlert.priority == "critical").count()

    return {
        "period": period_label,
        "last_updated": datetime.now(timezone.utc).isoformat(),
        "kpis": {
            "total_sales": _calc_kpi_comparison(
                curr_sales, prev_sales,
                "Sum of issued non-cancelled Sales Invoices (excludes draft orders).",
                "sales",
            ),
            "collected_payments": _calc_kpi_comparison(
                curr_coll, prev_coll,
                "Sum of posted Customer Payments received in the selected period.",
                "finance",
            ),
            "outstanding_receivables": _calc_kpi_comparison(
                total_outstanding, None,
                "Current unpaid invoice balances across all customers.",
                "finance",
            ),
            "total_production": _calc_kpi_comparison(
                curr_good, prev_good,
                "Total good finished packets produced across completed/executed production runs.",
                "production",
                unit="packets",
            ),
            "finished_goods_stock": _calc_kpi_comparison(
                fg_stock, None,
                "Current finished goods quantity on hand in StockBalance.",
                "inventory",
                unit="packets",
            ),
            "low_stock_items": _calc_kpi_comparison(
                Decimal(low_stock_count), None,
                "Number of inventory items at or below configured reorder level.",
                "inventory",
                unit="count",
            ),
            "production_yield": _calc_kpi_comparison(
                curr_yield, prev_yield,
                "Percentage of planned output achieved as good packets: (Good / Planned) * 100.",
                "production",
                unit="percent",
            ),
            "overdue_invoices": {
                **_calc_kpi_comparison(
                    Decimal(overdue_count), None,
                    f"Invoices past due date with unpaid balance (Total overdue: INR {_q2(overdue_amount)}).",
                    "finance",
                    unit="count",
                ),
                "overdue_amount": float(_q2(overdue_amount)),
            },
        },
        "alerts_badge": {
            "active_count": active_alerts_count,
            "critical_count": critical_alerts_count,
        },
    }


# ============================================================
# 2. SALES INTELLIGENCE
# ============================================================

def get_sales_intelligence(
    db: Session,
    current_user: User,
    date_preset: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    inactive_days: int = 30,
    state_filter: Optional[str] = None,
) -> Dict[str, Any]:
    s_dt, e_dt, ps_dt, pe_dt, period_label = resolve_intel_period(date_preset, start_date, end_date)
    is_salesman = current_user.role.name == "salesman"

    inv_q = (
        db.query(SalesInvoice)
        .options(
            joinedload(SalesInvoice.customer),
            joinedload(SalesInvoice.order),
            joinedload(SalesInvoice.items),
            joinedload(SalesInvoice.receivable),
        )
        .filter(SalesInvoice.status != "cancelled")
    )
    if is_salesman:
        inv_q = inv_q.join(SalesOrder, SalesInvoice.sales_order_id == SalesOrder.id).filter(SalesOrder.salesman_id == current_user.id)
    if state_filter:
        inv_q = inv_q.filter(SalesInvoice.place_of_supply.ilike(f"%{state_filter.strip()}%"))

    curr_invoices = _filter_dt(inv_q, SalesInvoice.invoice_date, s_dt, e_dt).order_by(asc(SalesInvoice.invoice_date)).all()

    prev_rev = Decimal("0")
    if ps_dt and pe_dt:
        prev_q = db.query(SalesInvoice).filter(SalesInvoice.status != "cancelled")
        if is_salesman:
            prev_q = prev_q.join(SalesOrder, SalesInvoice.sales_order_id == SalesOrder.id).filter(SalesOrder.salesman_id == current_user.id)
        prev_rev = sum((i.total_amount for i in _filter_dt(prev_q, SalesInvoice.invoice_date, ps_dt, pe_dt).all()), Decimal("0"))

    total_rev = Decimal("0")
    total_units = Decimal("0")
    daily_map: Dict[str, Decimal] = {}
    weekly_map: Dict[str, Decimal] = {}
    monthly_map: Dict[str, Decimal] = {}
    prod_map: Dict[int, Dict[str, Any]] = {}
    cust_map: Dict[int, Dict[str, Any]] = {}
    state_map: Dict[str, Dict[str, Any]] = {}
    tn_sales = Decimal("0")
    other_state_sales = Decimal("0")
    intra_sales = Decimal("0")
    inter_sales = Decimal("0")
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    for inv in curr_invoices:
        total_rev += inv.total_amount
        dk = inv.invoice_date.strftime("%Y-%m-%d")
        wk = f"{inv.invoice_date.strftime('%Y')}-W{inv.invoice_date.strftime('%W')}"
        mk = inv.invoice_date.strftime("%Y-%m")
        daily_map[dk] = daily_map.get(dk, Decimal("0")) + inv.total_amount
        weekly_map[wk] = weekly_map.get(wk, Decimal("0")) + inv.total_amount
        monthly_map[mk] = monthly_map.get(mk, Decimal("0")) + inv.total_amount

        st_name = inv.place_of_supply or "Unknown"
        if st_name.strip().lower() == "tamil nadu" or inv.place_of_supply_state_code == "33":
            tn_sales += inv.total_amount
        else:
            other_state_sales += inv.total_amount
        if inv.is_interstate:
            inter_sales += inv.total_amount
        else:
            intra_sales += inv.total_amount

        if st_name not in state_map:
            state_map[st_name] = {"state": st_name, "state_code": inv.place_of_supply_state_code, "gst_type": "Inter-State" if inv.is_interstate else "Intra-State", "invoices": 0, "revenue": Decimal("0")}
        state_map[st_name]["invoices"] += 1
        state_map[st_name]["revenue"] += inv.total_amount

        rec = inv.receivable
        outstanding = rec.outstanding_amount if rec else inv.total_amount
        is_overdue = bool(rec and rec.outstanding_amount > 0 and rec.due_date < now)
        if inv.customer_id not in cust_map:
            cust_map[inv.customer_id] = {
                "customer_id": inv.customer_id,
                "customer_name": inv.buyer_name,
                "state": st_name,
                "invoice_count": 0,
                "revenue": Decimal("0"),
                "outstanding": Decimal("0"),
                "overdue_invoices": 0,
                "last_purchase_date": inv.invoice_date.isoformat(),
            }
        cm = cust_map[inv.customer_id]
        cm["invoice_count"] += 1
        cm["revenue"] += inv.total_amount
        cm["outstanding"] += outstanding
        if is_overdue:
            cm["overdue_invoices"] += 1
        if inv.invoice_date.isoformat() > cm["last_purchase_date"]:
            cm["last_purchase_date"] = inv.invoice_date.isoformat()

        for it in inv.items:
            total_units += it.quantity
            if it.product_id not in prod_map:
                prod_map[it.product_id] = {
                    "product_id": it.product_id,
                    "product_name": it.product_name,
                    "sku": it.product_sku,
                    "quantity": Decimal("0"),
                    "revenue": Decimal("0"),
                }
            prod_map[it.product_id]["quantity"] += it.quantity
            prod_map[it.product_id]["revenue"] += it.line_total

    avg_inv_val = (total_rev / len(curr_invoices)) if curr_invoices else Decimal("0")
    rev_growth = None
    if ps_dt and pe_dt:
        rev_growth = float(_q2(((total_rev - prev_rev) / prev_rev * Decimal("100")) if prev_rev > 0 else (Decimal("100") if total_rev > 0 else Decimal("0"))))

    products_list = []
    for p in prod_map.values():
        contrib = float(_q2((p["revenue"] / total_rev * Decimal("100")) if total_rev > 0 else Decimal("0")))
        products_list.append({
            "product_id": p["product_id"],
            "product_name": p["product_name"],
            "sku": p["sku"],
            "quantity": float(_q2(p["quantity"])),
            "revenue": float(_q2(p["revenue"])),
            "contribution_pct": contrib,
        })

    top_by_rev = sorted(products_list, key=lambda x: x["revenue"], reverse=True)[:10]
    top_by_qty = sorted(products_list, key=lambda x: x["quantity"], reverse=True)[:10]
    lowest_perf = sorted(products_list, key=lambda x: x["revenue"])[:5]

    customers_list = [
        {k: float(_q2(v)) if isinstance(v, Decimal) else v for k, v in c.items()}
        for c in cust_map.values()
    ]
    top_customers = sorted(customers_list, key=lambda x: x["revenue"], reverse=True)

    # Inactive customers check across all active customers
    cutoff = now - timedelta(days=max(1, inactive_days))
    all_customers = db.query(Customer).filter(Customer.is_active.is_(True)).all()
    latest_inv_by_cust: Dict[int, datetime] = {}
    for inv in db.query(SalesInvoice).filter(SalesInvoice.status != "cancelled").all():
        if inv.customer_id not in latest_inv_by_cust or inv.invoice_date > latest_inv_by_cust[inv.customer_id]:
            latest_inv_by_cust[inv.customer_id] = inv.invoice_date

    inactive_customers = []
    for c in all_customers:
        last_dt = latest_inv_by_cust.get(c.id)
        if last_dt is None or last_dt < cutoff:
            inactive_customers.append({
                "customer_id": c.id,
                "customer_name": c.name,
                "code": c.code,
                "last_invoice_date": last_dt.isoformat() if last_dt else "Never Ordered",
                "days_inactive": (now - last_dt).days if last_dt else None,
            })

    return {
        "period": period_label,
        "scoped_to_salesman": is_salesman,
        "overview": {
            "total_revenue": float(_q2(total_rev)),
            "previous_revenue": float(_q2(prev_rev)) if (ps_dt and pe_dt) else None,
            "revenue_growth_pct": rev_growth,
            "invoice_count": len(curr_invoices),
            "average_invoice_value": float(_q2(avg_inv_val)),
            "total_units_sold": float(_q2(total_units)),
        },
        "trends": {
            "daily": [{"date": k, "revenue": float(_q2(v))} for k, v in daily_map.items()],
            "weekly": [{"week": k, "revenue": float(_q2(v))} for k, v in weekly_map.items()],
            "monthly": [{"month": k, "revenue": float(_q2(v))} for k, v in monthly_map.items()],
        },
        "products": {
            "top_by_revenue": top_by_rev,
            "top_by_quantity": top_by_qty,
            "lowest_performing": lowest_perf,
            "all_products": top_by_rev,
        },
        "customers": {
            "top_customers": top_customers,
            "customers_with_overdue": [c for c in top_customers if c["overdue_invoices"] > 0],
            "inactive_customers": inactive_customers,
        },
        "geography": {
            "tamil_nadu_sales": float(_q2(tn_sales)),
            "other_state_sales": float(_q2(other_state_sales)),
            "intra_state_sales": float(_q2(intra_sales)),
            "inter_state_sales": float(_q2(inter_sales)),
            "state_wise": [
                {k: float(_q2(v)) if isinstance(v, Decimal) else v for k, v in s.items()}
                for s in state_map.values()
            ],
        },
    }


# ============================================================
# 3. INVENTORY INTELLIGENCE & THRESHOLDS
# ============================================================

def get_inventory_intelligence(db: Session, lookback_days: int = 30) -> Dict[str, Any]:
    items = db.query(InventoryItem).filter(InventoryItem.is_active.is_(True)).order_by(InventoryItem.code).all()
    balances = {b.inventory_item_id: b for b in db.query(StockBalance).all()}
    thresholds = {t.inventory_item_id: t for t in db.query(InventoryThreshold).options(joinedload(InventoryThreshold.preferred_supplier)).all()}

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    cutoff = now - timedelta(days=max(1, lookback_days))
    ledgers = db.query(StockLedger).filter(StockLedger.created_at >= cutoff).all()

    outward_by_item: Dict[int, List[StockLedger]] = {}
    for l in ledgers:
        if l.quantity_delta < 0 and l.source_type != "reconciliation_adjustment":
            outward_by_item.setdefault(l.inventory_item_id, []).append(l)

    # Check approved / partially dispatched orders demand for FG
    open_orders = (
        db.query(SalesOrder)
        .options(joinedload(SalesOrder.items))
        .filter(SalesOrder.status.in_(["approved", "partially_dispatched"]))
        .all()
    )
    fg_demand: Dict[str, Decimal] = {}
    for o in open_orders:
        for it in o.items:
            rem = max(Decimal("0"), it.ordered_quantity - it.dispatched_quantity)
            fg_demand[it.product_name.lower()] = fg_demand.get(it.product_name.lower(), Decimal("0")) + rem

    health_counts = {"total_items": len(items), "critical": 0, "low": 0, "healthy": 0, "overstocked": 0, "out_of_stock": 0}
    fg_available = Decimal("0")
    rm_available_value = Decimal("0")
    forecast_rows: List[Dict[str, Any]] = []
    insights: List[Dict[str, Any]] = []

    for it in items:
        bal = balances.get(it.id)
        avail = _q3(bal.quantity if bal else Decimal("0"))
        avg_cost = bal.avg_cost if (bal and bal.avg_cost > 0) else (it.opening_unit_cost or Decimal("0"))
        th = thresholds.get(it.id)

        min_stock = th.minimum_stock if th else Decimal("0.000")
        reorder_lvl = th.reorder_level if (th and th.reorder_level > 0) else it.reorder_level
        safety_stock = th.safety_stock if th else Decimal("0.000")
        max_stock = th.maximum_stock if th else Decimal("0.000")
        pref_sup = th.preferred_supplier.name if (th and th.preferred_supplier) else None

        if it.category == "finished_goods":
            fg_available += avail
        elif it.category == "raw_material":
            rm_available_value += _q2(avail * avg_cost)

        if avail <= Decimal("0"):
            health_counts["out_of_stock"] += 1

        if avail <= Decimal("0") or (min_stock > 0 and avail <= min_stock):
            risk = "critical"
            health_counts["critical"] += 1
        elif avail <= reorder_lvl:
            risk = "low"
            health_counts["low"] += 1
        elif max_stock > 0 and avail > max_stock:
            risk = "overstocked"
            health_counts["overstocked"] += 1
        else:
            risk = "healthy"
            health_counts["healthy"] += 1

        # Consumption history check: require at least 2 outward entries or measurable span
        out_entries = outward_by_item.get(it.id, [])
        total_out = sum((abs(l.quantity_delta) for l in out_entries), Decimal("0"))
        if len(out_entries) >= 2 and total_out > 0:
            avg_daily = _q3(total_out / Decimal(lookback_days))
            days_rem = float(_q2(avail / avg_daily)) if avg_daily > 0 else None
            days_label = f"{days_rem} days (based on {lookback_days}d consumption)"
        else:
            avg_daily = None
            days_rem = None
            days_label = "Insufficient usage history"

        suggested_reorder = Decimal("0.000")
        if risk in {"critical", "low"}:
            if max_stock > avail:
                suggested_reorder = _q3(max_stock - avail)
            elif reorder_lvl > avail:
                suggested_reorder = _q3((reorder_lvl * Decimal("2")) - avail)

        if risk in {"critical", "low"}:
            insights.append({
                "item_name": it.name,
                "item_code": it.code,
                "actual_value": float(avail),
                "threshold": float(reorder_lvl),
                "unit": it.base_unit,
                "risk": risk,
                "source": "StockBalance vs InventoryThreshold",
                "recommended_action": f"Create Purchase Order for {suggested_reorder} {it.base_unit}" if it.category != "finished_goods" else "Schedule Production Work Order",
            })

        forecast_rows.append({
            "inventory_item_id": it.id,
            "item_code": it.code,
            "item_name": it.name,
            "category": it.category,
            "unit": it.base_unit,
            "available_stock": float(avail),
            "minimum_stock": float(min_stock),
            "reorder_level": float(reorder_lvl),
            "safety_stock": float(safety_stock),
            "maximum_stock": float(max_stock),
            "preferred_supplier": pref_sup,
            "avg_daily_consumption": float(avg_daily) if avg_daily is not None else None,
            "estimated_days_remaining": days_rem,
            "days_remaining_display": days_label,
            "suggested_reorder_quantity": float(suggested_reorder),
            "risk_classification": risk,
            "stock_value": float(_q2(avail * avg_cost)),
        })

    return {
        "health": {
            **health_counts,
            "finished_goods_available": float(_q3(fg_available)),
            "raw_material_stock_value": float(_q2(rm_available_value)),
        },
        "items": forecast_rows,
        "reorder_candidates": [r for r in forecast_rows if r["risk_classification"] in {"critical", "low"}],
        "insights": insights,
    }


def list_inventory_thresholds(db: Session) -> List[Dict[str, Any]]:
    items = db.query(InventoryItem).order_by(InventoryItem.code).all()
    thresholds = {t.inventory_item_id: t for t in db.query(InventoryThreshold).options(joinedload(InventoryThreshold.preferred_supplier)).all()}
    result = []
    for it in items:
        th = thresholds.get(it.id)
        result.append({
            "id": th.id if th else None,
            "inventory_item_id": it.id,
            "item_code": it.code,
            "item_name": it.name,
            "category": it.category,
            "unit": it.base_unit,
            "minimum_stock": float(th.minimum_stock) if th else 0.0,
            "reorder_level": float(th.reorder_level) if th else float(it.reorder_level),
            "safety_stock": float(th.safety_stock) if th else 0.0,
            "maximum_stock": float(th.maximum_stock) if th else 0.0,
            "preferred_supplier_id": th.preferred_supplier_id if th else None,
            "preferred_supplier_name": th.preferred_supplier.name if (th and th.preferred_supplier) else None,
        })
    return result


def upsert_inventory_threshold(db: Session, payload: Dict[str, Any], current_user: User) -> Dict[str, Any]:
    if current_user.role.name not in {"owner", "admin", "production"}:
        raise HTTPException(status_code=403, detail="Not authorized to configure inventory thresholds")
    item_id = payload["inventory_item_id"]
    item = db.query(InventoryItem).filter(InventoryItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Inventory item not found")

    th = db.query(InventoryThreshold).filter(InventoryThreshold.inventory_item_id == item_id).first()
    if not th:
        th = InventoryThreshold(inventory_item_id=item_id)
        db.add(th)

    th.minimum_stock = _q3(payload.get("minimum_stock", 0))
    th.reorder_level = _q3(payload.get("reorder_level", item.reorder_level))
    th.safety_stock = _q3(payload.get("safety_stock", 0))
    th.maximum_stock = _q3(payload.get("maximum_stock", 0))
    th.preferred_supplier_id = payload.get("preferred_supplier_id")
    item.reorder_level = th.reorder_level

    record_audit(
        db=db,
        user_id=current_user.id,
        action="UPSERT_INVENTORY_THRESHOLD",
        entity_type="inventory_threshold",
        entity_id=item.id,
        details={"item_code": item.code, "reorder_level": str(th.reorder_level), "max": str(th.maximum_stock)},
    )
    db.commit()
    db.refresh(th)
    return {
        "id": th.id,
        "inventory_item_id": th.inventory_item_id,
        "minimum_stock": float(th.minimum_stock),
        "reorder_level": float(th.reorder_level),
        "safety_stock": float(th.safety_stock),
        "maximum_stock": float(th.maximum_stock),
        "preferred_supplier_id": th.preferred_supplier_id,
    }


# ============================================================
# 4. PRODUCTION INTELLIGENCE (REUSING PHASE 6 ENGINE)
# ============================================================

def get_production_intelligence(
    db: Session,
    date_preset: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Dict[str, Any]:
    rep = reporting.get_production_reports(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    runs = rep["run_register"]
    planned_total = sum(r["planned_output"] for r in runs if r["good_output"] > 0 or r["rejected_quantity"] > 0)
    good_total = rep["kpis"]["total_good_output"]
    avg_yield = round((good_total / planned_total) * 100, 2) if planned_total > 0 else 0.0

    mat_vars = [v for v in rep["variances"] if v["variance_type"] == "material_consumption"]
    avg_mat_var = round(sum(v["percentage_variance"] for v in mat_vars) / len(mat_vars), 2) if mat_vars else 0.0

    highlights = []
    for r in runs:
        if r["planned_output"] > 0 and r["good_output"] > 0:
            y_pct = round((r["good_output"] / r["planned_output"]) * 100, 2)
            rej_pct = round((r["rejected_quantity"] / (r["good_output"] + r["rejected_quantity"])) * 100, 2)
            if y_pct < 95:
                highlights.append({"work_order": r["work_order_number"], "type": "Low Yield", "metric": f"{y_pct}%", "detail": f"Good {r['good_output']} vs Planned {r['planned_output']}"})
            if rej_pct > 2:
                highlights.append({"work_order": r["work_order_number"], "type": "High Rejection Rate", "metric": f"{rej_pct}%", "detail": f"Rejected {r['rejected_quantity']} packets"})

    for v in mat_vars:
        if v["percentage_variance"] > 2:
            highlights.append({"work_order": v["work_order_number"], "type": "Excess Material Consumption", "metric": f"+{v['percentage_variance']}%", "detail": f"{v['item_name']}: Actual {v['actual_quantity']} vs Planned {v['planned_quantity']}"})

    return {
        "period": rep["period"],
        "kpis": {
            "total_runs": len(runs),
            "planned_output": planned_total,
            "actual_good_output": good_total,
            "rejected_output": rep["kpis"]["total_rejected_quantity"],
            "average_yield_pct": avg_yield,
            "material_consumption_variance_pct": avg_mat_var,
            "cost_per_unit": rep["kpis"]["avg_cost_per_packet"],
            "total_production_cost": rep["kpis"]["total_production_cost"],
        },
        "planned_vs_actual": runs,
        "yield_analysis": rep["yield_analysis"],
        "variances": rep["variances"],
        "costing_summary": rep["costing_summary"],
        "highlights": highlights,
        "warnings": rep["warnings"],
    }


# ============================================================
# 5. FINANCIAL HEALTH
# ============================================================

def get_financial_health(
    db: Session,
    date_preset: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Dict[str, Any]:
    s_dt, e_dt, ps_dt, pe_dt, period_label = resolve_intel_period(date_preset, start_date, end_date)
    fin = reporting.get_financial_summary(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    sales = reporting.get_sales_summary(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    collections = reporting.get_receivables_collections_report(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    ageing = get_receivables_ageing_report(db)

    # Payment method breakdown
    pay_q = _filter_dt(db.query(CustomerPayment).filter(CustomerPayment.status == "posted"), CustomerPayment.payment_date, s_dt, e_dt)
    method_map: Dict[str, Decimal] = {}
    for p in pay_q.all():
        method_map[p.payment_method] = method_map.get(p.payment_method, Decimal("0")) + p.amount_received

    invoiced_total = Decimal(str(fin["revenue_summary"]["total_invoiced_including_gst"]))
    collected_total = Decimal(str(collections["summary"]["total_received"]))
    outstanding_total = Decimal(str(fin["collection_summary"]["outstanding_receivables"]))

    collection_eff = float(_q2((collected_total / invoiced_total * Decimal("100")) if invoiced_total > 0 else Decimal("0")))
    outst_ratio = float(_q2((outstanding_total / invoiced_total * Decimal("100")) if invoiced_total > 0 else Decimal("0")))

    return {
        "period": period_label,
        "disclaimer": "Operational Financial Health summary. Distinguishes actual invoiced revenue, collected cash, and estimated gross contribution.",
        "revenue": {
            **fin["revenue_summary"],
            "monthly_sales": sales["monthly_trend"],
            "sales_by_customer": sales["top_customers"][:10],
        },
        "collections": {
            "total_received": float(_q2(collected_total)),
            "payment_method_breakdown": [{"method": k, "amount": float(_q2(v))} for k, v in method_map.items()],
            "collection_trend": collections["collection_trend"],
            "recent_payments": collections["payments"][:15],
        },
        "receivables": {
            "total_outstanding": float(_q2(outstanding_total)),
            "ageing_buckets": ageing["overall_summary"],
            "overdue_invoices": [inv for inv in ageing["invoice_ageing"] if inv["bucket"] != "current"],
        },
        "business_health": {
            "collection_efficiency_pct": collection_eff,
            "outstanding_to_sales_ratio_pct": outst_ratio,
            "recorded_production_cost": fin["production_cost_summary"]["total_recorded_production_cost"],
            "estimated_gross_contribution": fin["profitability_overview"]["estimated_gross_contribution"],
            "operating_expenses": "Not available — required accounting data is not tracked.",
            "supplier_payables": "Not available — required accounting data is not tracked.",
            "net_profit": "Not available — required accounting data is not tracked.",
        },
    }
