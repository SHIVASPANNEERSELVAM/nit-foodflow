"""Phase 6.1: Centralized StockLedger Idempotency, Reconciliation & Controlled Adjustment Service."""

from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional
from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import (
    InventoryItem,
    StockBalance,
    StockLedger,
    User,
)
from app.services.audit import record_audit


def _q3(val: Any) -> Decimal:
    return Decimal(str(val or "0")).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def post_stock_movement(
    db: Session,
    *,
    inventory_item_id: int,
    movement_type: str,
    quantity_delta: Decimal,
    unit_cost: Optional[Decimal],
    source_type: str,
    source_id: str,
    notes: str = "",
    created_by: Optional[int] = None,
    allow_duplicate: bool = False,
) -> StockLedger:
    """
    Posts a single StockLedger entry with duplicate-posting protection.
    For transactional source documents (purchase, sales_dispatch, production_receipt, opening_balance),
    prevents posting the exact same (inventory_item_id, movement_type, source_type, source_id) twice.
    """
    if not allow_duplicate:
        existing = (
            db.query(StockLedger)
            .filter(
                StockLedger.inventory_item_id == inventory_item_id,
                StockLedger.movement_type == movement_type,
                StockLedger.source_type == source_type,
                StockLedger.source_id == str(source_id),
            )
            .first()
        )
        if existing:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Duplicate stock movement blocked: {source_type}:{source_id} "
                    f"({movement_type}) already posted for inventory item #{inventory_item_id}."
                ),
            )

    entry = StockLedger(
        inventory_item_id=inventory_item_id,
        movement_type=movement_type,
        quantity_delta=_q3(quantity_delta),
        unit_cost=unit_cost,
        source_type=source_type,
        source_id=str(source_id),
        notes=(notes or "")[:255],
        created_by=created_by,
    )
    db.add(entry)
    return entry


def get_detailed_stock_reconciliation(db: Session) -> Dict[str, Any]:
    """
    Produces a traceable item-wise reconciliation report comparing:
    - Ledger Closing Balance (SUM of StockLedger.quantity_delta)
    - Stored Stock Balance (StockBalance.quantity)
    Also breaks down movements by source_type and detects any duplicate source postings.
    """
    items = db.query(InventoryItem).order_by(InventoryItem.code).all()
    balances = {b.inventory_item_id: b for b in db.query(StockBalance).all()}
    ledgers = db.query(StockLedger).order_by(StockLedger.id).all()

    by_item: Dict[int, List[StockLedger]] = {}
    for l in ledgers:
        by_item.setdefault(l.inventory_item_id, []).append(l)

    report_items: List[Dict[str, Any]] = []
    discrepancy_count = 0
    duplicate_posting_count = 0

    for it in items:
        item_ledgers = by_item.get(it.id, [])
        ledger_sum = _q3(sum((l.quantity_delta for l in item_ledgers), Decimal("0")))
        bal = balances.get(it.id)
        stored_qty = _q3(bal.quantity if bal else Decimal("0"))
        discrepancy = _q3(stored_qty - ledger_sum)

        source_breakdown: Dict[str, Decimal] = {}
        seen_keys: Dict[tuple, int] = {}
        duplicates: List[str] = []

        for l in item_ledgers:
            source_breakdown[l.source_type] = _q3(
                source_breakdown.get(l.source_type, Decimal("0")) + l.quantity_delta
            )
            if l.source_type in {"purchase", "sales_dispatch", "production_receipt", "opening_balance"}:
                key = (l.movement_type, l.source_type, l.source_id)
                seen_keys[key] = seen_keys.get(key, 0) + 1
                if seen_keys[key] == 2:
                    duplicates.append(f"{l.source_type}:{l.source_id}")

        if duplicates:
            duplicate_posting_count += len(duplicates)

        is_reconciled = discrepancy == Decimal("0.000")
        if not is_reconciled:
            discrepancy_count += 1
            if any(l.source_id.startswith("WO-") or l.source_id.startswith("PO-BENCH-") for l in item_ledgers):
                root_cause = "Historical unlogged StockBalance reset by benchmark/test runs while StockLedger retained prior entries"
            else:
                root_cause = "Unexplained variance — requires manual audit review"
        else:
            root_cause = "None — Ledger and StockBalance agree"

        report_items.append({
            "inventory_item_id": it.id,
            "item_code": it.code,
            "item_name": it.name,
            "category": it.category,
            "unit": it.base_unit,
            "ledger_entries_count": len(item_ledgers),
            "ledger_closing_balance": float(ledger_sum),
            "stored_stock_balance": float(stored_qty),
            "discrepancy": float(discrepancy),
            "status": "Reconciled" if is_reconciled else "Mismatch Detected",
            "root_cause": root_cause,
            "duplicate_postings": duplicates,
            "source_breakdown": {k: float(v) for k, v in source_breakdown.items()},
        })

    return {
        "report_name": "Detailed Stock Ledger vs Balance Reconciliation",
        "is_fully_reconciled": discrepancy_count == 0,
        "discrepancy_count": discrepancy_count,
        "duplicate_posting_count": duplicate_posting_count,
        "items": report_items,
    }


def apply_controlled_reconciliation_adjustment(
    db: Session,
    *,
    inventory_item_id: int,
    target_balance: Decimal,
    reason: str,
    current_user: User,
) -> Dict[str, Any]:
    """
    Authorized, traceable reconciliation adjustment:
    - Never deletes historical StockLedger entries.
    - Posts an explicit 'reconciliation_adjustment' StockLedger entry so that
      SUM(StockLedger.quantity_delta) == target_balance, and ensures StockBalance.quantity == target_balance.
    - Records a full AuditLog entry.
    """
    if current_user.role.name not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Only Owner or Admin can apply stock reconciliation adjustments")

    item = db.query(InventoryItem).filter(InventoryItem.id == inventory_item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Inventory item not found")

    target_qty = _q3(target_balance)
    if target_qty < Decimal("0.000"):
        raise HTTPException(status_code=400, detail="Target reconciled balance cannot be negative")

    if not reason or len(reason.strip()) < 5:
        raise HTTPException(status_code=400, detail="A descriptive reconciliation reason (min 5 chars) is required")

    bal = db.query(StockBalance).filter(StockBalance.inventory_item_id == item.id).first()
    if not bal:
        bal = StockBalance(
            inventory_item_id=item.id,
            quantity=Decimal("0.000"),
            avg_cost=item.opening_unit_cost or Decimal("0.0000"),
        )
        db.add(bal)
        db.flush()

    ledger_sum = _q3(
        db.query(func.coalesce(func.sum(StockLedger.quantity_delta), Decimal("0")))
        .filter(StockLedger.inventory_item_id == item.id)
        .scalar()
    )
    stored_before = _q3(bal.quantity)
    ledger_delta = _q3(target_qty - ledger_sum)

    now = datetime.now(timezone.utc)
    recon_ref = f"RECON-{now.strftime('%Y%m%d%H%M%S%f')[:18]}-{item.code}"

    if ledger_delta != Decimal("0.000"):
        post_stock_movement(
            db,
            inventory_item_id=item.id,
            movement_type="reconciliation_adjustment",
            quantity_delta=ledger_delta,
            unit_cost=bal.avg_cost or item.opening_unit_cost or Decimal("0.0000"),
            source_type="reconciliation_adjustment",
            source_id=recon_ref,
            notes=f"Controlled reconciliation: {reason.strip()}",
            created_by=current_user.id,
            allow_duplicate=False,
        )

    bal.quantity = target_qty

    record_audit(
        db=db,
        user_id=current_user.id,
        action="STOCK_RECONCILIATION_ADJUSTMENT",
        entity_type="inventory_item",
        entity_id=item.id,
        details={
            "item_code": item.code,
            "recon_ref": recon_ref,
            "stored_before": str(stored_before),
            "ledger_sum_before": str(ledger_sum),
            "ledger_adjustment_delta": str(ledger_delta),
            "target_reconciled_balance": str(target_qty),
            "reason": reason.strip(),
        },
    )
    db.commit()

    return {
        "item_id": item.id,
        "item_code": item.code,
        "recon_ref": recon_ref,
        "stored_before": float(stored_before),
        "ledger_sum_before": float(ledger_sum),
        "ledger_adjustment_delta": float(ledger_delta),
        "reconciled_balance": float(target_qty),
    }
