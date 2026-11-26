from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload
from app.database import get_db
from app.models import Product, Customer, InventoryItem, StockBalance, BOM, BOMItem
from app.dependencies import require_roles

router = APIRouter(prefix="/api/masters", tags=["Master Data"])

@router.get("/products")
def products(db: Session = Depends(get_db), _=Depends(require_roles("owner","admin","salesman","production","accountant"))):
    return db.query(Product).filter(Product.is_active.is_(True)).order_by(Product.name).all()

@router.get("/customers")
def customers(db: Session = Depends(get_db), _=Depends(require_roles("owner","admin","salesman","accountant"))):
    return db.query(Customer).filter(Customer.is_active.is_(True)).order_by(Customer.name).all()

@router.get("/inventory-items")
def inventory_items(db: Session = Depends(get_db), _=Depends(require_roles("owner","admin","production","accountant"))):
    rows = db.query(InventoryItem, StockBalance.quantity).outerjoin(StockBalance).filter(InventoryItem.is_active.is_(True)).all()
    return [{"id": item.id, "code": item.code, "name": item.name, "category": item.category,
             "base_unit": item.base_unit, "quantity": quantity or 0} for item, quantity in rows]

@router.get("/boms")
def boms(db: Session = Depends(get_db), _=Depends(require_roles("owner","admin","production","accountant"))):
    rows = db.query(BOM).options(joinedload(BOM.product), joinedload(BOM.items).joinedload(BOMItem.inventory_item)).filter(BOM.is_active.is_(True)).all()
    return [{"id": b.id, "product": b.product.name, "version": b.version,
             "batch_yield_packets": b.batch_yield_packets,
             "items": [{"item": i.inventory_item.name, "quantity": i.quantity, "unit": i.unit} for i in b.items]}
            for b in rows]
