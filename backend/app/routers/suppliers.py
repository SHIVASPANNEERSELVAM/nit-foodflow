from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Supplier, Purchase, User
from app.schemas import SupplierCreate, SupplierUpdate, SupplierResponse, PurchaseResponse, PurchaseItemResponse
from app.dependencies import require_roles, get_current_user
from app.services.audit import record_audit

router = APIRouter(prefix="/api/suppliers", tags=["Suppliers Management"])

@router.get("", response_model=list[SupplierResponse])
def list_suppliers(
    search: str | None = None,
    is_active: bool | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production", "accountant"))
):
    query = db.query(Supplier)
    if search:
        s = f"%{search.strip()}%"
        query = query.filter((Supplier.name.ilike(s)) | (Supplier.code.ilike(s)) | (Supplier.city.ilike(s)))
    if is_active is not None:
        query = query.filter(Supplier.is_active == is_active)
    return query.order_by(Supplier.name).all()

@router.get("/{supplier_id}", response_model=SupplierResponse)
def get_supplier(
    supplier_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production", "accountant"))
):
    supplier = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found")
    return supplier

@router.post("", response_model=SupplierResponse, status_code=status.HTTP_201_CREATED)
def create_supplier(
    payload: SupplierCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin"))
):
    code_clean = payload.code.strip().upper()
    existing = db.query(Supplier).filter(Supplier.code == code_clean).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"Supplier with code '{payload.code}' already exists.")

    supplier = Supplier(
        code=code_clean,
        name=payload.name.strip(),
        contact_person=payload.contact_person.strip(),
        phone=payload.phone.strip(),
        email=payload.email.strip(),
        address=payload.address.strip(),
        city=payload.city.strip(),
        state=payload.state.strip(),
        gstin=payload.gstin.strip().upper() if payload.gstin else None,
        payment_terms=payload.payment_terms.strip(),
        is_active=payload.is_active
    )
    db.add(supplier)
    db.flush()

    record_audit(
        db=db,
        user_id=current_user.id,
        action="CREATE_SUPPLIER",
        entity_type="supplier",
        entity_id=supplier.id,
        details={"code": supplier.code, "name": supplier.name, "city": supplier.city}
    )
    db.commit()
    db.refresh(supplier)
    return supplier

@router.put("/{supplier_id}", response_model=SupplierResponse)
def update_supplier(
    supplier_id: int,
    payload: SupplierUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin"))
):
    supplier = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found")

    changed = {}
    if payload.name is not None:
        changed["name"] = {"old": supplier.name, "new": payload.name.strip()}
        supplier.name = payload.name.strip()
    if payload.contact_person is not None:
        supplier.contact_person = payload.contact_person.strip()
    if payload.phone is not None:
        supplier.phone = payload.phone.strip()
    if payload.email is not None:
        supplier.email = payload.email.strip()
    if payload.address is not None:
        supplier.address = payload.address.strip()
    if payload.city is not None:
        supplier.city = payload.city.strip()
    if payload.state is not None:
        supplier.state = payload.state.strip()
    if payload.gstin is not None:
        supplier.gstin = payload.gstin.strip().upper() if payload.gstin else None
    if payload.payment_terms is not None:
        supplier.payment_terms = payload.payment_terms.strip()
    if payload.is_active is not None:
        changed["is_active"] = {"old": supplier.is_active, "new": payload.is_active}
        supplier.is_active = payload.is_active

    record_audit(
        db=db,
        user_id=current_user.id,
        action="UPDATE_SUPPLIER",
        entity_type="supplier",
        entity_id=supplier.id,
        details=changed
    )
    db.commit()
    db.refresh(supplier)
    return supplier

@router.patch("/{supplier_id}/status", response_model=SupplierResponse)
def toggle_supplier_status(
    supplier_id: int,
    is_active: bool,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin"))
):
    supplier = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found")

    supplier.is_active = is_active
    record_audit(
        db=db,
        user_id=current_user.id,
        action="TOGGLE_SUPPLIER_STATUS",
        entity_type="supplier",
        entity_id=supplier.id,
        details={"is_active": is_active}
    )
    db.commit()
    db.refresh(supplier)
    return supplier

@router.get("/{supplier_id}/history", response_model=list[PurchaseResponse])
def get_supplier_purchase_history(
    supplier_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production", "accountant"))
):
    supplier = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found")

    purchases = db.query(Purchase).filter(Purchase.supplier_id == supplier_id).order_by(Purchase.purchase_date.desc()).all()
    users = {u.id: u.full_name for u in db.query(User).all()}

    results = []
    for p in purchases:
        results.append(PurchaseResponse(
            id=p.id,
            purchase_number=p.purchase_number,
            supplier_id=p.supplier_id,
            supplier_name=supplier.name,
            supplier_code=supplier.code,
            supplier_invoice_no=p.supplier_invoice_no,
            purchase_date=p.purchase_date,
            status=p.status,
            subtotal=p.subtotal,
            tax_amount=p.tax_amount,
            total_amount=p.total_amount,
            notes=p.notes,
            created_by=p.created_by,
            created_by_name=users.get(p.created_by, "System"),
            confirmed_by=p.confirmed_by,
            confirmed_by_name=users.get(p.confirmed_by, "") if p.confirmed_by else "",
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
        ))
    return results
