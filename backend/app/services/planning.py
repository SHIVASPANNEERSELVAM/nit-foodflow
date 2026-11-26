"""Phase 8: Advanced Production Planning (MRP), Automated Purchase Planning & Supplier Intelligence."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional
from fastapi import HTTPException
from sqlalchemy import desc, asc
from sqlalchemy.orm import Session, joinedload

from app.models import (
    User,
    Product,
    BOM,
    BOMItem,
    InventoryItem,
    StockBalance,
    InventoryThreshold,
    InventoryBatch,
    Supplier,
    Purchase,
    PurchaseItem,
    ProductionWorkOrder,
    ProductionRun,
    ProductionPlan,
    ProductionPlanMaterial,
    ProductionReservation,
    PurchaseSuggestion,
    SupplierInvoice,
)
from app.services.production import get_next_work_order_number
from app.services.audit import record_audit


def _q2(val: Any) -> Decimal:
    return Decimal(str(val or "0")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _q3(val: Any) -> Decimal:
    return Decimal(str(val or "0")).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def _eligible_stock_for_item(db: Session, item_id: int) -> Decimal:
    """
    Returns available stock excluding expired, quarantined, or rejected batches.
    If no batch records exist for the item yet, falls back to StockBalance.quantity.
    """
    batches = db.query(InventoryBatch).filter(InventoryBatch.inventory_item_id == item_id).all()
    if batches:
        now_date = datetime.now(timezone.utc).date()
        return _q3(
            sum(
                (
                    b.available_quantity
                    for b in batches
                    if b.batch_status in {"available", "partially_consumed"}
                    and b.quality_status == "approved"
                    and not (b.expiry_date and b.expiry_date.date() < now_date)
                ),
                Decimal("0"),
            )
        )
    bal = db.query(StockBalance).filter(StockBalance.inventory_item_id == item_id).first()
    return _q3(bal.quantity if bal else Decimal("0"))


# ============================================================
# 1. PRODUCTION PLANNING & MRP
# ============================================================

def create_production_plan(db: Session, payload: Dict[str, Any], current_user: User) -> Dict[str, Any]:
    if current_user.role.name not in {"owner", "admin", "production"}:
        raise HTTPException(status_code=403, detail="Not authorized to create production plans")

    product = db.query(Product).filter(Product.id == payload["product_id"]).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    bom = (
        db.query(BOM)
        .options(joinedload(BOM.items).joinedload(BOMItem.inventory_item))
        .filter(BOM.product_id == product.id, BOM.is_active.is_(True))
        .order_by(desc(BOM.version))
        .first()
    )
    if not bom:
        raise HTTPException(status_code=404, detail="No active BOM found for this product")

    target_qty = _q2(payload["target_quantity"])
    if target_qty <= Decimal("0.00"):
        raise HTTPException(status_code=400, detail="Target quantity must be greater than zero")

    batches_needed = target_qty / Decimal(str(bom.batch_yield_packets))
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    target_dt = datetime.fromisoformat(str(payload["target_date"]).replace("Z", "+00:00")).replace(tzinfo=None)

    prefix = f"PLAN-{now.strftime('%Y%m')}-"
    last = db.query(ProductionPlan).filter(ProductionPlan.plan_number.like(f"{prefix}%")).order_by(desc(ProductionPlan.id)).first()
    seq = int(last.plan_number.split("-")[-1]) + 1 if last else 1
    plan_no = f"{prefix}{seq:04d}"

    plan = ProductionPlan(
        plan_number=plan_no,
        product_id=product.id,
        bom_id=bom.id,
        target_quantity=target_qty,
        target_date=target_dt,
        status="draft",
        capacity_notes=str(payload.get("capacity_notes", "")),
        created_by=current_user.id,
    )
    db.add(plan)
    db.flush()

    total_est_cost = Decimal("0.00")
    for bi in bom.items:
        req_qty = _q3(bi.quantity * batches_needed)
        avail_qty = _eligible_stock_for_item(db, bi.inventory_item_id)
        shortage = max(Decimal("0.000"), _q3(req_qty - avail_qty))

        bal = db.query(StockBalance).filter(StockBalance.inventory_item_id == bi.inventory_item_id).first()
        unit_cost = bal.avg_cost if (bal and bal.avg_cost > 0) else (bi.inventory_item.opening_unit_cost or Decimal("0"))
        est_cost = _q2(req_qty * unit_cost)
        total_est_cost += est_cost

        db.add(ProductionPlanMaterial(
            plan_id=plan.id,
            inventory_item_id=bi.inventory_item_id,
            required_quantity=req_qty,
            available_quantity=avail_qty,
            reserved_quantity=Decimal("0.000"),
            shortage_quantity=shortage,
            unit=bi.unit,
            estimated_cost=est_cost,
        ))

    plan.estimated_material_cost = total_est_cost
    db.commit()
    return get_production_plan_detail(db, plan.id)


def get_production_plan_detail(db: Session, plan_id: int) -> Dict[str, Any]:
    plan = (
        db.query(ProductionPlan)
        .options(joinedload(ProductionPlan.product), joinedload(ProductionPlan.materials).joinedload(ProductionPlanMaterial.inventory_item))
        .filter(ProductionPlan.id == plan_id)
        .first()
    )
    if not plan:
        raise HTTPException(status_code=404, detail="Production plan not found")
    return {
        "id": plan.id,
        "plan_number": plan.plan_number,
        "product_id": plan.product_id,
        "product_name": plan.product.name if plan.product else "",
        "bom_id": plan.bom_id,
        "target_quantity": float(plan.target_quantity),
        "target_date": plan.target_date.isoformat(),
        "status": plan.status,
        "estimated_material_cost": float(plan.estimated_material_cost),
        "capacity_notes": plan.capacity_notes,
        "work_order_id": plan.work_order_id,
        "materials": [
            {
                "id": m.id,
                "inventory_item_id": m.inventory_item_id,
                "item_code": m.inventory_item.code if m.inventory_item else "",
                "item_name": m.inventory_item.name if m.inventory_item else "",
                "required_quantity": float(m.required_quantity),
                "available_quantity": float(m.available_quantity),
                "reserved_quantity": float(m.reserved_quantity),
                "shortage_quantity": float(m.shortage_quantity),
                "unit": m.unit,
                "estimated_cost": float(m.estimated_cost),
            }
            for m in plan.materials
        ],
    }


def approve_production_plan(db: Session, plan_id: int, current_user: User) -> Dict[str, Any]:
    if current_user.role.name not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Only Owner or Admin can approve production plans")
    plan = db.query(ProductionPlan).filter(ProductionPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Production plan not found")
    if plan.status not in {"draft", "pending_approval"}:
        raise HTTPException(status_code=400, detail=f"Cannot approve plan in '{plan.status}' status")

    plan.status = "approved"
    plan.approved_by = current_user.id
    plan.approved_at = datetime.now(timezone.utc).replace(tzinfo=None)
    record_audit(
        db=db, user_id=current_user.id, action="APPROVE_PRODUCTION_PLAN", entity_type="production_plan",
        entity_id=plan.id, details={"plan_number": plan.plan_number},
    )
    db.commit()
    return get_production_plan_detail(db, plan.id)


def reserve_plan_materials(db: Session, plan_id: int, current_user: User) -> Dict[str, Any]:
    if current_user.role.name not in {"owner", "admin", "production"}:
        raise HTTPException(status_code=403, detail="Not authorized to reserve production materials")
    plan = db.query(ProductionPlan).filter(ProductionPlan.id == plan_id).with_for_update().first()
    if not plan:
        raise HTTPException(status_code=404, detail="Production plan not found")
    _ = plan.materials
    if plan.status != "approved":
        raise HTTPException(status_code=400, detail="Only approved production plans can reserve materials")

    for m in plan.materials:
        already = m.reserved_quantity
        needed = _q3(m.required_quantity - already)
        if needed <= Decimal("0.000"):
            continue
        avail = _eligible_stock_for_item(db, m.inventory_item_id)
        to_reserve = min(needed, avail)
        if to_reserve > Decimal("0.000"):
            m.reserved_quantity = _q3(already + to_reserve)
            m.shortage_quantity = max(Decimal("0.000"), _q3(m.required_quantity - m.reserved_quantity))
            db.add(ProductionReservation(
                plan_id=plan.id,
                inventory_item_id=m.inventory_item_id,
                reserved_quantity=to_reserve,
                status="active",
                reserved_by=current_user.id,
            ))

    record_audit(
        db=db, user_id=current_user.id, action="MATERIAL_RESERVATION", entity_type="production_plan",
        entity_id=plan.id, details={"plan_number": plan.plan_number},
    )
    db.commit()
    return get_production_plan_detail(db, plan.id)


def convert_plan_to_work_order(db: Session, plan_id: int, current_user: User) -> Dict[str, Any]:
    if current_user.role.name not in {"owner", "admin", "production"}:
        raise HTTPException(status_code=403, detail="Not authorized to convert plan to work order")
    plan = db.query(ProductionPlan).options(joinedload(ProductionPlan.bom)).filter(ProductionPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Production plan not found")
    if plan.status != "approved":
        raise HTTPException(status_code=400, detail="Plan must be approved before converting to a work order")
    if plan.work_order_id:
        raise HTTPException(status_code=400, detail="Plan is already converted to a work order")

    wo_no = get_next_work_order_number(db)
    batches = (plan.target_quantity / Decimal(str(plan.bom.batch_yield_packets))).quantize(Decimal("0.01"))
    wo = ProductionWorkOrder(
        work_order_number=wo_no,
        product_id=plan.product_id,
        bom_id=plan.bom_id,
        bom_version=plan.bom.version,
        planned_batch_quantity=batches,
        planned_output_quantity=plan.target_quantity,
        planned_production_date=plan.target_date,
        status="planned",
        notes=f"Converted from Production Plan {plan.plan_number}",
        created_by=current_user.id,
    )
    db.add(wo)
    db.flush()

    plan.work_order_id = wo.id
    plan.status = "in_progress"
    db.commit()
    return {"plan_id": plan.id, "plan_number": plan.plan_number, "work_order_id": wo.id, "work_order_number": wo.work_order_number}


def get_production_calendar(db: Session) -> Dict[str, Any]:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    plans = db.query(ProductionPlan).options(joinedload(ProductionPlan.product), joinedload(ProductionPlan.materials)).order_by(asc(ProductionPlan.target_date)).all()
    wos = db.query(ProductionWorkOrder).options(joinedload(ProductionWorkOrder.product)).order_by(asc(ProductionWorkOrder.planned_production_date)).all()

    events: List[Dict[str, Any]] = []
    for p in plans:
        has_shortage = any(m.shortage_quantity > 0 for m in p.materials)
        is_delayed = p.status not in {"completed", "cancelled"} and p.target_date < now
        events.append({
            "type": "plan",
            "id": p.id,
            "reference": p.plan_number,
            "product_name": p.product.name if p.product else "",
            "target_quantity": float(p.target_quantity),
            "date": p.target_date.isoformat(),
            "status": "delayed" if is_delayed else p.status,
            "has_shortage": has_shortage,
        })
    for w in wos:
        is_delayed = w.status not in {"completed", "cancelled"} and w.planned_production_date < now
        events.append({
            "type": "work_order",
            "id": w.id,
            "reference": w.work_order_number,
            "product_name": w.product.name if w.product else "",
            "target_quantity": float(w.planned_output_quantity),
            "date": w.planned_production_date.isoformat(),
            "status": "delayed" if is_delayed else w.status,
            "has_shortage": False,
        })
    return {"events": events}


# ============================================================
# 2. AUTOMATED PURCHASE PLANNING
# ============================================================

def generate_purchase_suggestions(db: Session, current_user: User) -> Dict[str, Any]:
    if current_user.role.name not in {"owner", "admin", "production"}:
        raise HTTPException(status_code=403, detail="Not authorized to generate purchase suggestions")

    items = db.query(InventoryItem).filter(InventoryItem.category != "finished_goods", InventoryItem.is_active.is_(True)).all()
    thresholds = {t.inventory_item_id: t for t in db.query(InventoryThreshold).all()}

    # Sum draft/confirmed incoming PO quantities
    incoming_map: Dict[int, Decimal] = {}
    draft_pos = db.query(Purchase).options(joinedload(Purchase.items)).filter(Purchase.status == "draft").all()
    for po in draft_pos:
        for pi in po.items:
            incoming_map[pi.inventory_item_id] = incoming_map.get(pi.inventory_item_id, Decimal("0")) + pi.quantity

    # Sum shortages from approved/draft production plans
    plan_req_map: Dict[int, Decimal] = {}
    active_plans = db.query(ProductionPlan).options(joinedload(ProductionPlan.materials)).filter(ProductionPlan.status.in_(["draft", "pending_approval", "approved"])).all()
    for pl in active_plans:
        for pm in pl.materials:
            plan_req_map[pm.inventory_item_id] = plan_req_map.get(pm.inventory_item_id, Decimal("0")) + pm.required_quantity

    created: List[Dict[str, Any]] = []
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    for it in items:
        th = thresholds.get(it.id)
        safety = th.safety_stock if th else Decimal("0.000")
        reorder_lvl = th.reorder_level if (th and th.reorder_level > 0) else it.reorder_level
        plan_req = plan_req_map.get(it.id, Decimal("0.000"))
        req_qty = max(plan_req, reorder_lvl)
        avail = _eligible_stock_for_item(db, it.id)
        incoming = incoming_map.get(it.id, Decimal("0.000"))

        # Net Requirement = Required + Safety - Available - Incoming (clamped to >= 0)
        net_req = max(Decimal("0.000"), _q3(req_qty + safety - avail - incoming))
        if net_req <= Decimal("0.000"):
            continue

        # Prevent duplicate pending suggestions for same item & source
        src_type = "production_plan" if plan_req > reorder_lvl else "reorder_threshold"
        existing = (
            db.query(PurchaseSuggestion)
            .filter(PurchaseSuggestion.inventory_item_id == it.id, PurchaseSuggestion.source_type == src_type, PurchaseSuggestion.status == "pending")
            .first()
        )
        if existing:
            continue

        # Last & avg purchase price from confirmed POs
        hist = (
            db.query(PurchaseItem, Purchase)
            .join(Purchase, PurchaseItem.purchase_id == Purchase.id)
            .filter(PurchaseItem.inventory_item_id == it.id, Purchase.status == "confirmed")
            .order_by(desc(Purchase.purchase_date))
            .all()
        )
        last_price = hist[0][0].unit_rate if hist else (it.opening_unit_cost or Decimal("0"))
        avg_price = (sum((h[0].unit_rate for h in hist), Decimal("0")) / len(hist)) if hist else last_price
        pref_sup_id = th.preferred_supplier_id if th else (hist[0][1].supplier_id if hist else None)

        last_sug = db.query(PurchaseSuggestion).order_by(desc(PurchaseSuggestion.id)).first()
        seq = (last_sug.id + 1) if last_sug else 1
        sug_no = f"SUG-{now.strftime('%Y%m')}-{seq:04d}"

        sug = PurchaseSuggestion(
            suggestion_number=sug_no,
            inventory_item_id=it.id,
            source_type=src_type,
            source_id=f"MRP-{it.code}",
            required_quantity=req_qty,
            safety_stock=safety,
            available_eligible_stock=avail,
            incoming_po_quantity=incoming,
            recommended_quantity=net_req,
            preferred_supplier_id=pref_sup_id,
            last_purchase_price=last_price,
            avg_purchase_price=avg_price,
            lead_time_days=5,
            priority="high" if avail <= Decimal("0") else "medium",
            status="pending",
        )
        db.add(sug)
        db.flush()
        created.append({"id": sug.id, "suggestion_number": sug_no, "item_code": it.code, "recommended_quantity": float(net_req)})

    db.commit()
    return {"created_count": len(created), "created": created}


def convert_suggestions_to_draft_po(db: Session, suggestion_ids: List[int], supplier_id: int, current_user: User) -> Dict[str, Any]:
    if current_user.role.name not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Only Owner or Admin can convert purchase suggestions to draft POs")

    supplier = db.query(Supplier).filter(Supplier.id == supplier_id, Supplier.is_active.is_(True)).first()
    if not supplier:
        raise HTTPException(status_code=404, detail="Active supplier not found")

    sugs = db.query(PurchaseSuggestion).options(joinedload(PurchaseSuggestion.inventory_item)).filter(PurchaseSuggestion.id.in_(suggestion_ids), PurchaseSuggestion.status == "pending").all()
    if not sugs:
        raise HTTPException(status_code=400, detail="No pending purchase suggestions selected")

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    po_no = f"PO-MRP-{int(now.timestamp())}"
    po = Purchase(
        purchase_number=po_no,
        supplier_id=supplier.id,
        purchase_date=now,
        status="draft",
        notes=f"Auto-generated draft PO from {len(sugs)} MRP suggestion(s)",
        created_by=current_user.id,
    )
    db.add(po)
    db.flush()

    subtotal = Decimal("0")
    for s in sugs:
        rate = s.last_purchase_price or Decimal("0")
        line_sub = _q2(s.recommended_quantity * rate)
        subtotal += line_sub
        db.add(PurchaseItem(
            purchase_id=po.id,
            inventory_item_id=s.inventory_item_id,
            quantity=s.recommended_quantity,
            unit=s.inventory_item.base_unit if s.inventory_item else "kg",
            unit_rate=rate,
            tax_pct=Decimal("0"),
            line_subtotal=line_sub,
            line_tax=Decimal("0"),
            line_total=line_sub,
        ))
        s.status = "converted"
        s.converted_po_id = po.id

    po.subtotal = subtotal
    po.total_amount = subtotal
    record_audit(
        db=db, user_id=current_user.id, action="PURCHASE_SUGGESTION_APPROVED", entity_type="purchase",
        entity_id=po.id, details={"purchase_number": po_no, "suggestion_ids": suggestion_ids},
    )
    db.commit()
    return {"purchase_id": po.id, "purchase_number": po_no, "status": "draft", "items_count": len(sugs)}


# ============================================================
# 3. SUPPLIER PERFORMANCE INTELLIGENCE
# ============================================================

def get_supplier_performance(db: Session, supplier_id: Optional[int] = None) -> Dict[str, Any]:
    q = db.query(Supplier)
    if supplier_id:
        q = q.filter(Supplier.id == supplier_id)
    suppliers = q.order_by(Supplier.name).all()

    results: List[Dict[str, Any]] = []
    for s in suppliers:
        pos = db.query(Purchase).options(joinedload(Purchase.items)).filter(Purchase.supplier_id == s.id, Purchase.status == "confirmed").all()
        batches = db.query(InventoryBatch).filter(InventoryBatch.supplier_id == s.id).all()
        invs = db.query(SupplierInvoice).filter(SupplierInvoice.supplier_id == s.id).all()

        total_val = sum((p.total_amount for p in pos), Decimal("0"))
        outstanding_ap = sum((i.outstanding_amount for i in invs), Decimal("0"))

        accepted_qty = sum((b.initial_quantity for b in batches if b.quality_status == "approved"), Decimal("0"))
        rejected_qty = sum((b.initial_quantity for b in batches if b.quality_status in {"rejected", "quarantined"}), Decimal("0"))
        total_b_qty = accepted_qty + rejected_qty
        rej_rate = float(_q2((rejected_qty / total_b_qty * Decimal("100")) if total_b_qty > 0 else Decimal("0")))
        qual_score = float(_q2(Decimal("100") - Decimal(str(rej_rate))))

        # Delivery timing from purchase_date vs confirmed_at
        delays = []
        on_time = 0
        for p in pos:
            if p.confirmed_at and p.purchase_date:
                d = max(0, (p.confirmed_at.date() - p.purchase_date.date()).days)
                delays.append(d)
                if d <= 7:
                    on_time += 1
        avg_delivery = round(sum(delays) / len(delays), 1) if delays else None
        on_time_pct = round((on_time / len(delays)) * 100, 2) if delays else None

        if len(pos) == 0:
            score_display = "Insufficient History"
            overall_score = None
        else:
            deliv_component = on_time_pct if on_time_pct is not None else 100.0
            overall_score = round((deliv_component * 0.5) + (qual_score * 0.5), 2)
            score_display = f"{overall_score}/100"

        results.append({
            "supplier_id": s.id,
            "code": s.code,
            "name": s.name,
            "gstin": s.gstin,
            "payment_terms": s.payment_terms,
            "total_purchase_orders": len(pos),
            "total_purchase_value": float(_q2(total_val)),
            "avg_delivery_days": avg_delivery,
            "on_time_delivery_pct": on_time_pct,
            "accepted_quantity": float(_q3(accepted_qty)),
            "rejected_quantity": float(_q3(rejected_qty)),
            "quality_rejection_rate_pct": rej_rate,
            "outstanding_payable": float(_q2(outstanding_ap)),
            "overall_score": overall_score,
            "score_display": score_display,
        })

    return {
        "scoring_formula": "Overall Score = (On-Time Delivery % * 0.50) + (Quality Acceptance % * 0.50). Requires >= 1 confirmed purchase order.",
        "suppliers": results,
    }
