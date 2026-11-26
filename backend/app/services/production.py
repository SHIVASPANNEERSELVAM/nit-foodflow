from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.models import (
    ProductionWorkOrder,
    ProductionMaterialIssue,
    ProductionRun,
    ProductionMaterialConsumption,
    ProductionExpense,
    ProductionFinishedGoodsReceipt,
    ProductionVariance,
    ProductionCostSummary,
    Product,
    BOM,
    BOMItem,
    InventoryItem,
    StockBalance,
    StockLedger,
    User
)
from app.schemas import (
    MaterialAvailabilityItem,
    WorkOrderAvailabilityResponse,
    ProductionCompleteRequest,
    MaterialIssueLine
)
from app.services.unit_conversion import convert_unit, are_units_compatible
from app.services.valuation import calculate_weighted_average_cost
from app.services.audit import record_audit
from app.services.stock_ledger import post_stock_movement


def get_next_work_order_number(db: Session) -> str:
    now = datetime.now(timezone.utc)
    prefix = f"WO-{now.strftime('%Y%m')}-"
    last_wo = db.query(ProductionWorkOrder).filter(
        ProductionWorkOrder.work_order_number.like(f"{prefix}%")
    ).order_by(ProductionWorkOrder.id.desc()).first()

    if last_wo:
        try:
            seq = int(last_wo.work_order_number.split("-")[-1]) + 1
        except Exception:
            seq = 1
    else:
        seq = 1
    return f"{prefix}{seq:04d}"


def get_next_fg_receipt_number(db: Session) -> str:
    now = datetime.now(timezone.utc)
    prefix = f"FGR-{now.strftime('%Y%m')}-"
    last_rcpt = db.query(ProductionFinishedGoodsReceipt).filter(
        ProductionFinishedGoodsReceipt.receipt_number.like(f"{prefix}%")
    ).order_by(ProductionFinishedGoodsReceipt.id.desc()).first()

    if last_rcpt:
        try:
            seq = int(last_rcpt.receipt_number.split("-")[-1]) + 1
        except Exception:
            seq = 1
    else:
        seq = 1
    return f"{prefix}{seq:04d}"


def check_material_availability(db: Session, work_order: ProductionWorkOrder) -> WorkOrderAvailabilityResponse:
    bom = db.query(BOM).filter(BOM.id == work_order.bom_id).first()
    if not bom:
        raise HTTPException(status_code=404, detail="BOM not found for this work order")

    batches = work_order.planned_batch_quantity
    items: list[MaterialAvailabilityItem] = []
    total_est_cost = Decimal("0")
    all_available = True

    for bom_item in bom.items:
        inv_item = bom_item.inventory_item
        req_qty = (bom_item.quantity * batches).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

        balance = db.query(StockBalance).filter(StockBalance.inventory_item_id == inv_item.id).first()
        avail_qty = balance.quantity if balance else Decimal("0")

        shortage = max(Decimal("0"), (req_qty - avail_qty).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP))
        is_sufficient = avail_qty >= req_qty
        if not is_sufficient:
            all_available = False

        unit_cost = balance.avg_cost if (balance and balance.avg_cost > Decimal("0")) else (inv_item.opening_unit_cost or Decimal("0"))
        est_cost = (req_qty * unit_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total_est_cost += est_cost

        items.append(MaterialAvailabilityItem(
            inventory_item_id=inv_item.id,
            inventory_item_code=inv_item.code,
            inventory_item_name=inv_item.name,
            category=inv_item.category,
            unit=bom_item.unit,
            required_quantity=req_qty,
            available_quantity=avail_qty,
            shortage_quantity=shortage,
            is_sufficient=is_sufficient,
            unit_cost=unit_cost,
            estimated_cost=est_cost
        ))

    return WorkOrderAvailabilityResponse(
        work_order_id=work_order.id,
        work_order_number=work_order.work_order_number,
        product_id=work_order.product_id,
        product_name=work_order.product.name if work_order.product else "",
        planned_batches=batches,
        planned_output=work_order.planned_output_quantity,
        all_materials_available=all_available,
        total_estimated_material_cost=total_est_cost,
        items=items
    )


def approve_work_order(db: Session, work_order_id: int, current_user: User) -> ProductionWorkOrder:
    wo = db.query(ProductionWorkOrder).filter(ProductionWorkOrder.id == work_order_id).first()
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")

    if wo.status not in ["draft", "planned"]:
        raise HTTPException(status_code=400, detail=f"Cannot approve work order in '{wo.status}' status")

    # Verify material availability before approval
    avail = check_material_availability(db, wo)
    if not avail.all_materials_available:
        shortages = [f"{item.inventory_item_name}: shortage {item.shortage_quantity} {item.unit}" for item in avail.items if not item.is_sufficient]
        raise HTTPException(
            status_code=400,
            detail=f"Cannot approve work order due to insufficient stock: {'; '.join(shortages)}"
        )

    now_utc = datetime.now(timezone.utc)
    wo.status = "approved"
    wo.approved_by = current_user.id
    wo.approved_at = now_utc
    wo.updated_at = now_utc

    record_audit(
        db=db,
        user_id=current_user.id,
        action="APPROVE_WORK_ORDER",
        entity_type="work_order",
        entity_id=wo.id,
        details={
            "work_order_number": wo.work_order_number,
            "product_id": wo.product_id,
            "planned_output": str(wo.planned_output_quantity),
            "estimated_cost": str(avail.total_estimated_material_cost)
        }
    )

    db.commit()
    db.refresh(wo)
    return wo


def cancel_work_order(db: Session, work_order_id: int, current_user: User, reason: str = "") -> ProductionWorkOrder:
    wo = db.query(ProductionWorkOrder).filter(ProductionWorkOrder.id == work_order_id).first()
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")

    if wo.status in ["completed", "cancelled"]:
        raise HTTPException(status_code=400, detail=f"Cannot cancel work order in '{wo.status}' status")

    # Check if materials were already issued
    if len(wo.material_issues) > 0:
        raise HTTPException(
            status_code=400,
            detail="Cannot cancel work order: materials have already been issued. Perform material return/adjustment first."
        )

    now_utc = datetime.now(timezone.utc)
    wo.status = "cancelled"
    wo.notes = f"{wo.notes}\nCancelled on {now_utc.isoformat()}: {reason}".strip()
    wo.updated_at = now_utc

    record_audit(
        db=db,
        user_id=current_user.id,
        action="CANCEL_WORK_ORDER",
        entity_type="work_order",
        entity_id=wo.id,
        details={"work_order_number": wo.work_order_number, "reason": reason}
    )

    db.commit()
    db.refresh(wo)
    return wo


def issue_materials(db: Session, work_order_id: int, lines: list[MaterialIssueLine], current_user: User) -> ProductionWorkOrder:
    wo = db.query(ProductionWorkOrder).filter(ProductionWorkOrder.id == work_order_id).first()
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")

    if wo.status not in ["approved", "in_progress"]:
        raise HTTPException(status_code=400, detail=f"Cannot issue materials for work order in '{wo.status}' status (must be approved or in_progress)")

    if not lines:
        raise HTTPException(status_code=400, detail="No material lines provided for issue")

    now_utc = datetime.now(timezone.utc)

    # Calculate planned BOM quantities mapping
    bom_planned_map: dict[int, Decimal] = {}
    if wo.bom:
        for b_item in wo.bom.items:
            bom_planned_map[b_item.inventory_item_id] = (b_item.quantity * wo.planned_batch_quantity).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

    for line in lines:
        inv_item = db.query(InventoryItem).filter(InventoryItem.id == line.inventory_item_id).first()
        if not inv_item or not inv_item.is_active:
            raise HTTPException(status_code=400, detail=f"Inventory item ID {line.inventory_item_id} not found or inactive")

        if line.actual_issued_quantity <= Decimal("0"):
            raise HTTPException(status_code=400, detail=f"Issued quantity for {inv_item.name} must be > 0")

        if not are_units_compatible(line.unit, inv_item.base_unit):
            raise HTTPException(
                status_code=400,
                detail=f"Incompatible unit '{line.unit}' for item '{inv_item.name}' (base unit: '{inv_item.base_unit}')"
            )

        qty_in_base = convert_unit(line.actual_issued_quantity, line.unit, inv_item.base_unit)

        # Check stock balance with row-level lock to prevent concurrent over-issue
        balance = db.query(StockBalance).filter(StockBalance.inventory_item_id == inv_item.id).with_for_update().first()
        if not balance or balance.quantity < qty_in_base:
            available = balance.quantity if balance else Decimal("0")
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient stock for {inv_item.name}: requested issue {qty_in_base} {inv_item.base_unit}, available {available} {inv_item.base_unit}"
            )

        planned_qty = bom_planned_map.get(inv_item.id, qty_in_base)

        # Deduct balance
        balance.quantity -= qty_in_base
        balance.updated_at = now_utc

        # Create StockLedger OUT transaction
        ledger_entry = StockLedger(
            inventory_item_id=inv_item.id,
            movement_type="issue",
            quantity_delta=-qty_in_base,
            unit_cost=balance.avg_cost,
            source_type="production_issue",
            source_id=wo.work_order_number,
            notes=f"Production issue for WO {wo.work_order_number}: {qty_in_base} {inv_item.base_unit}",
            created_by=current_user.id,
            created_at=now_utc
        )
        db.add(ledger_entry)

        # Record Material Issue
        issue_record = ProductionMaterialIssue(
            work_order_id=wo.id,
            inventory_item_id=inv_item.id,
            planned_quantity=planned_qty,
            actual_issued_quantity=qty_in_base,
            unit=inv_item.base_unit,
            issue_date=now_utc,
            issued_by=current_user.id,
            notes=line.notes
        )
        db.add(issue_record)

    if wo.status == "approved":
        wo.status = "in_progress"

    wo.updated_at = now_utc

    record_audit(
        db=db,
        user_id=current_user.id,
        action="ISSUE_PRODUCTION_MATERIALS",
        entity_type="work_order",
        entity_id=wo.id,
        details={
            "work_order_number": wo.work_order_number,
            "items_count": len(lines)
        }
    )

    db.commit()
    db.refresh(wo)
    return wo


def start_production(
    db: Session,
    work_order_id: int,
    start_time: datetime | None,
    supervisor_id: int | None,
    notes: str,
    current_user: User
) -> ProductionWorkOrder:
    wo = db.query(ProductionWorkOrder).filter(ProductionWorkOrder.id == work_order_id).first()
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")

    if wo.status not in ["approved", "in_progress"]:
        raise HTTPException(status_code=400, detail=f"Cannot start production in '{wo.status}' status (must be approved)")

    now_utc = datetime.now(timezone.utc)
    wo.status = "in_progress"
    wo.supervisor_id = supervisor_id or current_user.id
    wo.updated_at = now_utc

    # Create or update production run
    run = db.query(ProductionRun).filter(ProductionRun.work_order_id == wo.id).first()
    if not run:
        run = ProductionRun(
            work_order_id=wo.id,
            product_id=wo.product_id,
            start_time=start_time or now_utc,
            supervisor_id=wo.supervisor_id,
            notes=notes,
            created_at=now_utc
        )
        db.add(run)
    else:
        run.start_time = start_time or now_utc
        run.supervisor_id = wo.supervisor_id
        if notes:
            run.notes = notes

    record_audit(
        db=db,
        user_id=current_user.id,
        action="START_PRODUCTION",
        entity_type="work_order",
        entity_id=wo.id,
        details={"work_order_number": wo.work_order_number, "start_time": (start_time or now_utc).isoformat()}
    )

    db.commit()
    db.refresh(wo)
    return wo


def complete_production(
    db: Session,
    work_order_id: int,
    payload: ProductionCompleteRequest,
    current_user: User
) -> ProductionWorkOrder:
    wo = db.query(ProductionWorkOrder).filter(ProductionWorkOrder.id == work_order_id).first()
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")

    if wo.status == "completed":
        raise HTTPException(status_code=400, detail="Cannot complete work order: already marked as completed")

    if wo.status not in ["approved", "in_progress"]:
        raise HTTPException(status_code=400, detail=f"Cannot complete work order in '{wo.status}' status")

    if payload.actual_quantity_produced < Decimal("0"):
        raise HTTPException(status_code=400, detail="Actual quantity produced cannot be negative")

    if payload.good_quantity < Decimal("0"):
        raise HTTPException(status_code=400, detail="Good quantity cannot be negative")

    if payload.good_quantity > payload.actual_quantity_produced:
        raise HTTPException(status_code=400, detail="Good quantity cannot exceed actual total output")

    now_utc = datetime.now(timezone.utc)

    # 1. Update or create ProductionRun
    run = db.query(ProductionRun).filter(ProductionRun.work_order_id == wo.id).first()
    if not run:
        run = ProductionRun(
            work_order_id=wo.id,
            product_id=wo.product_id,
            start_time=wo.created_at,
            end_time=now_utc,
            supervisor_id=wo.supervisor_id or current_user.id,
            actual_quantity_produced=payload.actual_quantity_produced,
            good_quantity=payload.good_quantity,
            rejected_quantity=payload.rejected_quantity,
            damaged_packaging_quantity=payload.damaged_packaging_quantity,
            notes=payload.notes,
            created_at=now_utc
        )
        db.add(run)
    else:
        run.end_time = now_utc
        run.actual_quantity_produced = payload.actual_quantity_produced
        run.good_quantity = payload.good_quantity
        run.rejected_quantity = payload.rejected_quantity
        run.damaged_packaging_quantity = payload.damaged_packaging_quantity
        if payload.notes:
            run.notes = payload.notes
    db.flush()

    # 2. Material consumption & reconciliation
    # Track existing material issues
    existing_issues = db.query(ProductionMaterialIssue).filter(ProductionMaterialIssue.work_order_id == wo.id).all()
    issued_map = {iss.inventory_item_id: iss for iss in existing_issues}

    # BOM planned map
    bom_planned_map: dict[int, Decimal] = {}
    if wo.bom:
        for b_item in wo.bom.items:
            bom_planned_map[b_item.inventory_item_id] = (b_item.quantity * wo.planned_batch_quantity).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

    total_material_cost = Decimal("0")

    # If consumption_lines provided, process each
    if payload.consumption_lines:
        for cons_line in payload.consumption_lines:
            inv_item = db.query(InventoryItem).filter(InventoryItem.id == cons_line.inventory_item_id).first()
            if not inv_item:
                raise HTTPException(status_code=400, detail=f"Inventory item ID {cons_line.inventory_item_id} not found")

            unit = cons_line.unit or inv_item.base_unit
            consumed_in_base = convert_unit(cons_line.actual_quantity_consumed, unit, inv_item.base_unit)
            damaged_in_base = convert_unit(cons_line.damaged_quantity, unit, inv_item.base_unit) if cons_line.damaged_quantity else Decimal("0")

            balance = db.query(StockBalance).filter(StockBalance.inventory_item_id == inv_item.id).first()
            if not balance:
                raise HTTPException(status_code=400, detail=f"No stock balance record for {inv_item.name}")

            unit_cost = balance.avg_cost if balance.avg_cost > Decimal("0") else (inv_item.opening_unit_cost or Decimal("0"))

            # Check if this item was already issued in full, partially, or not at all
            already_issued = issued_map.get(inv_item.id)
            if not already_issued:
                # Deduct entire consumed amount from stock balance
                if balance.quantity < consumed_in_base:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Insufficient stock for {inv_item.name}: required {consumed_in_base}, available {balance.quantity}"
                    )
                balance.quantity -= consumed_in_base
                balance.updated_at = now_utc

                # Post StockLedger OUT
                db.add(StockLedger(
                    inventory_item_id=inv_item.id,
                    movement_type="issue",
                    quantity_delta=-consumed_in_base,
                    unit_cost=unit_cost,
                    source_type="production_issue",
                    source_id=wo.work_order_number,
                    notes=f"Production consumption for WO {wo.work_order_number}: {consumed_in_base} {inv_item.base_unit}",
                    created_by=current_user.id,
                    created_at=now_utc
                ))

                # Record Material Issue
                db.add(ProductionMaterialIssue(
                    work_order_id=wo.id,
                    inventory_item_id=inv_item.id,
                    planned_quantity=bom_planned_map.get(inv_item.id, consumed_in_base),
                    actual_issued_quantity=consumed_in_base,
                    unit=inv_item.base_unit,
                    issue_date=now_utc,
                    issued_by=current_user.id,
                    notes=cons_line.notes
                ))
            else:
                # Reconcile if issued != consumed
                diff = consumed_in_base - already_issued.actual_issued_quantity
                if diff > Decimal("0"):
                    # Additional stock consumption required
                    if balance.quantity < diff:
                        raise HTTPException(
                            status_code=400,
                            detail=f"Insufficient stock for additional consumption of {inv_item.name}: needed {diff}, available {balance.quantity}"
                        )
                    balance.quantity -= diff
                    balance.updated_at = now_utc
                    db.add(StockLedger(
                        inventory_item_id=inv_item.id,
                        movement_type="issue",
                        quantity_delta=-diff,
                        unit_cost=unit_cost,
                        source_type="production_issue",
                        source_id=wo.work_order_number,
                        notes=f"Additional production consumption for WO {wo.work_order_number}: {diff} {inv_item.base_unit}",
                        created_by=current_user.id,
                        created_at=now_utc
                    ))
                    already_issued.actual_issued_quantity += diff
                elif diff < Decimal("0"):
                    # Unused issued stock returned to inventory
                    return_qty = abs(diff)
                    balance.quantity += return_qty
                    balance.updated_at = now_utc
                    db.add(StockLedger(
                        inventory_item_id=inv_item.id,
                        movement_type="receipt",
                        quantity_delta=return_qty,
                        unit_cost=unit_cost,
                        source_type="production_return",
                        source_id=wo.work_order_number,
                        notes=f"Unused material returned for WO {wo.work_order_number}: {return_qty} {inv_item.base_unit}",
                        created_by=current_user.id,
                        created_at=now_utc
                    ))
                    already_issued.actual_issued_quantity = consumed_in_base

            line_cost = (consumed_in_base * unit_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            total_material_cost += line_cost

            # Record Consumption
            db.add(ProductionMaterialConsumption(
                work_order_id=wo.id,
                production_run_id=run.id,
                inventory_item_id=inv_item.id,
                planned_quantity=bom_planned_map.get(inv_item.id, consumed_in_base),
                actual_quantity_consumed=consumed_in_base,
                damaged_quantity=damaged_in_base,
                unit=inv_item.base_unit,
                unit_cost=unit_cost,
                total_cost=line_cost,
                notes=cons_line.notes
            ))

            # Record Material Variance
            planned_q = bom_planned_map.get(inv_item.id, consumed_in_base)
            qty_var = (consumed_in_base - planned_q).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
            if planned_q > Decimal("0"):
                pct_var = ((qty_var / planned_q) * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            else:
                pct_var = Decimal("0")

            if qty_var == Decimal("0"):
                v_status = "within_plan"
            elif qty_var > Decimal("0"):
                v_status = "overconsumption"
            else:
                v_status = "underconsumption"

            db.add(ProductionVariance(
                work_order_id=wo.id,
                inventory_item_id=inv_item.id,
                variance_type="material_consumption",
                planned_quantity=planned_q,
                actual_quantity=consumed_in_base,
                quantity_variance=qty_var,
                percentage_variance=pct_var,
                status=v_status,
                notes=f"Damaged packaging: {damaged_in_base} {inv_item.base_unit}" if damaged_in_base > Decimal("0") else ""
            ))
    else:
        # If no consumption lines were passed, use the issued materials or BOM as consumption
        for b_item in wo.bom.items:
            inv_item = b_item.inventory_item
            planned_q = (b_item.quantity * wo.planned_batch_quantity).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

            balance = db.query(StockBalance).filter(StockBalance.inventory_item_id == inv_item.id).first()
            unit_cost = balance.avg_cost if (balance and balance.avg_cost > Decimal("0")) else (inv_item.opening_unit_cost or Decimal("0"))

            consumed_q = planned_q
            if inv_item.id in issued_map:
                consumed_q = issued_map[inv_item.id].actual_issued_quantity
            else:
                # Deduct stock if not yet issued
                if balance.quantity < consumed_q:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Insufficient stock for {inv_item.name}: required {consumed_q}, available {balance.quantity}"
                    )
                balance.quantity -= consumed_q
                balance.updated_at = now_utc
                db.add(StockLedger(
                    inventory_item_id=inv_item.id,
                    movement_type="issue",
                    quantity_delta=-consumed_q,
                    unit_cost=unit_cost,
                    source_type="production_issue",
                    source_id=wo.work_order_number,
                    notes=f"Production consumption for WO {wo.work_order_number}: {consumed_q} {inv_item.base_unit}",
                    created_by=current_user.id,
                    created_at=now_utc
                ))

            line_cost = (consumed_q * unit_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            total_material_cost += line_cost

            db.add(ProductionMaterialConsumption(
                work_order_id=wo.id,
                production_run_id=run.id,
                inventory_item_id=inv_item.id,
                planned_quantity=planned_q,
                actual_quantity_consumed=consumed_q,
                damaged_quantity=Decimal("0"),
                unit=inv_item.base_unit,
                unit_cost=unit_cost,
                total_cost=line_cost,
                notes=""
            ))

            db.add(ProductionVariance(
                work_order_id=wo.id,
                inventory_item_id=inv_item.id,
                variance_type="material_consumption",
                planned_quantity=planned_q,
                actual_quantity=consumed_q,
                quantity_variance=Decimal("0"),
                percentage_variance=Decimal("0"),
                status="within_plan",
                notes=""
            ))

    # 3. Expenses
    total_labour = Decimal("0")
    total_utility = Decimal("0")

    for exp in payload.expenses:
        db.add(ProductionExpense(
            work_order_id=wo.id,
            expense_type=exp.expense_type,
            description=exp.description,
            amount=exp.amount,
            created_at=now_utc
        ))
        if exp.expense_type.lower() in ["labour", "labor"]:
            total_labour += exp.amount
        elif exp.expense_type.lower() in ["utility", "utilities", "gas_electricity", "gas", "electricity"]:
            total_utility += exp.amount
        else:
            total_utility += exp.amount

    total_production_cost = total_material_cost + total_labour + total_utility

    # 4. Finished Goods Costing & Receipt
    good_qty = payload.good_quantity
    if good_qty > Decimal("0"):
        cost_per_packet = (total_production_cost / good_qty).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    else:
        cost_per_packet = Decimal("0")

    # Find Finished Goods InventoryItem
    # Match code "{product.sku}-FG" or category "finished_goods"
    fg_item = db.query(InventoryItem).filter(
        InventoryItem.category == "finished_goods",
        InventoryItem.code == f"{wo.product.sku}-FG"
    ).first()

    if not fg_item:
        fg_item = db.query(InventoryItem).filter(
            InventoryItem.category == "finished_goods",
            InventoryItem.name.ilike(f"%{wo.product.name}%")
        ).first()

    if not fg_item:
        # Fallback to any finished goods item or create if none exists
        fg_item = db.query(InventoryItem).filter(InventoryItem.category == "finished_goods").first()

    if not fg_item:
        raise HTTPException(
            status_code=500,
            detail=f"No Finished Goods inventory item found for product '{wo.product.name}' (SKU: {wo.product.sku})"
        )

    receipt_no = get_next_fg_receipt_number(db)

    # Create Finished Goods Receipt
    fg_receipt = ProductionFinishedGoodsReceipt(
        work_order_id=wo.id,
        production_run_id=run.id,
        product_id=wo.product_id,
        inventory_item_id=fg_item.id,
        receipt_number=receipt_no,
        quantity=good_qty,
        unit_cost=cost_per_packet,
        total_cost=total_production_cost,
        received_date=now_utc,
        received_by=current_user.id
    )
    db.add(fg_receipt)

    # Create StockLedger IN transaction for Finished Goods with duplicate-posting guard
    post_stock_movement(
        db,
        inventory_item_id=fg_item.id,
        movement_type="receipt",
        quantity_delta=good_qty,
        unit_cost=cost_per_packet,
        source_type="production_receipt",
        source_id=wo.work_order_number,
        notes=f"Production finished goods receipt for WO {wo.work_order_number}: {good_qty} {fg_item.base_unit} @ ₹{cost_per_packet}",
        created_by=current_user.id,
        allow_duplicate=False,
    )

    # Update StockBalance for Finished Goods
    fg_balance = db.query(StockBalance).filter(StockBalance.inventory_item_id == fg_item.id).first()
    if not fg_balance:
        fg_balance = StockBalance(
            inventory_item_id=fg_item.id,
            quantity=good_qty,
            avg_cost=cost_per_packet,
            updated_at=now_utc
        )
        db.add(fg_balance)
    else:
        old_fg_qty = fg_balance.quantity
        old_fg_cost = fg_balance.avg_cost
        if old_fg_cost == Decimal("0"):
            new_fg_cost = cost_per_packet
        else:
            new_fg_cost = calculate_weighted_average_cost(
                old_qty=old_fg_qty,
                old_avg_cost=old_fg_cost,
                purchased_qty=good_qty,
                purchase_rate=cost_per_packet
            )
        fg_balance.quantity = old_fg_qty + good_qty
        fg_balance.avg_cost = new_fg_cost
        fg_balance.updated_at = now_utc

    # 5. Yield Variance
    planned_out = wo.planned_output_quantity
    diff_out = good_qty - planned_out
    if planned_out > Decimal("0"):
        yield_var_pct = ((diff_out / planned_out) * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    else:
        yield_var_pct = Decimal("0")

    db.add(ProductionVariance(
        work_order_id=wo.id,
        inventory_item_id=fg_item.id,
        variance_type="yield",
        planned_quantity=planned_out,
        actual_quantity=good_qty,
        quantity_variance=diff_out,
        percentage_variance=yield_var_pct,
        status="underconsumption" if diff_out < Decimal("0") else ("overconsumption" if diff_out > Decimal("0") else "within_plan"),
        notes=f"Yield variance: {yield_var_pct}%"
    ))

    # 6. Cost Summary
    cost_summary = ProductionCostSummary(
        work_order_id=wo.id,
        material_cost=total_material_cost,
        labour_cost=total_labour,
        utility_cost=total_utility,
        total_production_cost=total_production_cost,
        planned_output=planned_out,
        good_output=good_qty,
        cost_per_packet=cost_per_packet,
        yield_variance_pct=yield_var_pct,
        created_at=now_utc
    )
    db.add(cost_summary)

    # 7. Update Work Order
    wo.status = "completed"
    wo.actual_production_date = now_utc
    wo.updated_at = now_utc

    # 8. Audit Log
    record_audit(
        db=db,
        user_id=current_user.id,
        action="COMPLETE_PRODUCTION",
        entity_type="work_order",
        entity_id=wo.id,
        details={
            "work_order_number": wo.work_order_number,
            "good_output": str(good_qty),
            "material_cost": str(total_material_cost),
            "total_cost": str(total_production_cost),
            "cost_per_packet": str(cost_per_packet),
            "yield_variance_pct": str(yield_var_pct)
        }
    )

    db.commit()
    db.refresh(wo)
    return wo
