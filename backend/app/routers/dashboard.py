from decimal import Decimal
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Product, Customer, Supplier, Purchase, InventoryItem, BOM, StockBalance, AuditLog, User
from app.schemas import DashboardSummaryResponse, AuditLogResponse
from app.dependencies import get_current_user

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard Analytics"])

@router.get("/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user)
):
    total_products = db.query(Product).filter(Product.is_active.is_(True)).count()
    total_customers = db.query(Customer).filter(Customer.is_active.is_(True)).count()
    total_suppliers = db.query(Supplier).filter(Supplier.is_active.is_(True)).count()
    total_purchases = db.query(Purchase).count()
    total_inventory_items = db.query(InventoryItem).filter(InventoryItem.is_active.is_(True)).count()
    total_boms = db.query(BOM).filter(BOM.is_active.is_(True)).count()

    raw_count = db.query(InventoryItem).filter(InventoryItem.category == "raw_material", InventoryItem.is_active.is_(True)).count()
    pack_count = db.query(InventoryItem).filter(InventoryItem.category == "packaging", InventoryItem.is_active.is_(True)).count()

    # Calculate low-stock items and total stock valuation from real database entries
    balances = db.query(StockBalance, InventoryItem).join(InventoryItem, StockBalance.inventory_item_id == InventoryItem.id).all()

    low_stock = 0
    total_valuation = Decimal("0")
    fg_packets = Decimal("0")

    for balance, item in balances:
        if balance.quantity <= item.reorder_level:
            low_stock += 1
        if item.category == "finished_goods":
            fg_packets += balance.quantity
        else:
            # Value = balance quantity * avg_cost (or opening_unit_cost if avg_cost is 0)
            cost = balance.avg_cost if balance.avg_cost > Decimal("0") else (item.opening_unit_cost or Decimal("0"))
            total_valuation += (balance.quantity * cost)

    return DashboardSummaryResponse(
        total_products=total_products,
        total_customers=total_customers,
        total_suppliers=total_suppliers,
        total_purchases=total_purchases,
        total_inventory_items=total_inventory_items,
        total_boms=total_boms,
        low_stock_items=low_stock,
        total_stock_value=total_valuation.quantize(Decimal("0.01")),
        finished_goods_packets=fg_packets,
        raw_materials_count=raw_count,
        packaging_count=pack_count
    )

@router.get("/activity", response_model=list[AuditLogResponse])
def get_dashboard_activity(
    limit: int = 15,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user)
):
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
    users = {u.id: u.full_name for u in db.query(User).all()}

    return [
        AuditLogResponse(
            id=log.id,
            user_id=log.user_id,
            user_name=users.get(log.user_id, "System"),
            action=log.action,
            entity_type=log.entity_type,
            entity_id=log.entity_id,
            details=log.details or "",
            created_at=log.created_at
        )
        for log in logs
    ]
