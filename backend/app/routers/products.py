from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Product, User
from app.schemas import ProductCreate, ProductUpdate, ProductResponse
from app.dependencies import require_roles, get_current_user
from app.services.audit import record_audit

router = APIRouter(prefix="/api/products", tags=["Products Master"])

@router.get("", response_model=list[ProductResponse])
def list_products(
    search: str | None = None,
    category: str | None = None,
    is_active: bool | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "salesman", "production", "accountant"))
):
    query = db.query(Product)
    if search:
        s = f"%{search.strip()}%"
        query = query.filter((Product.name.ilike(s)) | (Product.sku.ilike(s)))
    if category:
        query = query.filter(Product.category == category)
    if is_active is not None:
        query = query.filter(Product.is_active == is_active)
    return query.order_by(Product.name).all()

@router.get("/{product_id}", response_model=ProductResponse)
def get_product(
    product_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "salesman", "production", "accountant"))
):
    prod = db.query(Product).filter(Product.id == product_id).first()
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found")
    return prod

@router.post("", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin"))
):
    existing = db.query(Product).filter(Product.sku == payload.sku.strip().upper()).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"Product with SKU '{payload.sku}' already exists.")

    prod = Product(
        sku=payload.sku.strip().upper(),
        name=payload.name.strip(),
        pack_size_g=payload.pack_size_g,
        selling_price=payload.selling_price,
        gst_rate=payload.gst_rate,
        hsn_code=payload.hsn_code.strip(),
        description=payload.description.strip(),
        category=payload.category.strip(),
        unit=payload.unit.strip(),
        is_active=payload.is_active
    )
    db.add(prod)
    db.flush()

    record_audit(
        db=db,
        user_id=current_user.id,
        action="CREATE_PRODUCT",
        entity_type="product",
        entity_id=prod.id,
        details={"sku": prod.sku, "name": prod.name, "selling_price": str(prod.selling_price)}
    )
    db.commit()
    db.refresh(prod)
    return prod

@router.put("/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: int,
    payload: ProductUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin"))
):
    prod = db.query(Product).filter(Product.id == product_id).first()
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found")

    changed = {}
    if payload.name is not None:
        changed["name"] = {"old": prod.name, "new": payload.name.strip()}
        prod.name = payload.name.strip()
    if payload.pack_size_g is not None:
        changed["pack_size_g"] = {"old": prod.pack_size_g, "new": payload.pack_size_g}
        prod.pack_size_g = payload.pack_size_g
    if payload.selling_price is not None:
        changed["selling_price"] = {"old": str(prod.selling_price), "new": str(payload.selling_price)}
        prod.selling_price = payload.selling_price
    if payload.gst_rate is not None:
        changed["gst_rate"] = {"old": str(prod.gst_rate), "new": str(payload.gst_rate)}
        prod.gst_rate = payload.gst_rate
    if payload.hsn_code is not None:
        prod.hsn_code = payload.hsn_code.strip()
    if payload.description is not None:
        prod.description = payload.description.strip()
    if payload.category is not None:
        prod.category = payload.category.strip()
    if payload.unit is not None:
        prod.unit = payload.unit.strip()
    if payload.is_active is not None:
        changed["is_active"] = {"old": prod.is_active, "new": payload.is_active}
        prod.is_active = payload.is_active

    record_audit(
        db=db,
        user_id=current_user.id,
        action="UPDATE_PRODUCT",
        entity_type="product",
        entity_id=prod.id,
        details=changed
    )
    db.commit()
    db.refresh(prod)
    return prod

@router.patch("/{product_id}/status", response_model=ProductResponse)
def toggle_product_status(
    product_id: int,
    is_active: bool,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin"))
):
    prod = db.query(Product).filter(Product.id == product_id).first()
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found")
    prod.is_active = is_active
    record_audit(
        db=db,
        user_id=current_user.id,
        action="TOGGLE_PRODUCT_STATUS",
        entity_type="product",
        entity_id=prod.id,
        details={"is_active": is_active}
    )
    db.commit()
    db.refresh(prod)
    return prod
