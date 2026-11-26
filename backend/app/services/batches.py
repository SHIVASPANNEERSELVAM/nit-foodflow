"""Phase 8: Batch & Lot Traceability, Expiry Management, FEFO Allocation & Quarantine/Write-Off Service."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional
from fastapi import HTTPException
from sqlalchemy import asc, desc
from sqlalchemy.orm import Session, joinedload

from app.models import (
    User,
    InventoryItem,
    StockBalance,
    Supplier,
    Purchase,
    ProductionWorkOrder,
    Product,
    BOM,
    InventoryBatch,
    BatchMovement,
    ProductionBatchConsumption,
    FinishedGoodsBatch,
    BatchAllocation,
    ExpiryAction,
)
from app.services.stock_ledger import post_stock_movement
from app.services.audit import record_audit


def _q3(val: Any) -> Decimal:
    return Decimal(str(val or "0")).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def _q4(val: Any) -> Decimal:
    return Decimal(str(val or "0")).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def _parse_dt(val: Any) -> Optional[datetime]:
    if not val:
        return None
    if isinstance(val, datetime):
        return val.replace(tzinfo=None) if val.tzinfo else val
    try:
        dt = datetime.fromisoformat(str(val).replace("Z", "+00:00"))
        return dt.replace(tzinfo=None) if dt.tzinfo else dt
    except Exception:
        return None


def classify_expiry(expiry_date: Optional[datetime], warning_days: int = 30, now: Optional[datetime] = None) -> Dict[str, Any]:
    if not expiry_date:
        return {"category": "no_expiry", "days_to_expiry": None}
    ref = now or datetime.now(timezone.utc).replace(tzinfo=None)
    days = (expiry_date.date() - ref.date()).days
    if days < 0:
        cat = "expired"
    elif days <= 7:
        cat = "critical"
    elif days <= warning_days:
        cat = "warning"
    elif days <= 60:
        cat = "upcoming"
    else:
        cat = "healthy"
    return {"category": cat, "days_to_expiry": days}


def create_batch(db: Session, payload: Dict[str, Any], current_user: User) -> InventoryBatch:
    if current_user.role.name not in {"owner", "admin", "production"}:
        raise HTTPException(status_code=403, detail="Not authorized to create inventory batches")

    batch_no = str(payload.get("batch_number", "")).strip().upper()
    if not batch_no:
        raise HTTPException(status_code=400, detail="Batch number is required")

    if db.query(InventoryBatch).filter(InventoryBatch.batch_number == batch_no).first():
        raise HTTPException(status_code=409, detail=f"Batch '{batch_no}' already exists")

    item = db.query(InventoryItem).filter(InventoryItem.id == payload["inventory_item_id"]).first()
    if not item:
        raise HTTPException(status_code=404, detail="Inventory item not found")

    init_qty = _q3(payload.get("initial_quantity", 0))
    if init_qty <= Decimal("0.000"):
        raise HTTPException(status_code=400, detail="Initial batch quantity must be greater than zero")

    mfg_dt = _parse_dt(payload.get("manufacturing_date"))
    exp_dt = _parse_dt(payload.get("expiry_date"))
    if not exp_dt and item.expiry_tracking_enabled and item.shelf_life_duration:
        base_dt = mfg_dt or datetime.now(timezone.utc).replace(tzinfo=None)
        days = item.shelf_life_duration * (30 if item.shelf_life_unit == "months" else 1)
        exp_dt = base_dt + timedelta(days=days)

    qual = str(payload.get("quality_status", "approved")).lower()
    b_status = "quarantined" if qual == "quarantined" else ("rejected" if qual == "rejected" else "available")
    if exp_dt and exp_dt.date() < datetime.now(timezone.utc).date():
        b_status = "expired"

    batch = InventoryBatch(
        batch_number=batch_no,
        inventory_item_id=item.id,
        supplier_id=payload.get("supplier_id"),
        purchase_id=payload.get("purchase_id"),
        production_work_order_id=payload.get("production_work_order_id"),
        goods_receipt_ref=str(payload.get("goods_receipt_ref", "")),
        manufacturing_date=mfg_dt,
        expiry_date=exp_dt,
        initial_quantity=init_qty,
        available_quantity=init_qty,
        reserved_quantity=Decimal("0.000"),
        unit=payload.get("unit") or item.base_unit,
        unit_cost=_q4(payload.get("unit_cost", item.opening_unit_cost or 0)),
        batch_status=b_status,
        quality_status=qual,
        notes=str(payload.get("notes", "")),
        created_by=current_user.id,
    )
    db.add(batch)
    db.flush()

    db.add(BatchMovement(
        batch_id=batch.id,
        movement_type="receipt",
        quantity_delta=init_qty,
        source_type=str(payload.get("source_type", "manual_batch_receipt")),
        source_id=str(payload.get("source_id", batch_no)),
        notes=f"Batch {batch_no} created",
        created_by=current_user.id,
    ))

    record_audit(
        db=db,
        user_id=current_user.id,
        action="BATCH_CREATED",
        entity_type="inventory_batch",
        entity_id=batch.id,
        details={"batch_number": batch_no, "item_code": item.code, "quantity": str(init_qty), "source_document": batch.goods_receipt_ref},
    )
    db.commit()
    db.refresh(batch)
    return batch


def consume_batch(
    db: Session,
    *,
    batch_id: int,
    quantity: Decimal,
    source_type: str,
    source_id: str,
    current_user: User,
    work_order_id: Optional[int] = None,
    notes: str = "",
) -> InventoryBatch:
    if current_user.role.name not in {"owner", "admin", "production"}:
        raise HTTPException(status_code=403, detail="Not authorized to consume batches")

    batch = db.query(InventoryBatch).filter(InventoryBatch.id == batch_id).with_for_update().first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    if batch.batch_status in {"expired", "quarantined", "rejected", "consumed"} or batch.quality_status in {"quarantined", "rejected"}:
        raise HTTPException(status_code=400, detail=f"Batch {batch.batch_number} is {batch.batch_status}/{batch.quality_status} and cannot be consumed")

    if batch.expiry_date and batch.expiry_date.date() < datetime.now(timezone.utc).date():
        batch.batch_status = "expired"
        db.commit()
        raise HTTPException(status_code=400, detail=f"Batch {batch.batch_number} is expired and cannot be consumed")

    qty = _q3(quantity)
    if qty <= Decimal("0.000"):
        raise HTTPException(status_code=400, detail="Consumption quantity must be positive")

    if qty > batch.available_quantity:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient batch quantity in {batch.batch_number}. Available: {batch.available_quantity}, Requested: {qty}",
        )

    prev_qty = batch.available_quantity
    batch.available_quantity = _q3(batch.available_quantity - qty)
    batch.batch_status = "consumed" if batch.available_quantity == Decimal("0.000") else "partially_consumed"

    db.add(BatchMovement(
        batch_id=batch.id,
        movement_type="consumption",
        quantity_delta=-qty,
        source_type=source_type,
        source_id=str(source_id),
        notes=notes or f"Consumed {qty} from {batch.batch_number}",
        created_by=current_user.id,
    ))

    if work_order_id:
        db.add(ProductionBatchConsumption(
            work_order_id=work_order_id,
            raw_batch_id=batch.id,
            inventory_item_id=batch.inventory_item_id,
            quantity_consumed=qty,
            unit_cost=batch.unit_cost,
        ))

    record_audit(
        db=db,
        user_id=current_user.id,
        action="BATCH_CONSUMED",
        entity_type="inventory_batch",
        entity_id=batch.id,
        details={
            "batch_number": batch.batch_number,
            "previous_values": {"available_quantity": str(prev_qty)},
            "new_values": {"available_quantity": str(batch.available_quantity)},
            "source_document": f"{source_type}:{source_id}",
        },
    )
    db.commit()
    db.refresh(batch)
    return batch


def create_finished_goods_batch_record(
    db: Session,
    *,
    work_order_id: int,
    batch_number: str,
    good_quantity: Decimal,
    rejected_quantity: Decimal,
    expiry_date: Optional[datetime],
    current_user: User,
) -> Dict[str, Any]:
    if current_user.role.name not in {"owner", "admin", "production"}:
        raise HTTPException(status_code=403, detail="Not authorized to create finished goods batches")

    wo = db.query(ProductionWorkOrder).options(joinedload(ProductionWorkOrder.product)).filter(ProductionWorkOrder.id == work_order_id).first()
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")

    fg_item = db.query(InventoryItem).filter(InventoryItem.category == "finished_goods", InventoryItem.name.ilike(f"%{wo.product.name[:10]}%")).first()
    if not fg_item:
        fg_item = db.query(InventoryItem).filter(InventoryItem.category == "finished_goods").first()
    if not fg_item:
        raise HTTPException(status_code=404, detail="Finished goods inventory item not found")

    batch = create_batch(
        db,
        {
            "batch_number": batch_number,
            "inventory_item_id": fg_item.id,
            "production_work_order_id": wo.id,
            "goods_receipt_ref": wo.work_order_number,
            "manufacturing_date": wo.actual_production_date or datetime.now(timezone.utc),
            "expiry_date": expiry_date,
            "initial_quantity": good_quantity,
            "unit": fg_item.base_unit,
            "unit_cost": wo.cost_summary.cost_per_packet if wo.cost_summary else Decimal("0"),
            "source_type": "production_output",
            "source_id": wo.work_order_number,
        },
        current_user,
    )

    fg_batch = FinishedGoodsBatch(
        batch_id=batch.id,
        work_order_id=wo.id,
        product_id=wo.product_id,
        bom_id=wo.bom_id,
        bom_version=wo.bom_version,
        good_quantity=_q3(good_quantity),
        rejected_quantity=_q3(rejected_quantity),
        production_date=batch.manufacturing_date or datetime.now(timezone.utc),
        expiry_date=batch.expiry_date,
    )
    db.add(fg_batch)
    db.commit()
    return {"batch_id": batch.id, "batch_number": batch.batch_number, "work_order_number": wo.work_order_number}


def get_batch_genealogy(db: Session, batch_id: int) -> Dict[str, Any]:
    batch = (
        db.query(InventoryBatch)
        .options(joinedload(InventoryBatch.inventory_item), joinedload(InventoryBatch.supplier), joinedload(InventoryBatch.movements))
        .filter(InventoryBatch.id == batch_id)
        .first()
    )
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    # Backward traceability: if this is a finished goods batch
    fg_record = (
        db.query(FinishedGoodsBatch)
        .options(joinedload(FinishedGoodsBatch.work_order), joinedload(FinishedGoodsBatch.product))
        .filter(FinishedGoodsBatch.batch_id == batch.id)
        .first()
    )
    backward_raw_batches: List[Dict[str, Any]] = []
    if fg_record:
        consumptions = (
            db.query(ProductionBatchConsumption)
            .options(joinedload(ProductionBatchConsumption.raw_batch).joinedload(InventoryBatch.supplier), joinedload(ProductionBatchConsumption.inventory_item))
            .filter(ProductionBatchConsumption.work_order_id == fg_record.work_order_id)
            .all()
        )
        for c in consumptions:
            backward_raw_batches.append({
                "raw_batch_id": c.raw_batch_id,
                "raw_batch_number": c.raw_batch.batch_number if c.raw_batch else "",
                "item_name": c.inventory_item.name if c.inventory_item else "",
                "supplier_name": c.raw_batch.supplier.name if (c.raw_batch and c.raw_batch.supplier) else "Opening / Internal",
                "quantity_consumed": float(c.quantity_consumed),
                "unit_cost": float(c.unit_cost),
            })

    # Forward traceability: if this raw/packaging batch was consumed in production runs
    forward_fg_batches: List[Dict[str, Any]] = []
    used_in = (
        db.query(ProductionBatchConsumption)
        .options(joinedload(ProductionBatchConsumption.work_order))
        .filter(ProductionBatchConsumption.raw_batch_id == batch.id)
        .all()
    )
    for u in used_in:
        fg_b = (
            db.query(FinishedGoodsBatch)
            .options(joinedload(FinishedGoodsBatch.batch), joinedload(FinishedGoodsBatch.product))
            .filter(FinishedGoodsBatch.work_order_id == u.work_order_id)
            .first()
        )
        forward_fg_batches.append({
            "work_order_id": u.work_order_id,
            "work_order_number": u.work_order.work_order_number if u.work_order else "",
            "quantity_consumed": float(u.quantity_consumed),
            "fg_batch_id": fg_b.batch_id if fg_b else None,
            "fg_batch_number": fg_b.batch.batch_number if (fg_b and fg_b.batch) else "Pending FG Batch",
            "product_name": fg_b.product.name if (fg_b and fg_b.product) else "",
        })

    return {
        "batch": {
            "id": batch.id,
            "batch_number": batch.batch_number,
            "item_code": batch.inventory_item.code if batch.inventory_item else "",
            "item_name": batch.inventory_item.name if batch.inventory_item else "",
            "category": batch.inventory_item.category if batch.inventory_item else "",
            "supplier_name": batch.supplier.name if batch.supplier else None,
            "goods_receipt_ref": batch.goods_receipt_ref,
            "initial_quantity": float(batch.initial_quantity),
            "available_quantity": float(batch.available_quantity),
            "unit": batch.unit,
            "batch_status": batch.batch_status,
            "quality_status": batch.quality_status,
            "manufacturing_date": batch.manufacturing_date.isoformat() if batch.manufacturing_date else None,
            "expiry_date": batch.expiry_date.isoformat() if batch.expiry_date else None,
        },
        "backward_traceability": {
            "work_order_number": fg_record.work_order.work_order_number if (fg_record and fg_record.work_order) else None,
            "bom_version": fg_record.bom_version if fg_record else None,
            "good_quantity": float(fg_record.good_quantity) if fg_record else None,
            "rejected_quantity": float(fg_record.rejected_quantity) if fg_record else None,
            "raw_batches_consumed": backward_raw_batches,
        },
        "forward_traceability": forward_fg_batches,
        "movements": [
            {
                "id": m.id,
                "movement_type": m.movement_type,
                "quantity_delta": float(m.quantity_delta),
                "source_type": m.source_type,
                "source_id": m.source_id,
                "notes": m.notes,
                "created_at": m.created_at.isoformat(),
            }
            for m in batch.movements
        ],
    }


def list_batches_with_expiry(
    db: Session,
    item_id: Optional[int] = None,
    supplier_id: Optional[int] = None,
    expiry_category: Optional[str] = None,
    search: Optional[str] = None,
) -> Dict[str, Any]:
    q = db.query(InventoryBatch).options(joinedload(InventoryBatch.inventory_item), joinedload(InventoryBatch.supplier))
    if item_id:
        q = q.filter(InventoryBatch.inventory_item_id == item_id)
    if supplier_id:
        q = q.filter(InventoryBatch.supplier_id == supplier_id)
    if search:
        s = f"%{search.strip()}%"
        q = q.filter(InventoryBatch.batch_number.ilike(s))

    batches = q.order_by(asc(InventoryBatch.expiry_date), desc(InventoryBatch.id)).all()
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    summary = {"expired": 0, "critical": 0, "warning": 0, "upcoming": 0, "healthy": 0, "qty_at_risk": Decimal("0"), "value_at_risk": Decimal("0")}
    rows: List[Dict[str, Any]] = []

    for b in batches:
        warn_days = b.inventory_item.default_expiry_warning_days if b.inventory_item else 30
        exp_info = classify_expiry(b.expiry_date, warning_days=warn_days, now=now)
        cat = exp_info["category"]

        if b.available_quantity > 0 and cat in {"expired", "critical", "warning", "upcoming", "healthy"}:
            summary[cat] += 1
            if cat in {"expired", "critical", "warning"}:
                summary["qty_at_risk"] += b.available_quantity
                summary["value_at_risk"] += b.available_quantity * b.unit_cost

        if expiry_category and expiry_category != "all" and cat != expiry_category:
            continue

        rows.append({
            "id": b.id,
            "batch_number": b.batch_number,
            "inventory_item_id": b.inventory_item_id,
            "item_code": b.inventory_item.code if b.inventory_item else "",
            "item_name": b.inventory_item.name if b.inventory_item else "",
            "supplier_name": b.supplier.name if b.supplier else None,
            "goods_receipt_ref": b.goods_receipt_ref,
            "manufacturing_date": b.manufacturing_date.isoformat() if b.manufacturing_date else None,
            "expiry_date": b.expiry_date.isoformat() if b.expiry_date else None,
            "expiry_category": cat,
            "days_to_expiry": exp_info["days_to_expiry"],
            "initial_quantity": float(b.initial_quantity),
            "available_quantity": float(b.available_quantity),
            "reserved_quantity": float(b.reserved_quantity),
            "unit": b.unit,
            "unit_cost": float(b.unit_cost),
            "batch_status": b.batch_status,
            "quality_status": b.quality_status,
        })

    return {
        "summary": {
            "expired_count": summary["expired"],
            "expiring_7_days": summary["critical"],
            "expiring_30_days": summary["warning"],
            "expiring_60_days": summary["upcoming"],
            "healthy_count": summary["healthy"],
            "total_quantity_at_risk": float(_q3(summary["qty_at_risk"])),
            "estimated_value_at_risk": float(Decimal(str(summary["value_at_risk"])).quantize(Decimal("0.01"))),
        },
        "items": rows,
    }


def allocate_batches_fefo(
    db: Session,
    *,
    inventory_item_id: int,
    quantity_needed: Decimal,
    reference_type: str,
    reference_id: str,
    current_user: User,
    override_batch_id: Optional[int] = None,
    override_reason: str = "",
) -> List[Dict[str, Any]]:
    if current_user.role.name not in {"owner", "admin", "production"}:
        raise HTTPException(status_code=403, detail="Not authorized to allocate batches")

    qty_rem = _q3(quantity_needed)
    if qty_rem <= Decimal("0.000"):
        raise HTTPException(status_code=400, detail="Allocation quantity must be positive")

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    allocations: List[Dict[str, Any]] = []

    if override_batch_id:
        if not override_reason or len(override_reason.strip()) < 5:
            raise HTTPException(status_code=400, detail="Mandatory override reason (min 5 chars) is required for FEFO override")
        b = db.query(InventoryBatch).filter(InventoryBatch.id == override_batch_id, InventoryBatch.inventory_item_id == inventory_item_id).first()
        if not b:
            raise HTTPException(status_code=404, detail="Override batch not found")
        if b.batch_status in {"expired", "quarantined", "rejected"} or b.quality_status in {"quarantined", "rejected"}:
            raise HTTPException(status_code=400, detail="Cannot allocate expired, quarantined, or rejected batch")
        if b.expiry_date and b.expiry_date.date() < now.date():
            raise HTTPException(status_code=400, detail="Cannot allocate expired batch")
        if b.available_quantity < qty_rem:
            raise HTTPException(status_code=400, detail=f"Override batch has insufficient quantity ({b.available_quantity})")

        b.available_quantity = _q3(b.available_quantity - qty_rem)
        b.reserved_quantity = _q3(b.reserved_quantity + qty_rem)
        b.batch_status = "reserved" if b.available_quantity == 0 else "partially_consumed"
        db.add(BatchAllocation(
            batch_id=b.id,
            reference_type=reference_type,
            reference_id=str(reference_id),
            allocated_quantity=qty_rem,
            is_fefo_override=True,
            override_reason=override_reason.strip(),
            allocated_by=current_user.id,
        ))
        record_audit(
            db=db, user_id=current_user.id, action="FEFO_OVERRIDE", entity_type="inventory_batch",
            entity_id=b.id, details={"batch_number": b.batch_number, "reason": override_reason.strip(), "qty": str(qty_rem)},
        )
        db.commit()
        return [{"batch_id": b.id, "batch_number": b.batch_number, "allocated_quantity": float(qty_rem), "is_fefo_override": True}]

    # Standard FEFO: earliest expiry_date first
    eligible = (
        db.query(InventoryBatch)
        .filter(
            InventoryBatch.inventory_item_id == inventory_item_id,
            InventoryBatch.batch_status.in_(["available", "partially_consumed"]),
            InventoryBatch.quality_status == "approved",
            InventoryBatch.available_quantity > Decimal("0.000"),
        )
        .order_by(InventoryBatch.expiry_date.asc().nullslast(), InventoryBatch.created_at.asc())
        .with_for_update()
        .all()
    )
    valid_batches = [b for b in eligible if not (b.expiry_date and b.expiry_date.date() < now.date())]

    total_avail = sum((b.available_quantity for b in valid_batches), Decimal("0"))
    if total_avail < qty_rem:
        raise HTTPException(status_code=400, detail=f"Insufficient eligible non-expired batch stock. Available: {total_avail}, Requested: {qty_rem}")

    for b in valid_batches:
        if qty_rem <= Decimal("0.000"):
            break
        take = min(qty_rem, b.available_quantity)
        b.available_quantity = _q3(b.available_quantity - take)
        b.reserved_quantity = _q3(b.reserved_quantity + take)
        b.batch_status = "reserved" if b.available_quantity == 0 else "partially_consumed"
        qty_rem = _q3(qty_rem - take)

        db.add(BatchAllocation(
            batch_id=b.id,
            reference_type=reference_type,
            reference_id=str(reference_id),
            allocated_quantity=take,
            is_fefo_override=False,
            allocated_by=current_user.id,
        ))
        allocations.append({
            "batch_id": b.id,
            "batch_number": b.batch_number,
            "expiry_date": b.expiry_date.isoformat() if b.expiry_date else None,
            "allocated_quantity": float(take),
            "is_fefo_override": False,
        })

    db.commit()
    return allocations


def request_expiry_action(
    db: Session,
    *,
    batch_id: int,
    action_type: str,
    quantity: Decimal,
    reason: str,
    current_user: User,
) -> ExpiryAction:
    if current_user.role.name not in {"owner", "admin", "production"}:
        raise HTTPException(status_code=403, detail="Not authorized to initiate quarantine or write-off")
    if action_type not in {"quarantine", "write_off"}:
        raise HTTPException(status_code=400, detail="action_type must be 'quarantine' or 'write_off'")

    batch = db.query(InventoryBatch).filter(InventoryBatch.id == batch_id).with_for_update().first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    qty = _q3(quantity)
    if qty <= Decimal("0.000") or qty > batch.available_quantity:
        raise HTTPException(status_code=400, detail=f"Invalid quantity {qty} for batch available {batch.available_quantity}")

    act = ExpiryAction(
        batch_id=batch.id,
        action_type=action_type,
        quantity=qty,
        reason=reason.strip(),
        approval_status="pending",
        requested_by=current_user.id,
    )
    db.add(act)
    db.commit()
    db.refresh(act)
    return act


def approve_expiry_action(db: Session, action_id: int, approve: bool, current_user: User) -> Dict[str, Any]:
    if current_user.role.name not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Only Owner or Admin can approve quarantine/write-off actions")

    act = db.query(ExpiryAction).options(joinedload(ExpiryAction.batch)).filter(ExpiryAction.id == action_id).first()
    if not act:
        raise HTTPException(status_code=404, detail="Expiry action not found")
    if act.approval_status != "pending":
        raise HTTPException(status_code=400, detail="Expiry action is already processed")

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    act.approved_by = current_user.id
    act.approved_at = now

    if not approve:
        act.approval_status = "rejected"
        db.commit()
        return {"id": act.id, "approval_status": "rejected"}

    act.approval_status = "approved"
    batch = act.batch

    if act.action_type == "quarantine":
        batch.batch_status = "quarantined"
        batch.quality_status = "quarantined"
        db.add(BatchMovement(
            batch_id=batch.id, movement_type="quarantine", quantity_delta=Decimal("0.000"),
            source_type="expiry_action", source_id=str(act.id), notes=act.reason, created_by=current_user.id,
        ))
        record_audit(
            db=db, user_id=current_user.id, action="EXPIRY_QUARANTINE", entity_type="inventory_batch",
            entity_id=batch.id, details={"batch_number": batch.batch_number, "reason": act.reason},
        )
    elif act.action_type == "write_off":
        if act.quantity > batch.available_quantity:
            raise HTTPException(status_code=400, detail="Batch available quantity is less than write-off quantity")
        batch.available_quantity = _q3(batch.available_quantity - act.quantity)
        batch.batch_status = "expired"
        ref = f"EXP-WO-{act.id}"
        act.stock_ledger_ref = ref

        # Update StockBalance & StockLedger atomically via centralized service
        bal = db.query(StockBalance).filter(StockBalance.inventory_item_id == batch.inventory_item_id).first()
        if bal:
            bal.quantity = max(Decimal("0.000"), _q3(bal.quantity - act.quantity))

        post_stock_movement(
            db,
            inventory_item_id=batch.inventory_item_id,
            movement_type="damage",
            quantity_delta=-act.quantity,
            unit_cost=batch.unit_cost,
            source_type="expiry_write_off",
            source_id=ref,
            notes=f"Expired batch {batch.batch_number} write-off: {act.reason}",
            created_by=current_user.id,
            allow_duplicate=False,
        )
        db.add(BatchMovement(
            batch_id=batch.id, movement_type="write_off", quantity_delta=-act.quantity,
            source_type="expiry_action", source_id=ref, notes=act.reason, created_by=current_user.id,
        ))
        record_audit(
            db=db, user_id=current_user.id, action="EXPIRY_WRITE_OFF", entity_type="inventory_batch",
            entity_id=batch.id, details={"batch_number": batch.batch_number, "qty": str(act.quantity), "stock_ledger_ref": ref, "reason": act.reason},
        )

    db.commit()
    return {"id": act.id, "approval_status": act.approval_status, "stock_ledger_ref": act.stock_ledger_ref}
