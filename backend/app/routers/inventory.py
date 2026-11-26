from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload
from app.database import get_db
from app.models import InventoryItem, StockLedger, StockBalance, User
from app.schemas import (
    InventoryItemCreate, InventoryItemUpdate, InventoryItemResponse,
    StockLedgerResponse, StockBalanceResponse,
    StockAdjustmentCreate, StockAdjustmentResponse,
    InventoryValuationSummaryResponse, InventoryValuationItem,
    LowStockAlertResponse
)
from app.dependencies import require_roles, get_current_user
from app.services.audit import record_audit
from app.services.unit_conversion import convert_unit, are_units_compatible

router = APIRouter(prefix="/api/inventory", tags=["Inventory Management"])

@router.get("/items", response_model=list[InventoryItemResponse])
def list_inventory_items(
    search: str | None = None,
    category: str | None = None,
    is_active: bool | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production", "accountant"))
):
    query = db.query(InventoryItem)
    if search:
        s = f"%{search.strip()}%"
        query = query.filter((InventoryItem.name.ilike(s)) | (InventoryItem.code.ilike(s)))
    if category:
        query = query.filter(InventoryItem.category == category)
    if is_active is not None:
        query = query.filter(InventoryItem.is_active == is_active)

    items = query.order_by(InventoryItem.name).all()
    balances = {b.inventory_item_id: b.quantity for b in db.query(StockBalance).all()}

    result = []
    for it in items:
        resp = InventoryItemResponse(
            id=it.id,
            code=it.code,
            name=it.name,
            category=it.category,
            base_unit=it.base_unit,
            reorder_level=it.reorder_level,
            opening_quantity=it.opening_quantity,
            opening_unit_cost=it.opening_unit_cost,
            is_active=it.is_active,
            quantity=balances.get(it.id, Decimal("0")),
            created_at=it.created_at
        )
        result.append(resp)
    return result

@router.get("/items/{item_id}", response_model=InventoryItemResponse)
def get_inventory_item(
    item_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production", "accountant"))
):
    it = db.query(InventoryItem).filter(InventoryItem.id == item_id).first()
    if not it:
        raise HTTPException(status_code=404, detail="Inventory item not found")

    balance = db.query(StockBalance).filter(StockBalance.inventory_item_id == it.id).first()
    return InventoryItemResponse(
        id=it.id,
        code=it.code,
        name=it.name,
        category=it.category,
        base_unit=it.base_unit,
        reorder_level=it.reorder_level,
        opening_quantity=it.opening_quantity,
        opening_unit_cost=it.opening_unit_cost,
        is_active=it.is_active,
        quantity=balance.quantity if balance else Decimal("0"),
        created_at=it.created_at
    )

@router.post("/items", response_model=InventoryItemResponse, status_code=status.HTTP_201_CREATED)
def create_inventory_item(
    payload: InventoryItemCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin"))
):
    existing = db.query(InventoryItem).filter(InventoryItem.code == payload.code.strip().upper()).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"Inventory item with code '{payload.code}' already exists.")

    item = InventoryItem(
        code=payload.code.strip().upper(),
        name=payload.name.strip(),
        category=payload.category.strip(),
        base_unit=payload.base_unit.strip(),
        reorder_level=payload.reorder_level,
        opening_quantity=payload.opening_quantity,
        opening_unit_cost=payload.opening_unit_cost,
        is_active=payload.is_active
    )
    db.add(item)
    db.flush()

    # If opening quantity is specified, record in StockLedger & create StockBalance
    if payload.opening_quantity > 0:
        ledger_entry = StockLedger(
            inventory_item_id=item.id,
            movement_type="receipt",
            quantity_delta=payload.opening_quantity,
            unit_cost=payload.opening_unit_cost,
            source_type="opening_balance",
            source_id=f"OPEN-{item.code}",
            notes=f"Initial opening stock entry for {item.name}",
            created_by=current_user.id
        )
        db.add(ledger_entry)

        balance = StockBalance(
            inventory_item_id=item.id,
            quantity=payload.opening_quantity,
            avg_cost=payload.opening_unit_cost
        )
        db.add(balance)
    else:
        balance = StockBalance(
            inventory_item_id=item.id,
            quantity=Decimal("0"),
            avg_cost=payload.opening_unit_cost or Decimal("0")
        )
        db.add(balance)

    record_audit(
        db=db,
        user_id=current_user.id,
        action="CREATE_INVENTORY_ITEM",
        entity_type="inventory_item",
        entity_id=item.id,
        details={"code": item.code, "name": item.name, "category": item.category, "opening_qty": str(payload.opening_quantity)}
    )
    db.commit()
    db.refresh(item)

    return InventoryItemResponse(
        id=item.id,
        code=item.code,
        name=item.name,
        category=item.category,
        base_unit=item.base_unit,
        reorder_level=item.reorder_level,
        opening_quantity=item.opening_quantity,
        opening_unit_cost=item.opening_unit_cost,
        is_active=item.is_active,
        quantity=payload.opening_quantity,
        created_at=item.created_at
    )

@router.put("/items/{item_id}", response_model=InventoryItemResponse)
def update_inventory_item(
    item_id: int,
    payload: InventoryItemUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin"))
):
    item = db.query(InventoryItem).filter(InventoryItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Inventory item not found")

    changed = {}
    if payload.name is not None:
        changed["name"] = {"old": item.name, "new": payload.name.strip()}
        item.name = payload.name.strip()
    if payload.category is not None:
        item.category = payload.category.strip()
    if payload.base_unit is not None:
        item.base_unit = payload.base_unit.strip()
    if payload.reorder_level is not None:
        changed["reorder_level"] = {"old": str(item.reorder_level), "new": str(payload.reorder_level)}
        item.reorder_level = payload.reorder_level
    if payload.is_active is not None:
        item.is_active = payload.is_active

    record_audit(
        db=db,
        user_id=current_user.id,
        action="UPDATE_INVENTORY_ITEM",
        entity_type="inventory_item",
        entity_id=item.id,
        details=changed
    )
    db.commit()
    db.refresh(item)

    balance = db.query(StockBalance).filter(StockBalance.inventory_item_id == item.id).first()
    return InventoryItemResponse(
        id=item.id,
        code=item.code,
        name=item.name,
        category=item.category,
        base_unit=item.base_unit,
        reorder_level=item.reorder_level,
        opening_quantity=item.opening_quantity,
        opening_unit_cost=item.opening_unit_cost,
        is_active=item.is_active,
        quantity=balance.quantity if balance else Decimal("0"),
        created_at=item.created_at
    )

@router.get("/balances", response_model=list[StockBalanceResponse])
def get_stock_balances(
    category: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production", "accountant"))
):
    query = db.query(StockBalance).join(InventoryItem).options(joinedload(StockBalance.inventory_item))
    if category:
        query = query.filter(InventoryItem.category == category)
    rows = query.order_by(InventoryItem.category, InventoryItem.name).all()

    result = []
    for b in rows:
        cost = b.avg_cost if b.avg_cost > Decimal("0") else (b.inventory_item.opening_unit_cost or Decimal("0"))
        tot_val = (b.quantity * cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        result.append(StockBalanceResponse(
            id=b.id,
            inventory_item_id=b.inventory_item_id,
            inventory_item_name=b.inventory_item.name,
            inventory_item_code=b.inventory_item.code,
            category=b.inventory_item.category,
            base_unit=b.inventory_item.base_unit,
            quantity=b.quantity,
            reorder_level=b.inventory_item.reorder_level,
            avg_cost=cost,
            total_value=tot_val,
            updated_at=b.updated_at
        ))
    return result

@router.get("/ledger", response_model=list[StockLedgerResponse])
def get_stock_ledger(
    inventory_item_id: int | None = None,
    movement_type: str | None = None,
    limit: int = 100,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant", "production"))
):
    query = db.query(StockLedger).options(
        joinedload(StockLedger.inventory_item)
    )
    if inventory_item_id:
        query = query.filter(StockLedger.inventory_item_id == inventory_item_id)
    if movement_type:
        query = query.filter(StockLedger.movement_type == movement_type)

    rows = query.order_by(StockLedger.created_at.desc()).limit(limit).all()

    # Pre-fetch user names
    users = {u.id: u.full_name for u in db.query(User).all()}

    result = []
    for entry in rows:
        result.append(StockLedgerResponse(
            id=entry.id,
            inventory_item_id=entry.inventory_item_id,
            inventory_item_name=entry.inventory_item.name if entry.inventory_item else "",
            inventory_item_code=entry.inventory_item.code if entry.inventory_item else "",
            movement_type=entry.movement_type,
            quantity_delta=entry.quantity_delta,
            unit_cost=entry.unit_cost,
            source_type=entry.source_type,
            source_id=entry.source_id,
            notes=entry.notes or "",
            created_by=entry.created_by,
            created_by_name=users.get(entry.created_by, "System"),
            created_at=entry.created_at
        ))
    return result

@router.get("/valuation", response_model=InventoryValuationSummaryResponse)
def get_inventory_valuation(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production", "accountant"))
):
    balances = db.query(StockBalance).join(InventoryItem).options(
        joinedload(StockBalance.inventory_item)
    ).all()

    total_val = Decimal("0")
    rm_val = Decimal("0")
    pack_val = Decimal("0")
    fg_val = Decimal("0")

    items_out = []
    for b in balances:
        item = b.inventory_item
        cost = b.avg_cost if b.avg_cost > Decimal("0") else (item.opening_unit_cost or Decimal("0"))
        line_val = (b.quantity * cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total_val += line_val

        if item.category == "raw_material":
            rm_val += line_val
        elif item.category == "packaging":
            pack_val += line_val
        elif item.category == "finished_goods":
            fg_val += line_val

        if b.quantity <= Decimal("0"):
            status_str = "out_of_stock"
        elif b.quantity <= item.reorder_level:
            status_str = "low_stock"
        else:
            status_str = "in_stock"

        items_out.append(InventoryValuationItem(
            item_id=item.id,
            code=item.code,
            name=item.name,
            category=item.category,
            base_unit=item.base_unit,
            quantity=b.quantity,
            avg_cost=cost,
            total_value=line_val,
            reorder_level=item.reorder_level,
            stock_status=status_str
        ))

    return InventoryValuationSummaryResponse(
        total_valuation=total_val,
        raw_materials_valuation=rm_val,
        packaging_valuation=pack_val,
        finished_goods_valuation=fg_val,
        total_items_count=len(items_out),
        items=items_out
    )

@router.get("/low-stock", response_model=list[LowStockAlertResponse])
def get_low_stock_items(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production", "accountant"))
):
    balances = db.query(StockBalance).join(InventoryItem).options(
        joinedload(StockBalance.inventory_item)
    ).filter(StockBalance.quantity <= InventoryItem.reorder_level).all()

    results = []
    for b in balances:
        shortage = max(Decimal("0"), b.inventory_item.reorder_level - b.quantity)
        status_str = "out_of_stock" if b.quantity <= Decimal("0") else "low_stock"
        results.append(LowStockAlertResponse(
            item_id=b.inventory_item.id,
            code=b.inventory_item.code,
            name=b.inventory_item.name,
            category=b.inventory_item.category,
            base_unit=b.inventory_item.base_unit,
            quantity=b.quantity,
            reorder_level=b.inventory_item.reorder_level,
            shortage=shortage,
            stock_status=status_str
        ))
    return results

@router.post("/adjustments", response_model=StockAdjustmentResponse, status_code=status.HTTP_201_CREATED)
def create_stock_adjustment(
    payload: StockAdjustmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin"))
):
    item = db.query(InventoryItem).filter(InventoryItem.id == payload.inventory_item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Inventory item not found")

    balance = db.query(StockBalance).filter(StockBalance.inventory_item_id == item.id).first()
    if not balance:
        balance = StockBalance(
            inventory_item_id=item.id,
            quantity=Decimal("0"),
            avg_cost=item.opening_unit_cost or Decimal("0")
        )
        db.add(balance)
        db.flush()

    # Convert unit to base_unit if provided
    raw_qty = payload.quantity
    if payload.unit and payload.unit.strip():
        if not are_units_compatible(payload.unit, item.base_unit):
            raise HTTPException(
                status_code=400,
                detail=f"Incompatible unit '{payload.unit}' for item '{item.name}' (base unit: {item.base_unit})"
            )
        qty_in_base = convert_unit(raw_qty, payload.unit, item.base_unit)
    else:
        qty_in_base = raw_qty

    adj_type = payload.adjustment_type.strip().lower()
    if adj_type in ["positive", "adjustment_pos"]:
        delta = abs(qty_in_base)
        movement_type = "adjustment_pos"
    elif adj_type in ["negative", "adjustment_neg"]:
        delta = -abs(qty_in_base)
        movement_type = "adjustment_neg"
    elif adj_type == "damage":
        delta = -abs(qty_in_base)
        movement_type = "damage"
    elif adj_type == "wastage":
        delta = -abs(qty_in_base)
        movement_type = "wastage"
    elif adj_type == "opening_correction":
        # Can be positive or negative
        delta = qty_in_base
        movement_type = "opening_correction"
    else:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid adjustment type '{payload.adjustment_type}'. Allowed: positive, negative, damage, wastage, opening_correction"
        )

    # Check for negative balance
    new_balance = balance.quantity + delta
    if new_balance < Decimal("0"):
        raise HTTPException(
            status_code=400,
            detail=f"Adjustment would result in negative stock ({new_balance} {item.base_unit}). Current balance is {balance.quantity} {item.base_unit}"
        )

    now_utc = datetime.now(timezone.utc)
    ledger_entry = StockLedger(
        inventory_item_id=item.id,
        movement_type=movement_type,
        quantity_delta=delta,
        unit_cost=balance.avg_cost or item.opening_unit_cost,
        source_type="adjustment",
        source_id=f"ADJ-{now_utc.strftime('%Y%m%d%H%M%S')}",
        notes=f"Reason: {payload.reason}. Notes: {payload.notes or 'None'}",
        created_by=current_user.id,
        created_at=now_utc
    )
    db.add(ledger_entry)

    balance.quantity = new_balance
    balance.updated_at = now_utc

    record_audit(
        db=db,
        user_id=current_user.id,
        action="STOCK_ADJUSTMENT",
        entity_type="inventory_item",
        entity_id=item.id,
        details={
            "item": item.name,
            "type": movement_type,
            "delta": str(delta),
            "new_balance": str(new_balance),
            "reason": payload.reason
        }
    )
    db.commit()
    db.refresh(ledger_entry)

    return StockAdjustmentResponse(
        ledger_entry_id=ledger_entry.id,
        inventory_item_id=item.id,
        inventory_item_name=item.name,
        inventory_item_code=item.code,
        adjustment_type=movement_type,
        quantity_delta=delta,
        new_balance=new_balance,
        reason=payload.reason,
        created_by_name=current_user.full_name,
        created_at=now_utc
    )


@router.get("/reconciliation")
def inventory_reconciliation_report(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production", "accountant")),
):
    from app.services.stock_ledger import get_detailed_stock_reconciliation
    return get_detailed_stock_reconciliation(db)


@router.post("/reconciliation/adjust")
def inventory_reconciliation_adjust(
    inventory_item_id: int,
    target_balance: Decimal,
    reason: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin")),
):
    from app.services.stock_ledger import apply_controlled_reconciliation_adjustment
    return apply_controlled_reconciliation_adjustment(
        db=db,
        inventory_item_id=inventory_item_id,
        target_balance=target_balance,
        reason=reason,
        current_user=current_user,
    )

