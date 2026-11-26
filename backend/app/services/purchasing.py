from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.models import Purchase, PurchaseItem, Supplier, InventoryItem, StockLedger, StockBalance, User
from app.services.valuation import calculate_weighted_average_cost
from app.services.unit_conversion import convert_unit, are_units_compatible, normalize_unit
from app.services.audit import record_audit
from app.services.stock_ledger import post_stock_movement

def confirm_purchase_order(db: Session, purchase_id: int, current_user: User) -> Purchase:
    """
    Atomically confirms a purchase order:
    1. Validates purchase exists and is currently in 'draft' status.
    2. Validates supplier is active.
    3. Validates all inventory items exist.
    4. Validates quantities (>0) and rates (>=0).
    5. Converts line units to inventory item base units if needed.
    6. Creates StockLedger receipt entries.
    7. Updates StockBalance quantity and weighted average cost.
    8. Records audit log.
    9. Commits atomically or rolls back on any error.
    """
    # 1. Fetch purchase with locking if needed
    purchase = db.query(Purchase).filter(Purchase.id == purchase_id).first()
    if not purchase:
        raise HTTPException(status_code=404, detail="Purchase document not found")

    if purchase.status != "draft":
        raise HTTPException(status_code=400, detail=f"Cannot confirm purchase: already in '{purchase.status}' status")

    # 2. Validate supplier
    supplier = db.query(Supplier).filter(Supplier.id == purchase.supplier_id).first()
    if not supplier or not supplier.is_active:
        raise HTTPException(status_code=400, detail="Supplier not found or is currently inactive")

    # 3. Validate items
    if not purchase.items or len(purchase.items) == 0:
        raise HTTPException(status_code=400, detail="Purchase document has no line items")

    now_utc = datetime.now(timezone.utc)
    total_subtotal = Decimal("0")
    total_tax = Decimal("0")

    for line in purchase.items:
        inv_item = db.query(InventoryItem).filter(InventoryItem.id == line.inventory_item_id).first()
        if not inv_item or not inv_item.is_active:
            raise HTTPException(status_code=400, detail=f"Inventory item ID {line.inventory_item_id} not found or inactive")

        if line.quantity <= Decimal("0"):
            raise HTTPException(status_code=400, detail=f"Invalid purchase quantity for item {inv_item.name}: must be > 0")

        if line.unit_rate < Decimal("0"):
            raise HTTPException(status_code=400, detail=f"Invalid unit rate for item {inv_item.name}: must be >= 0")

        # Validate unit compatibility with base_unit
        if not are_units_compatible(line.unit, inv_item.base_unit):
            raise HTTPException(
                status_code=400,
                detail=f"Incompatible unit '{line.unit}' for item '{inv_item.name}' (base unit: '{inv_item.base_unit}')"
            )

        # Convert quantity to base unit
        qty_in_base_unit = convert_unit(line.quantity, line.unit, inv_item.base_unit)

        # Calculate unit rate per base unit
        # e.g. If purchased in kg and base unit is kg: rate_per_base = unit_rate
        # If purchased in carton (20 pkts) and base is packet: rate_per_base = unit_rate / 20
        rate_per_base = (line.quantity * line.unit_rate) / qty_in_base_unit

        # Calculate line financial amounts
        line_sub = (line.quantity * line.unit_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        line_tax_val = ((line_sub * line.tax_pct) / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        line_total_val = line_sub + line_tax_val

        line.line_subtotal = line_sub
        line.line_tax = line_tax_val
        line.line_total = line_total_val

        total_subtotal += line_sub
        total_tax += line_tax_val

        # Create StockLedger receipt entry with duplicate-posting guard
        post_stock_movement(
            db,
            inventory_item_id=inv_item.id,
            movement_type="receipt",
            quantity_delta=qty_in_base_unit,
            unit_cost=rate_per_base.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP),
            source_type="purchase",
            source_id=purchase.purchase_number,
            notes=f"PO {purchase.purchase_number} receipt from {supplier.name} (Invoice: {purchase.supplier_invoice_no or 'N/A'})",
            created_by=current_user.id,
            allow_duplicate=False,
        )

        # Update StockBalance
        balance = db.query(StockBalance).filter(StockBalance.inventory_item_id == inv_item.id).first()
        if not balance:
            balance = StockBalance(
                inventory_item_id=inv_item.id,
                quantity=Decimal("0"),
                avg_cost=Decimal("0"),
                updated_at=now_utc
            )
            db.add(balance)
            db.flush()

        old_qty = balance.quantity
        old_avg_cost = balance.avg_cost

        # If avg_cost is 0 but opening_unit_cost exists and old_qty > 0, fallback to opening_unit_cost
        if old_avg_cost == Decimal("0") and inv_item.opening_unit_cost and inv_item.opening_unit_cost > Decimal("0"):
            old_avg_cost = inv_item.opening_unit_cost

        new_avg_cost = calculate_weighted_average_cost(
            old_qty=old_qty,
            old_avg_cost=old_avg_cost,
            purchased_qty=qty_in_base_unit,
            purchase_rate=rate_per_base
        )

        balance.quantity = old_qty + qty_in_base_unit
        balance.avg_cost = new_avg_cost
        balance.updated_at = now_utc

    # Update purchase document totals and status
    purchase.subtotal = total_subtotal
    purchase.tax_amount = total_tax
    purchase.total_amount = total_subtotal + total_tax
    purchase.status = "confirmed"
    purchase.confirmed_by = current_user.id
    purchase.confirmed_at = now_utc

    # Audit logging
    record_audit(
        db=db,
        user_id=current_user.id,
        action="CONFIRM_PURCHASE",
        entity_type="purchase",
        entity_id=purchase.id,
        details={
            "purchase_number": purchase.purchase_number,
            "supplier": supplier.name,
            "subtotal": str(purchase.subtotal),
            "tax": str(purchase.tax_amount),
            "total": str(purchase.total_amount),
            "lines_count": len(purchase.items)
        }
    )

    db.commit()
    db.refresh(purchase)
    return purchase
