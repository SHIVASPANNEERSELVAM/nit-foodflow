from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload
from app.database import get_db
from app.models import Purchase, PurchaseItem, Supplier, InventoryItem, User
from app.schemas import (
    PurchaseCreate, PurchaseUpdate, PurchaseResponse, PurchaseItemResponse
)
from app.dependencies import require_roles, get_current_user
from app.services.purchasing import confirm_purchase_order
from app.services.audit import record_audit

router = APIRouter(prefix="/api/purchases", tags=["Purchase Management"])

def serialize_purchase(p: Purchase, users_map: dict[int, str] | None = None) -> PurchaseResponse:
    if users_map is None:
        users_map = {}
    return PurchaseResponse(
        id=p.id,
        purchase_number=p.purchase_number,
        supplier_id=p.supplier_id,
        supplier_name=p.supplier.name if p.supplier else "",
        supplier_code=p.supplier.code if p.supplier else "",
        supplier_invoice_no=p.supplier_invoice_no or "",
        purchase_date=p.purchase_date,
        status=p.status,
        subtotal=p.subtotal,
        tax_amount=p.tax_amount,
        total_amount=p.total_amount,
        notes=p.notes or "",
        created_by=p.created_by,
        created_by_name=users_map.get(p.created_by, "System") if p.created_by else "System",
        confirmed_by=p.confirmed_by,
        confirmed_by_name=users_map.get(p.confirmed_by, "") if p.confirmed_by else "",
        created_at=p.created_at,
        confirmed_at=p.confirmed_at,
        items=[
            PurchaseItemResponse(
                id=it.id,
                inventory_item_id=it.inventory_item_id,
                inventory_item_name=it.inventory_item.name if it.inventory_item else "",
                inventory_item_code=it.inventory_item.code if it.inventory_item else "",
                quantity=it.quantity,
                unit=it.unit,
                unit_rate=it.unit_rate,
                tax_pct=it.tax_pct,
                line_subtotal=it.line_subtotal,
                line_tax=it.line_tax,
                line_total=it.line_total,
            )
            for it in p.items
        ]
    )

@router.get("", response_model=list[PurchaseResponse])
def list_purchases(
    supplier_id: int | None = None,
    status: str | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production", "accountant"))
):
    query = db.query(Purchase).options(
        joinedload(Purchase.supplier),
        joinedload(Purchase.items).joinedload(PurchaseItem.inventory_item)
    )
    if supplier_id:
        query = query.filter(Purchase.supplier_id == supplier_id)
    if status:
        query = query.filter(Purchase.status == status)
    if search:
        s = f"%{search.strip()}%"
        query = query.filter(
            (Purchase.purchase_number.ilike(s)) |
            (Purchase.supplier_invoice_no.ilike(s))
        )

    rows = query.order_by(Purchase.created_at.desc()).all()
    users_map = {u.id: u.full_name for u in db.query(User).all()}
    return [serialize_purchase(p, users_map) for p in rows]

@router.get("/{purchase_id}", response_model=PurchaseResponse)
def get_purchase(
    purchase_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production", "accountant"))
):
    p = db.query(Purchase).options(
        joinedload(Purchase.supplier),
        joinedload(Purchase.items).joinedload(PurchaseItem.inventory_item)
    ).filter(Purchase.id == purchase_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Purchase document not found")

    users_map = {u.id: u.full_name for u in db.query(User).all()}
    return serialize_purchase(p, users_map)

@router.post("", response_model=PurchaseResponse, status_code=status.HTTP_201_CREATED)
def create_purchase(
    payload: PurchaseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin"))
):
    # Check duplicate purchase_number
    pnum = payload.purchase_number.strip().upper()
    existing = db.query(Purchase).filter(Purchase.purchase_number == pnum).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"Purchase with number '{pnum}' already exists.")

    supplier = db.query(Supplier).filter(Supplier.id == payload.supplier_id).first()
    if not supplier:
        raise HTTPException(status_code=400, detail="Supplier not found")

    if not payload.items or len(payload.items) == 0:
        raise HTTPException(status_code=400, detail="At least one purchase item is required")

    subtotal = Decimal("0")
    tax_amount = Decimal("0")
    items_to_create = []

    for item_data in payload.items:
        inv = db.query(InventoryItem).filter(InventoryItem.id == item_data.inventory_item_id).first()
        if not inv:
            raise HTTPException(status_code=400, detail=f"Inventory item ID {item_data.inventory_item_id} not found")

        if item_data.quantity <= Decimal("0"):
            raise HTTPException(status_code=400, detail="Quantity must be strictly greater than 0")

        if item_data.unit_rate < Decimal("0"):
            raise HTTPException(status_code=400, detail="Unit rate cannot be negative")

        line_sub = (item_data.quantity * item_data.unit_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        line_tax = ((line_sub * item_data.tax_pct) / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        line_total = line_sub + line_tax

        subtotal += line_sub
        tax_amount += line_tax

        items_to_create.append({
            "inventory_item_id": inv.id,
            "quantity": item_data.quantity,
            "unit": item_data.unit.strip(),
            "unit_rate": item_data.unit_rate,
            "tax_pct": item_data.tax_pct,
            "line_subtotal": line_sub,
            "line_tax": line_tax,
            "line_total": line_total
        })

    purchase = Purchase(
        purchase_number=pnum,
        supplier_id=supplier.id,
        supplier_invoice_no=payload.supplier_invoice_no.strip(),
        purchase_date=payload.purchase_date,
        status="draft",
        subtotal=subtotal,
        tax_amount=tax_amount,
        total_amount=subtotal + tax_amount,
        notes=payload.notes.strip(),
        created_by=current_user.id
    )
    db.add(purchase)
    db.flush()

    for it_dict in items_to_create:
        pi = PurchaseItem(purchase_id=purchase.id, **it_dict)
        db.add(pi)

    record_audit(
        db=db,
        user_id=current_user.id,
        action="CREATE_PURCHASE_DRAFT",
        entity_type="purchase",
        entity_id=purchase.id,
        details={
            "purchase_number": purchase.purchase_number,
            "supplier": supplier.name,
            "total_amount": str(purchase.total_amount)
        }
    )
    db.commit()

    refreshed = db.query(Purchase).options(
        joinedload(Purchase.supplier),
        joinedload(Purchase.items).joinedload(PurchaseItem.inventory_item)
    ).filter(Purchase.id == purchase.id).first()
    users_map = {u.id: u.full_name for u in db.query(User).all()}
    return serialize_purchase(refreshed, users_map)

@router.put("/{purchase_id}", response_model=PurchaseResponse)
def update_purchase(
    purchase_id: int,
    payload: PurchaseUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin"))
):
    purchase = db.query(Purchase).filter(Purchase.id == purchase_id).first()
    if not purchase:
        raise HTTPException(status_code=404, detail="Purchase document not found")

    if purchase.status != "draft":
        raise HTTPException(status_code=400, detail="Cannot edit a confirmed purchase")

    if payload.supplier_id is not None:
        supp = db.query(Supplier).filter(Supplier.id == payload.supplier_id).first()
        if not supp:
            raise HTTPException(status_code=400, detail="Supplier not found")
        purchase.supplier_id = supp.id

    if payload.supplier_invoice_no is not None:
        purchase.supplier_invoice_no = payload.supplier_invoice_no.strip()
    if payload.purchase_date is not None:
        purchase.purchase_date = payload.purchase_date
    if payload.notes is not None:
        purchase.notes = payload.notes.strip()

    if payload.items is not None:
        if len(payload.items) == 0:
            raise HTTPException(status_code=400, detail="At least one purchase item is required")

        # Delete existing items
        db.query(PurchaseItem).filter(PurchaseItem.purchase_id == purchase.id).delete()

        subtotal = Decimal("0")
        tax_amount = Decimal("0")

        for item_data in payload.items:
            inv = db.query(InventoryItem).filter(InventoryItem.id == item_data.inventory_item_id).first()
            if not inv:
                raise HTTPException(status_code=400, detail=f"Inventory item ID {item_data.inventory_item_id} not found")

            if item_data.quantity <= Decimal("0"):
                raise HTTPException(status_code=400, detail="Quantity must be strictly greater than 0")

            if item_data.unit_rate < Decimal("0"):
                raise HTTPException(status_code=400, detail="Unit rate cannot be negative")

            line_sub = (item_data.quantity * item_data.unit_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            line_tax = ((line_sub * item_data.tax_pct) / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            line_total = line_sub + line_tax

            subtotal += line_sub
            tax_amount += line_tax

            db.add(PurchaseItem(
                purchase_id=purchase.id,
                inventory_item_id=inv.id,
                quantity=item_data.quantity,
                unit=item_data.unit.strip(),
                unit_rate=item_data.unit_rate,
                tax_pct=item_data.tax_pct,
                line_subtotal=line_sub,
                line_tax=line_tax,
                line_total=line_total
            ))

        purchase.subtotal = subtotal
        purchase.tax_amount = tax_amount
        purchase.total_amount = subtotal + tax_amount

    record_audit(
        db=db,
        user_id=current_user.id,
        action="UPDATE_PURCHASE_DRAFT",
        entity_type="purchase",
        entity_id=purchase.id,
        details={"purchase_number": purchase.purchase_number}
    )
    db.commit()

    refreshed = db.query(Purchase).options(
        joinedload(Purchase.supplier),
        joinedload(Purchase.items).joinedload(PurchaseItem.inventory_item)
    ).filter(Purchase.id == purchase.id).first()
    users_map = {u.id: u.full_name for u in db.query(User).all()}
    return serialize_purchase(refreshed, users_map)

@router.post("/{purchase_id}/confirm", response_model=PurchaseResponse)
def confirm_purchase(
    purchase_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin"))
):
    confirmed = confirm_purchase_order(db=db, purchase_id=purchase_id, current_user=current_user)
    users_map = {u.id: u.full_name for u in db.query(User).all()}
    return serialize_purchase(confirmed, users_map)
