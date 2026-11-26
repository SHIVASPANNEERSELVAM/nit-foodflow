from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload
from app.database import get_db
from app.models import BOM, BOMItem, Product, InventoryItem, User
from app.schemas import BOMCreate, BOMUpdate, BOMResponse, BOMItemResponse
from app.dependencies import require_roles
from app.services.audit import record_audit

router = APIRouter(prefix="/api/bom", tags=["Bill of Materials"])

def serialize_bom(bom: BOM) -> BOMResponse:
    items_out = []
    for item in bom.items:
        items_out.append(BOMItemResponse(
            id=item.id,
            inventory_item_id=item.inventory_item_id,
            inventory_item_name=item.inventory_item.name if item.inventory_item else "",
            inventory_item_code=item.inventory_item.code if item.inventory_item else "",
            quantity=item.quantity,
            unit=item.unit
        ))
    return BOMResponse(
        id=bom.id,
        product_id=bom.product_id,
        product_name=bom.product.name if bom.product else "",
        product_sku=bom.product.sku if bom.product else "",
        version=bom.version,
        batch_yield_packets=bom.batch_yield_packets,
        is_active=bom.is_active,
        items=items_out
    )

@router.get("", response_model=list[BOMResponse])
def list_boms(
    product_id: int | None = None,
    is_active: bool | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production", "accountant"))
):
    query = db.query(BOM).options(
        joinedload(BOM.product),
        joinedload(BOM.items).joinedload(BOMItem.inventory_item)
    )
    if product_id:
        query = query.filter(BOM.product_id == product_id)
    if is_active is not None:
        query = query.filter(BOM.is_active == is_active)

    rows = query.order_by(BOM.id).all()
    return [serialize_bom(b) for b in rows]

@router.get("/{bom_id}", response_model=BOMResponse)
def get_bom(
    bom_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production", "accountant"))
):
    bom = db.query(BOM).options(
        joinedload(BOM.product),
        joinedload(BOM.items).joinedload(BOMItem.inventory_item)
    ).filter(BOM.id == bom_id).first()
    if not bom:
        raise HTTPException(status_code=404, detail="BOM not found")
    return serialize_bom(bom)

@router.post("", response_model=BOMResponse, status_code=status.HTTP_201_CREATED)
def create_bom(
    payload: BOMCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin"))
):
    prod = db.query(Product).filter(Product.id == payload.product_id).first()
    if not prod:
        raise HTTPException(status_code=404, detail="Target product not found")

    existing = db.query(BOM).filter(
        BOM.product_id == payload.product_id,
        BOM.version == payload.version
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"BOM for this product with version {payload.version} already exists")

    if not payload.items or len(payload.items) == 0:
        raise HTTPException(status_code=400, detail="BOM must have at least one ingredient/packaging component")

    # Validate all component items exist
    item_ids = [it.inventory_item_id for it in payload.items]
    found_items = db.query(InventoryItem).filter(InventoryItem.id.in_(item_ids)).all()
    if len(found_items) != len(set(item_ids)):
        raise HTTPException(status_code=400, detail="One or more inventory items specified in BOM items do not exist")

    bom = BOM(
        product_id=payload.product_id,
        version=payload.version,
        batch_yield_packets=payload.batch_yield_packets,
        is_active=payload.is_active
    )
    db.add(bom)
    db.flush()

    for item_data in payload.items:
        db.add(BOMItem(
            bom_id=bom.id,
            inventory_item_id=item_data.inventory_item_id,
            quantity=item_data.quantity,
            unit=item_data.unit.strip()
        ))

    record_audit(
        db=db,
        user_id=current_user.id,
        action="CREATE_BOM",
        entity_type="bom",
        entity_id=bom.id,
        details={"product_id": bom.product_id, "version": bom.version, "components_count": len(payload.items)}
    )
    db.commit()

    # Re-query with eager load
    refreshed = db.query(BOM).options(
        joinedload(BOM.product),
        joinedload(BOM.items).joinedload(BOMItem.inventory_item)
    ).filter(BOM.id == bom.id).first()
    return serialize_bom(refreshed)

@router.put("/{bom_id}", response_model=BOMResponse)
def update_bom(
    bom_id: int,
    payload: BOMUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin"))
):
    bom = db.query(BOM).filter(BOM.id == bom_id).first()
    if not bom:
        raise HTTPException(status_code=404, detail="BOM not found")

    if payload.version is not None:
        bom.version = payload.version
    if payload.batch_yield_packets is not None:
        bom.batch_yield_packets = payload.batch_yield_packets
    if payload.is_active is not None:
        bom.is_active = payload.is_active

    if payload.items is not None:
        if len(payload.items) == 0:
            raise HTTPException(status_code=400, detail="BOM must have at least one component")
        # Remove old items and replace
        db.query(BOMItem).filter(BOMItem.bom_id == bom.id).delete()
        for item_data in payload.items:
            db.add(BOMItem(
                bom_id=bom.id,
                inventory_item_id=item_data.inventory_item_id,
                quantity=item_data.quantity,
                unit=item_data.unit.strip()
            ))

    record_audit(
        db=db,
        user_id=current_user.id,
        action="UPDATE_BOM",
        entity_type="bom",
        entity_id=bom.id,
        details={"version": bom.version, "yield": bom.batch_yield_packets}
    )
    db.commit()

    refreshed = db.query(BOM).options(
        joinedload(BOM.product),
        joinedload(BOM.items).joinedload(BOMItem.inventory_item)
    ).filter(BOM.id == bom.id).first()
    return serialize_bom(refreshed)
