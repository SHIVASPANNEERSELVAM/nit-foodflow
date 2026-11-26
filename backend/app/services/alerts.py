"""Phase 7: Centralized Smart Alert Engine & Rule-Based Business Recommendation Engine."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
from fastapi import HTTPException
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session, joinedload

from app.models import (
    User,
    InventoryItem,
    StockBalance,
    InventoryThreshold,
    ProductionWorkOrder,
    ProductionRun,
    ProductionVariance,
    SalesOrder,
    SalesInvoice,
    CustomerReceivable,
    CustomerPayment,
    BusinessAlert,
    AlertAcknowledgement,
)
from app.services.stock_ledger import get_detailed_stock_reconciliation
from app.services.intelligence import get_inventory_intelligence, get_production_intelligence
from app.services.audit import record_audit


def _upsert_alert(
    db: Session,
    *,
    alert_type: str,
    category: str,
    priority: str,
    title: str,
    description: str,
    suggested_action: str,
    source_type: str,
    source_id: str,
    assigned_role: Optional[str] = None,
) -> Optional[BusinessAlert]:
    """
    Idempotent alert creator: avoids generating duplicate active/acknowledged alerts
    for the same (alert_type, source_type, source_id).
    """
    existing = (
        db.query(BusinessAlert)
        .filter(
            BusinessAlert.alert_type == alert_type,
            BusinessAlert.source_type == source_type,
            BusinessAlert.source_id == str(source_id),
            BusinessAlert.status.in_(["active", "acknowledged"]),
        )
        .first()
    )
    if existing:
        # Update description/priority if condition changed, without duplicating
        existing.priority = priority
        existing.description = description
        return None

    alert = BusinessAlert(
        alert_type=alert_type,
        category=category,
        priority=priority,
        title=title[:160],
        description=description,
        suggested_action=suggested_action,
        source_type=source_type,
        source_id=str(source_id),
        assigned_role=assigned_role,
        status="active",
        is_read=False,
    )
    db.add(alert)
    return alert


def evaluate_alerts(db: Session, current_user: Optional[User] = None) -> Dict[str, Any]:
    """
    Evaluates real ERP data across Inventory, Production, Sales, and Finance
    and creates idempotent alerts for actionable conditions.
    """
    created_count = 0
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    # 1. INVENTORY ALERTS
    inv_intel = get_inventory_intelligence(db)
    for it in inv_intel["items"]:
        if it["risk_classification"] == "critical":
            res = _upsert_alert(
                db,
                alert_type="critical_stock",
                category="inventory",
                priority="critical",
                title=f"Critical Stock: {it['item_name']} ({it['item_code']})",
                description=f"Available stock is {it['available_stock']} {it['unit']} (Minimum: {it['minimum_stock']} {it['unit']}, Reorder: {it['reorder_level']} {it['unit']}).",
                suggested_action=f"Reorder {it['suggested_reorder_quantity']} {it['unit']} immediately.",
                source_type="inventory_item",
                source_id=str(it["inventory_item_id"]),
                assigned_role="admin",
            )
            if res:
                created_count += 1
        elif it["risk_classification"] == "low":
            res = _upsert_alert(
                db,
                alert_type="low_stock",
                category="inventory",
                priority="high",
                title=f"Low Stock Reorder Alert: {it['item_name']}",
                description=f"Available stock ({it['available_stock']} {it['unit']}) is at or below reorder level ({it['reorder_level']} {it['unit']}).",
                suggested_action=f"Raise Purchase Order for {it['suggested_reorder_quantity']} {it['unit']}.",
                source_type="inventory_item",
                source_id=str(it["inventory_item_id"]),
                assigned_role="admin",
            )
            if res:
                created_count += 1

    recon = get_detailed_stock_reconciliation(db)
    for r in recon["items"]:
        if r["discrepancy"] != 0:
            res = _upsert_alert(
                db,
                alert_type="reconciliation_mismatch",
                category="inventory",
                priority="critical",
                title=f"Stock Reconciliation Mismatch: {r['item_name']}",
                description=f"Stored balance ({r['stored_stock_balance']}) differs from StockLedger sum ({r['ledger_closing_balance']}) by {r['discrepancy']} {r['unit']}.",
                suggested_action="Review Stock Ledger entries and apply an authorized reconciliation adjustment.",
                source_type="inventory_reconciliation",
                source_id=str(r["inventory_item_id"]),
                assigned_role="owner",
            )
            if res:
                created_count += 1

    # 2. PRODUCTION ALERTS
    prod_intel = get_production_intelligence(db)
    for h in prod_intel["highlights"]:
        atype = "low_yield" if h["type"] == "Low Yield" else ("high_rejection_rate" if h["type"] == "High Rejection Rate" else "high_material_consumption")
        prio = "high" if atype in {"low_yield", "high_rejection_rate"} else "medium"
        res = _upsert_alert(
            db,
            alert_type=atype,
            category="production",
            priority=prio,
            title=f"{h['type']} on {h['work_order']} ({h['metric']})",
            description=h["detail"],
            suggested_action="Review batch execution log, machine settings, and BOM material wastage.",
            source_type="production_work_order",
            source_id=f"{h['work_order']}:{atype}",
            assigned_role="production",
        )
        if res:
            created_count += 1

    # 3. SALES ALERTS (Dispatch Shortage & Large Pending Orders)
    fg_balances = {
        it.name.lower(): bal.quantity
        for bal, it in db.query(StockBalance, InventoryItem)
        .join(InventoryItem, StockBalance.inventory_item_id == InventoryItem.id)
        .filter(InventoryItem.category == "finished_goods")
        .all()
    }
    pending_orders = (
        db.query(SalesOrder)
        .options(joinedload(SalesOrder.items), joinedload(SalesOrder.customer))
        .filter(SalesOrder.status.in_(["submitted", "under_review", "approved", "partially_dispatched"]))
        .all()
    )
    for ord_obj in pending_orders:
        if ord_obj.status in {"approved", "partially_dispatched"}:
            for it in ord_obj.items:
                rem = it.ordered_quantity - it.dispatched_quantity
                avail = fg_balances.get(it.product_name.lower(), Decimal("0"))
                if rem > avail:
                    res = _upsert_alert(
                        db,
                        alert_type="dispatch_shortage",
                        category="sales",
                        priority="high",
                        title=f"Dispatch Shortage on {ord_obj.order_number}",
                        description=f"{it.product_name}: {rem} packets pending dispatch, but only {avail} packets available in warehouse.",
                        suggested_action="Schedule production batch or execute partial dispatch for available stock.",
                        source_type="sales_order",
                        source_id=str(ord_obj.id),
                        assigned_role="admin",
                    )
                    if res:
                        created_count += 1
                    break

    # 4. FINANCE ALERTS (Overdue Invoices & Unallocated Payments)
    overdue_recs = (
        db.query(CustomerReceivable)
        .options(joinedload(CustomerReceivable.invoice), joinedload(CustomerReceivable.customer))
        .filter(CustomerReceivable.outstanding_amount > Decimal("0"), CustomerReceivable.due_date < now)
        .all()
    )
    for rec in overdue_recs:
        days_over = (now.date() - rec.due_date.date()).days
        prio = "critical" if days_over > 30 else "high"
        inv_no = rec.invoice.invoice_number if rec.invoice else f"INV#{rec.invoice_id}"
        cust_name = rec.customer.name if rec.customer else f"Customer#{rec.customer_id}"
        res = _upsert_alert(
            db,
            alert_type="overdue_invoice",
            category="finance",
            priority=prio,
            title=f"Overdue Invoice {inv_no} — {cust_name}",
            description=f"Invoice {inv_no} is {days_over} day(s) overdue with INR {rec.outstanding_amount} outstanding.",
            suggested_action="Log payment follow-up reminder or contact customer accounts team.",
            source_type="sales_invoice",
            source_id=str(rec.invoice_id),
            assigned_role="accountant",
        )
        if res:
            created_count += 1

    unalloc_pays = (
        db.query(CustomerPayment)
        .options(joinedload(CustomerPayment.customer))
        .filter(CustomerPayment.status == "posted", CustomerPayment.unallocated_amount > Decimal("0"))
        .all()
    )
    for pay in unalloc_pays:
        cust_name = pay.customer.name if pay.customer else f"Customer#{pay.customer_id}"
        res = _upsert_alert(
            db,
            alert_type="unallocated_payment",
            category="finance",
            priority="medium",
            title=f"Unallocated Advance {pay.receipt_number} — {cust_name}",
            description=f"Receipt {pay.receipt_number} has INR {pay.unallocated_amount} unallocated customer advance.",
            suggested_action="Allocate available advance against open customer invoices.",
            source_type="customer_payment",
            source_id=str(pay.id),
            assigned_role="accountant",
        )
        if res:
            created_count += 1

    db.commit()
    return {"evaluated": True, "new_alerts_created": created_count}


def _allowed_alert_categories_for_role(role_name: str) -> Optional[set]:
    if role_name in {"owner", "admin"}:
        return None  # all categories
    if role_name == "accountant":
        return {"finance", "sales"}
    if role_name == "production":
        return {"inventory", "production"}
    if role_name == "salesman":
        return {"sales", "finance"}
    return set()


def list_alerts(
    db: Session,
    current_user: User,
    status: Optional[str] = None,
    category: Optional[str] = None,
    priority: Optional[str] = None,
    unread_only: bool = False,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 50,
) -> Dict[str, Any]:
    role_name = current_user.role.name
    allowed_cats = _allowed_alert_categories_for_role(role_name)

    q = db.query(BusinessAlert).options(joinedload(BusinessAlert.acknowledgements).joinedload(AlertAcknowledgement.user))
    if allowed_cats is not None:
        if not allowed_cats:
            return {"items": [], "total_count": 0, "unread_count": 0, "critical_count": 0, "page": page, "page_size": page_size}
        q = q.filter(BusinessAlert.category.in_(list(allowed_cats)))

    if status and status != "all":
        q = q.filter(BusinessAlert.status == status)
    if category and category != "all":
        q = q.filter(BusinessAlert.category == category)
    if priority and priority != "all":
        q = q.filter(BusinessAlert.priority == priority)
    if unread_only:
        q = q.filter(BusinessAlert.is_read.is_(False))
    if search:
        s = f"%{search.strip()}%"
        q = q.filter(or_(BusinessAlert.title.ilike(s), BusinessAlert.description.ilike(s)))

    all_alerts = q.order_by(desc(BusinessAlert.created_at), desc(BusinessAlert.id)).all()

    # For salesman, scope overdue_invoice/unallocated_payment/dispatch_shortage to their own orders if applicable
    if role_name == "salesman":
        own_cust_ids = {
            o.customer_id
            for o in db.query(SalesOrder).filter(SalesOrder.salesman_id == current_user.id).all()
        }
        own_order_ids = {
            str(o.id)
            for o in db.query(SalesOrder).filter(SalesOrder.salesman_id == current_user.id).all()
        }
        own_inv_ids = {
            str(i.id)
            for i in db.query(SalesInvoice).filter(SalesInvoice.customer_id.in_(own_cust_ids)).all()
        } if own_cust_ids else set()
        filtered = []
        for a in all_alerts:
            if a.source_type == "sales_order" and a.source_id not in own_order_ids:
                continue
            if a.source_type == "sales_invoice" and a.source_id not in own_inv_ids:
                continue
            if a.source_type == "customer_payment":
                continue
            filtered.append(a)
        all_alerts = filtered

    total = len(all_alerts)
    unread_count = sum(1 for a in all_alerts if not a.is_read and a.status != "resolved")
    critical_count = sum(1 for a in all_alerts if a.priority == "critical" and a.status != "resolved")

    start = (max(1, page) - 1) * page_size
    paged = all_alerts[start : start + page_size]

    return {
        "items": [
            {
                "id": a.id,
                "alert_type": a.alert_type,
                "category": a.category,
                "priority": a.priority,
                "title": a.title,
                "description": a.description,
                "suggested_action": a.suggested_action,
                "source_type": a.source_type,
                "source_id": a.source_id,
                "assigned_role": a.assigned_role,
                "is_read": a.is_read,
                "status": a.status,
                "created_at": a.created_at.isoformat(),
                "resolved_at": a.resolved_at.isoformat() if a.resolved_at else None,
                "acknowledgements": [
                    {
                        "id": ack.id,
                        "action": ack.action,
                        "user_name": ack.user.full_name if ack.user else "System",
                        "acknowledged_at": ack.acknowledged_at.isoformat(),
                        "resolution_note": ack.resolution_note,
                    }
                    for ack in a.acknowledgements
                ],
            }
            for a in paged
        ],
        "total_count": total,
        "unread_count": unread_count,
        "critical_count": critical_count,
        "page": page,
        "page_size": page_size,
    }


def get_alert_detail(db: Session, alert_id: int, current_user: User) -> Dict[str, Any]:
    alert = (
        db.query(BusinessAlert)
        .options(joinedload(BusinessAlert.acknowledgements).joinedload(AlertAcknowledgement.user))
        .filter(BusinessAlert.id == alert_id)
        .first()
    )
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    allowed = _allowed_alert_categories_for_role(current_user.role.name)
    if allowed is not None and alert.category not in allowed:
        raise HTTPException(status_code=403, detail="You do not have permission to view this alert")
    return {
        "id": alert.id,
        "alert_type": alert.alert_type,
        "category": alert.category,
        "priority": alert.priority,
        "title": alert.title,
        "description": alert.description,
        "suggested_action": alert.suggested_action,
        "source_type": alert.source_type,
        "source_id": alert.source_id,
        "status": alert.status,
        "is_read": alert.is_read,
        "created_at": alert.created_at.isoformat(),
        "resolved_at": alert.resolved_at.isoformat() if alert.resolved_at else None,
        "acknowledgements": [
            {
                "id": ack.id,
                "action": ack.action,
                "user_name": ack.user.full_name if ack.user else "System",
                "acknowledged_at": ack.acknowledged_at.isoformat(),
                "resolution_note": ack.resolution_note,
            }
            for ack in alert.acknowledgements
        ],
    }


def acknowledge_alert(db: Session, alert_id: int, current_user: User, note: str = "") -> Dict[str, Any]:
    if current_user.role.name not in {"owner", "admin", "accountant", "production"}:
        raise HTTPException(status_code=403, detail="Not authorized to acknowledge alerts")
    alert = db.query(BusinessAlert).filter(BusinessAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    allowed = _allowed_alert_categories_for_role(current_user.role.name)
    if allowed is not None and alert.category not in allowed:
        raise HTTPException(status_code=403, detail="Not authorized for this alert category")

    alert.is_read = True
    if alert.status == "active":
        alert.status = "acknowledged"
    ack = AlertAcknowledgement(
        alert_id=alert.id,
        user_id=current_user.id,
        action="acknowledged",
        resolution_note=note.strip(),
    )
    db.add(ack)
    record_audit(db=db, user_id=current_user.id, action="ACKNOWLEDGE_ALERT", entity_type="business_alert", entity_id=alert.id, details={"note": note})
    db.commit()
    return {"id": alert.id, "status": alert.status, "is_read": alert.is_read}


def resolve_alert(db: Session, alert_id: int, current_user: User, resolution_note: str) -> Dict[str, Any]:
    if current_user.role.name not in {"owner", "admin", "accountant", "production"}:
        raise HTTPException(status_code=403, detail="Not authorized to resolve alerts")
    if not resolution_note or len(resolution_note.strip()) < 3:
        raise HTTPException(status_code=400, detail="Resolution note is required to resolve an alert")

    alert = db.query(BusinessAlert).filter(BusinessAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    allowed = _allowed_alert_categories_for_role(current_user.role.name)
    if allowed is not None and alert.category not in allowed:
        raise HTTPException(status_code=403, detail="Not authorized for this alert category")

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    alert.is_read = True
    alert.status = "resolved"
    alert.resolved_at = now
    ack = AlertAcknowledgement(
        alert_id=alert.id,
        user_id=current_user.id,
        action="resolved",
        resolution_note=resolution_note.strip(),
    )
    db.add(ack)
    record_audit(db=db, user_id=current_user.id, action="RESOLVE_ALERT", entity_type="business_alert", entity_id=alert.id, details={"resolution_note": resolution_note.strip()})
    db.commit()
    return {"id": alert.id, "status": alert.status, "resolved_at": alert.resolved_at.isoformat()}


# ============================================================
# 2. RULE-BASED BUSINESS RECOMMENDATION ENGINE
# ============================================================

def get_business_recommendations(db: Session, current_user: User) -> List[Dict[str, Any]]:
    role = current_user.role.name
    recs: List[Dict[str, Any]] = []
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    # Inventory & Reorder Recommendations (Owner, Admin, Production)
    if role in {"owner", "admin", "production"}:
        inv_intel = get_inventory_intelligence(db)
        for it in inv_intel["reorder_candidates"]:
            recs.append({
                "id": f"rec-reorder-{it['item_code']}",
                "category": "inventory",
                "priority": "high" if it["risk_classification"] == "critical" else "medium",
                "title": f"Reorder {it['item_name']} ({it['item_code']})",
                "explanation": f"Available stock ({it['available_stock']} {it['unit']}) is below configured reorder threshold ({it['reorder_level']} {it['unit']}). {it['days_remaining_display']}.",
                "supporting_data": f"Available: {it['available_stock']} {it['unit']} | Reorder Level: {it['reorder_level']} {it['unit']}",
                "expected_impact": f"Potential prevention of raw material stock-out; estimated reorder quantity: {it['suggested_reorder_quantity']} {it['unit']}.",
                "suggested_next_action": "Create a draft Purchase Order for the preferred supplier" if it["category"] != "finished_goods" else "Schedule a Production Work Order",
                "source_record": f"InventoryItem:{it['item_code']}",
                "target_module": "Purchases" if it["category"] != "finished_goods" else "Production",
            })

        # Production Wastage / Yield Recommendations
        prod_intel = get_production_intelligence(db)
        for h in prod_intel["highlights"]:
            recs.append({
                "id": f"rec-prod-{h['work_order']}-{h['type']}",
                "category": "production",
                "priority": "high" if h["type"] in {"Low Yield", "High Rejection Rate"} else "medium",
                "title": f"Review {h['type']} on {h['work_order']}",
                "explanation": f"{h['detail']} ({h['metric']}). Requires review against BOM allowance and floor execution.",
                "supporting_data": f"Work Order: {h['work_order']} | Variance: {h['metric']}",
                "expected_impact": "Potential reduction in per-packet manufacturing cost and material wastage.",
                "suggested_next_action": "Inspect production batch logs and operator consumption notes",
                "source_record": f"WorkOrder:{h['work_order']}",
                "target_module": "Production",
            })

    # Finance / Collections Recommendations (Owner, Admin, Accountant)
    if role in {"owner", "admin", "accountant"}:
        overdue = (
            db.query(CustomerReceivable)
            .options(joinedload(CustomerReceivable.invoice), joinedload(CustomerReceivable.customer))
            .filter(CustomerReceivable.outstanding_amount > Decimal("0"), CustomerReceivable.due_date < now)
            .all()
        )
        for rec in overdue[:5]:
            inv_no = rec.invoice.invoice_number if rec.invoice else f"INV#{rec.invoice_id}"
            cust_name = rec.customer.name if rec.customer else f"Customer#{rec.customer_id}"
            days_over = (now.date() - rec.due_date.date()).days
            recs.append({
                "id": f"rec-overdue-{rec.invoice_id}",
                "category": "finance",
                "priority": "critical" if days_over > 30 else "high",
                "title": f"Follow up with {cust_name} on overdue invoice {inv_no}",
                "explanation": f"Invoice {inv_no} is {days_over} day(s) past due date with INR {rec.outstanding_amount} remaining unpaid.",
                "supporting_data": f"Outstanding: INR {rec.outstanding_amount} | Days Overdue: {days_over}",
                "expected_impact": f"Potential cash recovery of INR {rec.outstanding_amount}.",
                "suggested_next_action": "Record a payment reminder (Phone/WhatsApp/Email) in Payments & Ledger",
                "source_record": f"SalesInvoice:{inv_no}",
                "target_module": "Payments & Ledger",
            })

    return recs
